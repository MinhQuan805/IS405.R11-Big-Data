"""Modeler (huấn luyện): LightGBM điểm và phân vị, kiểm định theo năm, chọn đặc trưng, hiệu chỉnh conformal.

Giao thức kiểm định (expanding window): dự báo năm y chỉ dùng mô hình học từ các năm < y.
Khoảng 80% được hiệu chỉnh theo Conformalized Quantile Regression (Romano và cộng sự, 2019):
điểm phù hợp E_i = max(q10_i - y_i, y_i - q90_i) tính trên năm y-1 (dự báo ngoài mẫu),
Q = lượng tử mức ceil((n+1)(1-alpha))/n của E, khoảng năm y là [q10 - Q, q90 + Q].
Giả định: sai số các năm liền kề có thể hoán đổi (exchangeable); giả định này được kiểm tra bằng độ bao phủ thực nghiệm.
"""
import math

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from admission_core.contracts import QUANTILES, TARGET

BASE_PARAMS = {"n_jobs": 4, "verbosity": -1, "deterministic": True, "force_row_wise": True}
# Seed mặc định khi params không có khóa "seeds" (pipeline truyền model.seeds của cấu hình).
DEFAULT_SEEDS = (42,)


class SeedEnsemble:
    """Trung bình dự báo của các LGBMRegressor cùng tham số, chỉ khác random_state.

    Lấy mẫu con dòng và cột (subsample, colsample_bytree) làm một mô hình đơn lẻ dao động theo seed; với các đặc trưng
    có tác dụng nhỏ, dao động này lớn ngang tác dụng thật (đặc tả mục 5.5). Trung bình nhiều seed làm kết luận ổn định.

    Thuộc tính:
        seeds: các random_state.
        models: danh sách LGBMRegressor đã huấn luyện, cùng thứ tự với seeds.
    """

    def __init__(self, seeds, **settings):
        self.seeds = tuple(int(seed) for seed in seeds)
        self.settings = settings
        self.models = []

    def fit(self, X, y):
        """Huấn luyện một mô hình cho mỗi seed.

        Args:
            X: ma trận đặc trưng.
            y: nhãn.

        Returns:
            self.
        """
        # Huấn luyện tuần tự: chạy song song các seed (mỗi seed n_jobs=4) làm CPU quá tải và chậm gấp ~3 lần (đo:
        # feature-analysis 2.688 s song song so với 876 s tuần tự).
        self.models = [lgb.LGBMRegressor(**self.settings, random_state=seed).fit(X, y) for seed in self.seeds]
        return self

    def predict(self, X) -> np.ndarray:
        """Trung bình dự báo của các mô hình.

        Args:
            X: ma trận đặc trưng.

        Returns:
            Mảng dự báo.
        """
        return np.mean([model.predict(X) for model in self.models], axis=0)

class ConstantChange:
    """Mô hình rỗng: phần thay đổi so với lag-1 là một hằng số học từ dữ liệu huấn luyện (trung bình, hoặc phân vị alpha).

    Dự báo của nó là g(prog_prior) + hằng số; đây là điểm xuất phát của bước chọn tiến dần (đặc tả mục 6.2, D20).
    """

    def __init__(self, value: float):
        self.value = float(value)

    def predict(self, X) -> np.ndarray:
        """Trả hằng số cho mọi dòng của X."""
        return np.full(len(X), self.value)


# Không gian mô hình hóa phân phối của cutoff_rank. "logit": ln(cutoff_rank/(1-cutoff_rank)) ~ N(mu, sigma^2), tức cutoff_rank logit-normal
# trên (0, 1); "raw": cutoff_rank ~ N(mu, sigma^2) cắt về [0, 1]. Không gian được chọn bằng log loss trên năm phát triển.
SPACES = ("raw", "logit")
LOGIT_EPS = 1e-4


def to_space(values, space: str) -> np.ndarray:
    """Đưa nhãn cutoff_rank sang không gian mô hình hóa.

    Args:
        values: giá trị trên thang [0, 1] (số hoặc mảng).
        space: "raw" (giữ nguyên) hoặc "logit" (kẹp về [LOGIT_EPS, 1 - LOGIT_EPS] rồi lấy logit).

    Returns:
        
        numpy array trong không gian `space`.
    """
    values = np.asarray(values, dtype=float)
    if space == "raw":
        return values
    clipped = np.clip(values, LOGIT_EPS, 1 - LOGIT_EPS)
    return np.log(clipped / (1 - clipped))


def from_space(values, space: str) -> np.ndarray:
    """Đưa giá trị từ không gian mô hình hóa về thang cutoff_rank [0, 1].

    Args:
        values: giá trị trong không gian `space` (số hoặc mảng).
        space: "raw" (kẹp về [0, 1]) hoặc "logit" (hàm sigmoid).

    Returns:
        
        numpy array trên thang [0, 1].
    """
    values = np.asarray(values, dtype=float)
    return np.clip(values, 0, 1) if space == "raw" else 1 / (1 + np.exp(-values))


# Mục tiêu học là phần thay đổi so với lag-1 (đặc tả D19, side-problem-plan mục 6): mô hình học g(cutoff_rank) - g(prog_prior)
# trong không gian g của chính nó và dự báo g^-1(g(prog_prior) + f). Mô hình rỗng (f = 0) chính là mốc lag-1.
OFFSET = "prog_prior"


def lag1_offset(frame: pd.DataFrame, space: str) -> np.ndarray:
    """Phần bù lag-1 trong không gian `space`: g(prog_prior).

    Args:
        frame: DataFrame có cột prog_prior (không khuyết trong phạm vi mô hình).
        space: "raw" hoặc "logit".

    Returns:
        numpy array g(prog_prior).

    Lỗi:
        ValueError nếu prog_prior khuyết.
    """
    values = frame[OFFSET].to_numpy(dtype=float)
    if np.isnan(values).any():
        raise ValueError("prog_prior khuyết: dòng nằm ngoài phạm vi mô hình")
    return to_space(values, space)


def predict_model(model, frame: pd.DataFrame, features, space="raw") -> np.ndarray:
    """Dự báo trong không gian `space` của một mô hình học phần thay đổi: g(prog_prior) + đầu ra mô hình.

    Args:
        model: SeedEnsemble từ fit_model.
        frame: DataFrame có các cột `features` và prog_prior.
        features: danh sách đặc trưng.
        space: không gian mô hình đã học.

    Returns:
        numpy array trong không gian `space` (chưa kẹp).
    """
    return lag1_offset(frame, space) + model.predict(frame[features])


def labelled(gold: pd.DataFrame) -> pd.DataFrame:
    """Lọc các dòng có nhãn (bỏ dòng năm dự báo).

    Args:
        gold: bảng Gold dạng pandas.

    Returns:
        
        DataFrame chỉ gồm dòng có cutoff_rank, chỉ số được đánh lại từ 0.
    """
    return gold.loc[gold[TARGET].notna()].reset_index(drop=True)


def fit_model(train: pd.DataFrame, features, params, objective="regression", alpha=None, space="raw"):
    """Huấn luyện một SeedEnsemble trên phần thay đổi so với lag-1 trong không gian `space`: g(cutoff_rank) - g(prog_prior).

    Args:
        train: DataFrame huấn luyện (cần các cột `features` và cutoff_rank).
        features: danh sách tên đặc trưng.
        params: siêu tham số LightGBM, ghép đè lên BASE_PARAMS; khóa "seeds" (nếu có) là danh sách random_state.
        objective: "regression" (bình phương sai số) hoặc "quantile" (pinball loss).
        alpha: mức phân vị khi objective="quantile", ví dụ 0.1.
        space: "raw" hoặc "logit".

    Returns:
        
        SeedEnsemble đã huấn luyện, hoặc ConstantChange khi `features` rỗng (mô hình rỗng). Đầu ra là phần thay đổi; dùng
        predict_model để có dự báo trong không gian `space`.
    """
    settings = {**BASE_PARAMS, **params, "objective": objective}
    seeds = settings.pop("seeds", DEFAULT_SEEDS)
    if alpha is not None:
        settings["alpha"] = alpha
    target = to_space(train[TARGET], space) - lag1_offset(train, space)
    if not list(features):
        return ConstantChange(np.mean(target) if alpha is None else np.quantile(target, alpha))
    return SeedEnsemble(seeds, **settings).fit(train[features], target)


def expanding_predictions(data: pd.DataFrame, features, params, test_years, quantiles=True,
                          space="raw") -> pd.DataFrame:
    """Dự báo ngoài mẫu cho từng năm kiểm tra bằng mô hình học từ các năm trước đó.

    mu là dự báo điểm trên thang cutoff_rank; mu_space, y_space, q10..q90 nằm trong không gian `space`.

    Args:
        data: bảng Gold có nhãn.
        features: danh sách đặc trưng.
        params: siêu tham số LightGBM.
        test_years: các năm cần dự báo ngoài mẫu.
        quantiles: True thì huấn luyện thêm ba mô hình phân vị (QUANTILES) và sắp xếp lại nếu cắt nhau.
        space: "raw" hoặc "logit".

    Returns:
        
        DataFrame cột school_id, score_code, score_year, cutoff_rank, prog_prior, mu_space, mu, y_space,
        space, và nếu quantiles=True thêm quantiles_crossed, q10, q50, q90.

    Lỗi:
        ValueError nếu một năm kiểm tra không có dữ liệu huấn luyện hoặc kiểm tra.
    """
    frames = []
    for year in test_years:
        train = data.loc[data.score_year < year]
        test = data.loc[data.score_year == year]
        if train.empty or test.empty:
            raise ValueError(f"Không đủ dữ liệu cho năm kiểm tra {year}")
        out = test[["school_id", "score_code", "score_year", TARGET, "prog_prior"]].copy()
        point = predict_model(fit_model(train, features, params, space=space), test, features, space)
        out["mu_space"] = np.clip(point, 0, 1) if space == "raw" else point
        out["mu"] = from_space(point, space)
        out["y_space"] = to_space(test[TARGET], space)
        if quantiles:
            raw = np.column_stack([predict_model(fit_model(train, features, params, "quantile", q, space), test,
                                                 features, space) for q in QUANTILES])
            out["quantiles_crossed"] = (np.diff(raw, axis=1) < 0).any(axis=1)
            ordered = np.sort(raw, axis=1)
            if space == "raw":
                ordered = np.clip(ordered, 0, 1)
            for index, q in enumerate(QUANTILES):
                out[f"q{int(q * 100)}"] = ordered[:, index]
        frames.append(out.assign(space=space))
    return pd.concat(frames, ignore_index=True)


def conformal_quantile(scores: np.ndarray, level: float) -> float:
    """Lượng tử conformal: phần tử thứ ceil((n + 1) * level) của điểm phù hợp đã sắp xếp (tối đa phần tử thứ n).

    Args:
        scores: mảng điểm phù hợp trên tập hiệu chỉnh.
        level: mức bao phủ, ví dụ 0.8.

    Returns:
        
        Giá trị hiệu chỉnh (float).

    Lỗi:
        ValueError nếu `scores` rỗng.
    """
    n = len(scores)
    if n == 0:
        raise ValueError("Không có điểm hiệu chỉnh")
    rank = min(math.ceil((n + 1) * level), n)
    return float(np.sort(scores)[rank - 1])


def calibrate(predictions: pd.DataFrame, level: float) -> pd.DataFrame:
    """Gắn khoảng đã hiệu chỉnh cho năm year bằng dự báo ngoài mẫu năm year-1 (trong không gian mô hình).

    Phép biến đổi logit đơn điệu nên độ bao phủ trong không gian logit bằng độ bao phủ trên thang cutoff_rank.
    Năm không có dự báo của năm liền trước bị bỏ qua.

    Args:
        predictions: kết quả expanding_predictions với quantiles=True.
        level: mức bao phủ, ví dụ 0.8.

    Returns:
        
        `predictions` (bỏ các năm không hiệu chỉnh được) thêm cột conformal_q, lo_space, hi_space, lo, hi
        (thang cutoff_rank) và residual_sd_prev (độ lệch chuẩn sai số năm trước).
    """
    predictions = predictions.copy()
    space = predictions["space"].iloc[0] if "space" in predictions else "raw"
    if "y_space" not in predictions:
        predictions["y_space"] = predictions[TARGET]
        predictions["mu_space"] = predictions["mu"]
    frames = []
    for year in sorted(predictions.score_year.unique()):
        previous = predictions.loc[predictions.score_year == year - 1]
        if previous.empty:
            continue
        scores = np.maximum(previous.q10 - previous.y_space, previous.y_space - previous.q90).to_numpy()
        q_hat = conformal_quantile(scores, level)
        current = predictions.loc[predictions.score_year == year].copy()
        current["conformal_q"] = q_hat
        lo, hi = current.q10 - q_hat, current.q90 + q_hat
        if space == "raw":
            lo, hi = lo.clip(0, 1), hi.clip(0, 1)
        current["lo_space"], current["hi_space"] = lo, hi
        current["lo"], current["hi"] = from_space(lo, space), from_space(hi, space)
        # Độ lệch chuẩn sai số năm trước, dùng cho phương án sigma hằng số.
        current["residual_sd_prev"] = float(np.sqrt(np.mean((previous.y_space - previous.mu_space) ** 2)))
        frames.append(current)
    return pd.concat(frames, ignore_index=True)


def rmse(y, p) -> float:
    """Căn bậc hai của trung bình bình phương sai số.

    Args:
        y: giá trị thực.
        p: giá trị dự báo.

    Returns:
        
        RMSE (float).
    """
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(p)) ** 2)))


def point_metrics(frame: pd.DataFrame, column="mu") -> dict:
    """Chỉ số dự báo điểm của một cột so với nhãn cutoff_rank.

    Args:
        frame: DataFrame có cutoff_rank và cột dự báo.
        column: tên cột dự báo, ví dụ "mu" hoặc "prog_prior".

    Returns:
        
        dict n, rmse, mae, r2, spearman.
    """
    y, p = frame[TARGET].to_numpy(), frame[column].to_numpy()
    ss_res, ss_tot = np.sum((y - p) ** 2), np.sum((y - y.mean()) ** 2)
    return {"n": int(len(frame)), "rmse": rmse(y, p), "mae": float(np.mean(np.abs(y - p))),
            "r2": float(1 - ss_res / ss_tot), "spearman": float(spearmanr(y, p).statistic)}


def interval_metrics(frame: pd.DataFrame) -> dict:
    """Độ bao phủ đo trên thang cutoff_rank; pinball loss đo trong không gian mô hình.

    Args:
        frame: dự báo ngoài mẫu có q10, q50, q90, quantiles_crossed, và lo, hi nếu đã hiệu chỉnh.

    Returns:
        
        dict coverage_raw (tỷ lệ nhãn nằm trong [q10, q90]), crossing_rate, pinball_q10, pinball_q50, pinball_q90,
        và nếu có lo/hi thêm coverage_calibrated, width_calibrated.
    """
    y = frame["y_space"] if "y_space" in frame else frame[TARGET]
    raw = ((y >= frame.q10) & (y <= frame.q90)).mean()
    result = {"coverage_raw": float(raw), "crossing_rate": float(frame.quantiles_crossed.mean())}
    if "lo" in frame:
        actual = frame[TARGET]
        result.update({"coverage_calibrated": float(((actual >= frame.lo) & (actual <= frame.hi)).mean()),
                       "width_calibrated": float((frame.hi - frame.lo).mean())})
    for q in QUANTILES:
        column = f"q{int(q * 100)}"
        error = y - frame[column]
        result[f"pinball_{column}"] = float(np.mean(np.maximum(q * error, (q - 1) * error)))
    return result


def evaluate(frame: pd.DataFrame) -> dict:
    """Chỉ số dự báo điểm tổng và theo năm, so với mốc lag-1 (prog_prior).

    Args:
        frame: dự báo ngoài mẫu có cutoff_rank, mu, prog_prior, score_year.

    Returns:
        
        dict model, baseline, rmse_gain, by_year {năm: ...}.
    """
    def block(part):
        """So mô hình với mốc lag-1 trên một phần dữ liệu.

        Args:
            part: một phần của `frame`.

        Returns:
        
            dict model, baseline (point_metrics) và rmse_gain = RMSE(baseline) - RMSE(model).
        """
        model, baseline = point_metrics(part), point_metrics(part, "prog_prior")
        return {"model": model, "baseline": baseline, "rmse_gain": baseline["rmse"] - model["rmse"]}
    result = block(frame)
    result["by_year"] = {int(y): block(part) for y, part in frame.groupby("score_year")}
    return result


def bootstrap_rmse_gain(frame: pd.DataFrame, reps: int, seed: int, a="prog_prior", b="mu") -> dict:
    """Khoảng tin cậy 95% của RMSE(a) - RMSE(b) bằng bootstrap theo trường (cụm), giữ tương quan trong trường.

    Args:
        frame: DataFrame có cutoff_rank, school_id và hai cột dự báo.
        reps: số lần lấy mẫu lại.
        seed: hạt giống ngẫu nhiên.
        a: cột dự báo đối chứng.
        b: cột dự báo được đánh giá.

    Returns:
        
        dict gain (giá trị điểm), ci_low, ci_high, reps, clusters (số trường). gain > 0 nghĩa là b tốt hơn a.
    """
    rng = np.random.default_rng(seed)
    se_a = (frame[TARGET] - frame[a]) ** 2
    se_b = (frame[TARGET] - frame[b]) ** 2
    by_school = pd.DataFrame({"school": frame.school_id, "a": se_a, "b": se_b}).groupby("school").agg(["sum", "count"])
    sums_a, sums_b = by_school[("a", "sum")].to_numpy(), by_school[("b", "sum")].to_numpy()
    counts = by_school[("a", "count")].to_numpy()
    picks = rng.integers(0, len(counts), size=(reps, len(counts)))
    n = counts[picks].sum(axis=1)
    gains = np.sqrt(sums_a[picks].sum(axis=1) / n) - np.sqrt(sums_b[picks].sum(axis=1) / n)
    point = rmse(frame[TARGET], frame[a]) - rmse(frame[TARGET], frame[b])
    return {"gain": float(point), "ci_low": float(np.quantile(gains, 0.025)),
            "ci_high": float(np.quantile(gains, 0.975)), "reps": reps, "clusters": int(len(counts))}


def forward_feature_selection(data: pd.DataFrame, candidates, params, dev_years, reps, seed, check_seeds=()) -> dict:
    """Chọn đặc trưng tiến dần trên các năm phát triển, bắt đầu từ mô hình rỗng (đặc tả mục 6.2, D20).

    Mô hình rỗng dự báo lag-1 cộng mức thay đổi trung bình của các năm học. Mỗi vòng thử thêm từng ứng viên còn lại, chọn
    ứng viên giảm RMSE ngoài mẫu nhiều nhất và chỉ nhận khi cận dưới khoảng tin cậy bootstrap 95% của mức giảm > 0, và
    điều kiện đó vẫn đúng khi huấn luyện lại với từng bộ seed trong `check_seeds`.

    Args:
        data: bảng Gold có nhãn.
        candidates: danh sách đặc trưng ứng viên (cả bể, đặc tả mục 5.5).
        params: siêu tham số LightGBM dùng khi chọn (khóa "seeds" là bộ seed chính).
        dev_years: các năm phát triển.
        reps: số lần bootstrap.
        seed: hạt giống ngẫu nhiên của bootstrap.
        check_seeds: các bộ seed khác để kiểm tra lại ứng viên được nhận (độ dao động do huấn luyện lại).

    Returns:
        dict features (đặc trưng đã chọn, theo thứ tự thêm vào) và steps (kết quả từng vòng, gồm mọi ứng viên và mức
        cải thiện so với lag-1).
    """
    def gain(features, name, run_params, previous=None):
        if previous is None:
            previous = expanding_predictions(data, features, run_params, dev_years, quantiles=False).mu.to_numpy()
        trial = expanding_predictions(data, features + [name], run_params, dev_years, quantiles=False)
        return trial, bootstrap_rmse_gain(trial.assign(previous=previous), reps, seed, a="previous", b="mu")

    features = []
    current = expanding_predictions(data, features, params, dev_years, quantiles=False)
    steps = [{"added": "base", "features": [], "rmse": rmse(current[TARGET], current.mu),
              "vs_lag1": bootstrap_rmse_gain(current, reps, seed)}]
    remaining = list(candidates)
    while remaining:
        trials = [(name, *gain(features, name, params, current.mu.to_numpy())) for name in remaining]
        trials.sort(key=lambda item: item[2]["gain"], reverse=True)
        name, trial, stats = trials[0]
        step = {"best": name, "gain": stats["gain"], "ci_low": stats["ci_low"], "ci_high": stats["ci_high"],
                "candidates": {n: s["gain"] for n, _, s in trials}}
        step["seed_check"] = [] if stats["ci_low"] <= 0 else [
            {"seeds": list(seeds), **gain(features, name, {**params, "seeds": list(seeds)})[1]} for seeds in check_seeds]
        if stats["ci_low"] <= 0 or any(check["ci_low"] <= 0 for check in step["seed_check"]):
            step["added"] = None
            steps.append(step)
            break
        features.append(name)
        remaining.remove(name)
        current = trial
        step.update({"added": name, "features": list(features), "rmse": rmse(current[TARGET], current.mu),
                     "vs_lag1": bootstrap_rmse_gain(current, reps, seed)})
        steps.append(step)
    return {"features": features, "steps": steps}


def tune(data: pd.DataFrame, features, base_params, space, dev_years) -> dict:
    """Chọn siêu tham số LightGBM bằng lưới đầy đủ, tiêu chí RMSE ngoài mẫu trên các năm phát triển.

    Args:
        data: bảng Gold có nhãn.
        features: đặc trưng đã chọn.
        base_params: siêu tham số nền.
        space: lưới tìm kiếm (dict num_leaves, min_child_samples, n_estimators). Không phải không gian raw/logit.
        dev_years: các năm phát triển.

    Returns:
        
        dict params (base_params ghép với bộ tốt nhất) và trials (RMSE của mọi bộ).
    """
    trials = []
    for leaves in space["num_leaves"]:
        for child in space["min_child_samples"]:
            for trees in space["n_estimators"]:
                params = {**base_params, "num_leaves": leaves, "min_child_samples": child, "n_estimators": trees}
                pred = expanding_predictions(data, features, params, dev_years, quantiles=False)
                trials.append({"num_leaves": leaves, "min_child_samples": child, "n_estimators": trees,
                               "rmse": rmse(pred[TARGET], pred.mu)})
    best = min(trials, key=lambda item: item["rmse"])
    params = {**base_params, **{k: best[k] for k in ("num_leaves", "min_child_samples", "n_estimators")}}
    return {"params": params, "trials": trials}
