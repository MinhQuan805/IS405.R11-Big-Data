"""Modeler (huấn luyện): LightGBM điểm và phân vị, kiểm định theo năm, chọn đặc trưng, hiệu chỉnh conformal.

Giao thức kiểm định (expanding window): dự báo năm y chỉ dùng mô hình học từ các năm < y.
Khoảng 80% được hiệu chỉnh theo Conformalized Quantile Regression (Romano và cộng sự, 2019), chuẩn hóa theo độ rộng:
điểm phù hợp E_i = max(q10_i - y_i, y_i - q90_i) / (q90_i - q10_i) tính trên năm y-1 (dự báo ngoài mẫu),
Q = lượng tử mức ceil((n+1)(1-alpha))/n của E, khoảng năm y là [q10 - Q·w, q90 + Q·w] với w = q90 - q10 (D22).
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
# Độ rộng tối thiểu khi chuẩn hóa điểm CQR, tránh chia cho 0 khi hai phân vị trùng nhau.
WIDTH_FLOOR = 1e-6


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

class NoChange:
    """Mô hình không có đặc trưng: phần thay đổi so với lag-1 là một hằng số.

    Mô hình điểm: hằng số 0, tức dự báo chính là mốc lag-1, trạng thái xuất phát của mọi quyết định (đặc tả mục 6.1, D21).
    Mô hình phân vị: phân vị thực nghiệm của phần thay đổi trên năm huấn luyện, đúng giá trị LightGBM không đặc trưng học
    được; nhờ đó mốc lag-1 có khoảng CQR và phát hành được như mọi mô hình khác (D23).
    """

    seeds, models = (), ()

    def __init__(self, value: float = 0.0):
        self.value = float(value)

    def predict(self, X) -> np.ndarray:
        """Trả hằng số `value` cho mọi dòng của X."""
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
        
        SeedEnsemble đã huấn luyện, hoặc NoChange khi `features` rỗng (mốc lag-1: 0 cho mô hình điểm, phân vị thực
        nghiệm `alpha` của phần thay đổi cho mô hình phân vị). Đầu ra là phần thay đổi; dùng predict_model để có dự báo
        trong không gian `space`.
    """
    target = to_space(train[TARGET], space) - lag1_offset(train, space)
    if not list(features):
        return NoChange(0.0 if objective == "regression" else np.quantile(target, alpha))
    settings = {**BASE_PARAMS, **params, "objective": objective}
    seeds = settings.pop("seeds", DEFAULT_SEEDS)
    if alpha is not None:
        settings["alpha"] = alpha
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


def cqr_scores(q_lo, q_hi, y) -> np.ndarray:
    """Điểm phù hợp CQR chuẩn hóa: max(q_lo - y, y - q_hi) / (q_hi - q_lo).

    Chia cho độ rộng để Q không phụ thuộc độ rộng khoảng của năm hiệu chỉnh (D22, #25): năm 2021 có khoảng thô rộng gấp
    khoảng 3 lần năm 2022, Q cộng thêm (không chuẩn hóa) âm tới mức làm khoảng 2022 bị lật. Điểm luôn >= -0,5.

    Args:
        q_lo: phân vị dưới (Series hoặc mảng).
        q_hi: phân vị trên, cùng kích thước, q_hi >= q_lo.
        y: nhãn trong cùng không gian.

    Returns:
        numpy array điểm phù hợp.
    """
    q_lo, q_hi, y = (np.asarray(v, dtype=float) for v in (q_lo, q_hi, y))
    return np.maximum(q_lo - y, y - q_hi) / np.maximum(q_hi - q_lo, WIDTH_FLOOR)


def conformal_bounds(q_lo, q_hi, q_hat: float):
    """Khoảng CQR chuẩn hóa [q_lo - Q·w, q_hi + Q·w], w = q_hi - q_lo.

    Q lấy từ cqr_scores nên Q >= -0,5, do đó lo <= hi luôn đúng (không cần chặn).

    Args:
        q_lo: phân vị dưới (Series hoặc mảng).
        q_hi: phân vị trên, cùng kích thước.
        q_hat: giá trị hiệu chỉnh conformal.

    Returns:
        (lo, hi) dạng numpy array.
    """
    q_lo, q_hi = np.asarray(q_lo, dtype=float), np.asarray(q_hi, dtype=float)
    width = np.maximum(q_hi - q_lo, WIDTH_FLOOR)
    lo, hi = q_lo - q_hat * width, q_hi + q_hat * width
    # Bảo đảm của D22 (#25): khoảng không lật khi phân vị không cắt nhau (cắt nhau được đếm riêng ở crossing_rate).
    assert np.all((lo <= hi + 1e-12) | (q_lo > q_hi)), "CQR cho khoảng lật: q_hat < -0,5?"
    return lo, hi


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
        scores = cqr_scores(previous.q10, previous.q90, previous.y_space)
        q_hat = conformal_quantile(scores, level)
        current = predictions.loc[predictions.score_year == year].copy()
        current["conformal_q"] = q_hat
        lo, hi = conformal_bounds(current.q10, current.q90, q_hat)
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


def cluster_bootstrap(schools, years, loss_a, loss_b, reps: int, seed: int, root=False) -> dict:
    """Khoảng tin cậy 95% của mức lợi loss(a) - loss(b) bằng bootstrap hai chiều: theo trường và theo năm.

    Mỗi lần lấy mẫu lại chọn có hoàn lại các trường và, độc lập, các năm; ô (trường, năm) có trọng số bằng tích số lần
    được chọn. Lấy theo trường giữ tương quan trong trường; lấy theo năm đưa dao động giữa các năm vào CI (D23, #24).
    Dùng chung cho mọi quyết định (đặc tả D21): RMSE (root=True, lấy căn của trung bình bình phương sai số) và log loss
    (root=False, trung bình log loss từng dòng).

    Args:
        schools: mã trường của từng dòng.
        years: năm của từng dòng.
        loss_a: mất mát từng dòng của phương án đối chứng (trạng thái hiện tại).
        loss_b: mất mát từng dòng của ứng viên.
        reps: số lần lấy mẫu lại.
        seed: hạt giống ngẫu nhiên.
        root: True thì so căn bậc hai của trung bình (RMSE từ bình phương sai số).

    Returns:
        dict gain (giá trị điểm), ci_low, ci_high, reps, clusters (số trường), years (số năm). gain > 0 nghĩa là ứng
        viên tốt hơn.
    """
    frame = pd.DataFrame({"school": np.asarray(schools), "year": np.asarray(years), "a": np.asarray(loss_a, dtype=float),
                          "b": np.asarray(loss_b, dtype=float), "n": 1.0})
    cells = frame.groupby(["school", "year"])[["a", "b", "n"]].sum()
    sums_a, sums_b, counts = (cells[c].unstack(fill_value=0.0).to_numpy() for c in ("a", "b", "n"))
    n_school, n_year = counts.shape
    rng = np.random.default_rng(seed)
    w_school = np.stack([np.bincount(row, minlength=n_school) for row in rng.integers(0, n_school, (reps, n_school))])
    w_year = np.stack([np.bincount(row, minlength=n_year) for row in rng.integers(0, n_year, (reps, n_year))])

    def weighted(matrix):
        return np.einsum("rs,sy,ry->r", w_school, matrix, w_year)

    finish = np.sqrt if root else (lambda value: value)
    n = weighted(counts)
    gains = finish(weighted(sums_a) / n) - finish(weighted(sums_b) / n)
    point = finish(sums_a.sum() / counts.sum()) - finish(sums_b.sum() / counts.sum())
    return {"gain": float(point), "ci_low": float(np.quantile(gains, 0.025)),
            "ci_high": float(np.quantile(gains, 0.975)), "se": float(np.std(gains, ddof=1)), "reps": reps,
            "clusters": int(n_school), "years": int(n_year)}


def accept(stats: dict, seed_checks=()) -> bool:
    """Quy tắc nhận chung của mọi quyết định (đặc tả D21): cận dưới CI 95% của mức lợi > 0, và vẫn > 0 với mọi bộ seed kiểm tra.

    Args:
        stats: kết quả cluster_bootstrap của ứng viên so với trạng thái hiện tại.
        seed_checks: kết quả cluster_bootstrap của cùng phép so khi huấn luyện lại với các bộ seed khác.

    Returns:
        True nếu ứng viên được nhận.
    """
    return stats["ci_low"] > 0 and all(check["ci_low"] > 0 for check in seed_checks)


def correlated_groups(frame: pd.DataFrame, features, threshold: float) -> list:
    """Nhóm đặc trưng tương quan mạnh: thành phần liên thông của đồ thị nối hai đặc trưng có |Spearman| > threshold.

    Mỗi nhóm được thử như một ứng viên khối trong bước chọn tiến dần, để không bỏ sót đặc trưng chỉ có ích khi đi cùng nhau
    (đặc tả D21).

    Args:
        frame: dữ liệu để tính tương quan (chỉ năm phát triển và trước đó).
        features: danh sách đặc trưng.
        threshold: ngưỡng |Spearman|, ví dụ 0.9.

    Returns:
        Danh sách nhóm (mỗi nhóm là list đặc trưng theo thứ tự `features`), chỉ gồm nhóm có từ 2 đặc trưng.
    """
    corr = frame[list(features)].corr(method="spearman").abs()
    parent = {name: name for name in features}

    def root(name):
        while parent[name] != name:
            name = parent[name]
        return name
    for i, a in enumerate(features):
        for b in features[i + 1:]:
            if corr.loc[a, b] > threshold:
                parent[root(a)] = root(b)
    groups = {}
    for name in features:
        groups.setdefault(root(name), []).append(name)
    return [members for members in groups.values() if len(members) > 1]


def bootstrap_rmse_gain(frame: pd.DataFrame, reps: int, seed: int, a="prog_prior", b="mu") -> dict:
    """Khoảng tin cậy 95% của RMSE(a) - RMSE(b) bằng bootstrap hai chiều theo trường và năm (cluster_bootstrap).

    Args:
        frame: DataFrame có cutoff_rank, school_id, score_year và hai cột dự báo.
        reps: số lần lấy mẫu lại.
        seed: hạt giống ngẫu nhiên.
        a: cột dự báo đối chứng.
        b: cột dự báo được đánh giá.

    Returns:
        
        dict gain (giá trị điểm), ci_low, ci_high, reps, clusters (số trường). gain > 0 nghĩa là b tốt hơn a.
    """
    return cluster_bootstrap(frame.school_id, frame.score_year, (frame[TARGET] - frame[a]) ** 2,
                             (frame[TARGET] - frame[b]) ** 2, reps, seed, root=True)


def _compare(data, features, previous_features, params, dev_years, reps, seed, check_seeds, previous=None):
    """So mô hình có `features` với mô hình có `previous_features` trên năm phát triển, theo quy tắc chung (D21).

    Args:
        data: bảng Gold có nhãn.
        features: đặc trưng của ứng viên.
        previous_features: đặc trưng của trạng thái hiện tại.
        params: siêu tham số (dict, hoặc cặp (của trạng thái hiện tại, của ứng viên) khi so siêu tham số).
        dev_years: các năm phát triển.
        reps, seed: cấu hình bootstrap.
        check_seeds: các bộ seed kiểm tra; chỉ chạy khi bộ seed chính đã đạt.
        previous: dự báo của trạng thái hiện tại với bộ seed chính (bỏ qua để tính lại).

    Returns:
        (trial, stats, seed_check): dự báo ngoài mẫu của ứng viên, kết quả cluster_bootstrap, và danh sách kết quả với
        từng bộ seed kiểm tra.
    """
    old_params, new_params = params if isinstance(params, tuple) else (params, params)

    def run(feats, run_params, seeds=None):
        run_params = run_params if seeds is None else {**run_params, "seeds": list(seeds)}
        return expanding_predictions(data, feats, run_params, dev_years, quantiles=False)

    if previous is None:
        previous = run(previous_features, old_params).mu.to_numpy()
    trial = run(features, new_params)
    stats = bootstrap_rmse_gain(trial.assign(previous=previous), reps, seed, a="previous", b="mu")
    seed_check = [] if stats["ci_low"] <= 0 else [
        {"seeds": list(seeds), **bootstrap_rmse_gain(
            run(features, new_params, seeds).assign(previous=run(previous_features, old_params, seeds).mu.to_numpy()),
            reps, seed, a="previous", b="mu")} for seeds in check_seeds]
    return trial, stats, seed_check


def forward_feature_selection(data: pd.DataFrame, candidates: dict, params, dev_years, reps, seed,
                              check_seeds=()) -> dict:
    """Bước 1 của chuỗi quyết định (đặc tả mục 6.1, D21): chọn đặc trưng tiến dần, xuất phát từ mốc lag-1.

    Mỗi vòng thử thêm từng ứng viên còn lại (đặc trưng lẻ hoặc khối đặc trưng tương quan), lấy ứng viên giảm RMSE ngoài
    mẫu nhiều nhất và nhận nó theo quy tắc chung `accept`. Vòng đầu so với lag-1, nên mức lợi vòng đầu của mỗi đặc trưng
    chính là "hơn lag-1 bao nhiêu khi dùng một mình".

    Args:
        data: bảng Gold có nhãn.
        candidates: dict tên ứng viên -> danh sách đặc trưng (một đặc trưng, hoặc cả khối).
        params: siêu tham số LightGBM dùng khi chọn (khóa "seeds" là bộ seed chính).
        dev_years: các năm phát triển.
        reps: số lần bootstrap.
        seed: hạt giống ngẫu nhiên của bootstrap.
        check_seeds: các bộ seed kiểm tra lại ứng viên tốt nhất.

    Returns:
        dict features (đặc trưng đã chọn, theo thứ tự thêm vào) và steps (mỗi vòng: ứng viên tốt nhất, mức lợi, CI,
        kiểm tra seed, có nhận không, và mức lợi kèm CI của mọi ứng viên).
    """
    features = []
    current = expanding_predictions(data, features, params, dev_years, quantiles=False)
    steps = [{"added": "lag1", "features": [], "rmse": rmse(current[TARGET], current.mu)}]
    remaining = dict(candidates)
    while remaining:
        trials = []
        for name, members in remaining.items():
            trial, stats, _ = _compare(data, features + [f for f in members if f not in features], features, params,
                                       dev_years, reps, seed, (), current.mu.to_numpy())
            trials.append((name, trial, stats))
        trials.sort(key=lambda item: item[2]["gain"], reverse=True)
        name, trial, stats = trials[0]
        added = features + [f for f in remaining[name] if f not in features]
        seed_check = [] if stats["ci_low"] <= 0 else _compare(data, added, features, params, dev_years, reps, seed,
                                                                check_seeds, current.mu.to_numpy())[2]
        step = {"best": name, "members": remaining[name], "gain": stats["gain"], "ci_low": stats["ci_low"],
                "ci_high": stats["ci_high"], "seed_check": seed_check,
                "candidates": {n: {k: s[k] for k in ("gain", "ci_low", "ci_high")} for n, _, s in trials}}
        if not accept(stats, seed_check):
            steps.append({**step, "added": None})
            break
        features, current = added, trial
        remaining = {n: m for n, m in remaining.items() if not set(m) <= set(features)}
        steps.append({**step, "added": name, "features": list(features), "rmse": rmse(current[TARGET], current.mu)})
    return {"features": features, "steps": steps}


TUNED_KEYS = ("num_leaves", "min_child_samples", "n_estimators")


def one_se_best(trials: list, reps: int, seed: int) -> dict:
    """Quy tắc một sai số chuẩn (D26) trên lưới: bộ đơn giản nhất có RMSE không kém bộ tốt nhất quá một sai số chuẩn.

    Mỗi bộ được so với bộ tốt nhất bằng bootstrap ghép cặp (cluster_bootstrap, theo trường × năm): hiệu RMSE và sai số
    chuẩn của hiệu, lấy từ phân phối bootstrap. Bộ đủ điều kiện khi hiệu <= sai số chuẩn. Trong các bộ đủ điều kiện, bộ
    đơn giản nhất là bộ có (num_leaves, n_estimators) nhỏ nhất, tie-break bằng min_child_samples lớn nhất (điều hòa mạnh hơn).

    Args:
        trials: danh sách dict TUNED_KEYS, rmse và pred (DataFrame school_id, score_year, cutoff_rank, mu; cùng thứ tự dòng).
        reps, seed: cấu hình bootstrap.

    Returns:
        dict trial được chọn (không có khóa pred), kèm `diff` và `se` so với bộ tốt nhất.
    """
    best = min(trials, key=lambda item: item["rmse"])
    ref = best["pred"]
    eligible = []
    for trial in trials:
        keys = trial["pred"][["school_id", "score_year"]].to_numpy()
        assert (keys == ref[["school_id", "score_year"]].to_numpy()).all(), "các bộ phải cùng thứ tự dòng"
        if trial is best:
            stats = {"gain": 0.0, "se": 0.0}
        else:
            stats = cluster_bootstrap(ref.school_id, ref.score_year, (trial["pred"][TARGET] - trial["pred"].mu) ** 2,
                                      (ref[TARGET] - ref.mu) ** 2, reps, seed, root=True)
        if stats["gain"] <= stats["se"]:
            eligible.append((trial, stats))
    trial, stats = min(eligible, key=lambda item: (item[0]["num_leaves"], item[0]["n_estimators"],
                                                   -item[0]["min_child_samples"]))
    return {**{k: trial[k] for k in (*TUNED_KEYS, "rmse")}, "diff": stats["gain"], "se": stats["se"]}


def tune(data: pd.DataFrame, features, base_params, space, dev_years, reps, seed, check_seeds=()) -> dict:
    """Bước 2 của chuỗi quyết định (D21, D26): lưới siêu tham số, chọn bộ theo quy tắc một sai số chuẩn rồi nhận nó
    chỉ khi nó hơn bộ mặc định theo `accept`.

    Args:
        data: bảng Gold có nhãn.
        features: đặc trưng đã chọn.
        base_params: siêu tham số mặc định (trạng thái hiện tại).
        space: lưới tìm kiếm (dict num_leaves, min_child_samples, n_estimators). Không phải không gian raw/logit.
        dev_years: các năm phát triển.
        reps, seed: cấu hình bootstrap.
        check_seeds: các bộ seed kiểm tra.

    Returns:
        dict params (bộ được dùng: bộ chọn theo một sai số chuẩn nếu được nhận, ngược lại bộ mặc định), best (bộ chọn
        theo một sai số chuẩn, kèm diff và se so với bộ có RMSE thấp nhất), argmin (bộ có RMSE thấp nhất), accepted,
        gain, ci_low, ci_high, seed_check và trials (RMSE của mọi bộ).
    """
    trials = []
    for leaves in space["num_leaves"]:
        for child in space["min_child_samples"]:
            for trees in space["n_estimators"]:
                params = {**base_params, "num_leaves": leaves, "min_child_samples": child, "n_estimators": trees}
                pred = expanding_predictions(data, features, params, dev_years, quantiles=False)
                trials.append({"num_leaves": leaves, "min_child_samples": child, "n_estimators": trees,
                               "rmse": rmse(pred[TARGET], pred.mu), "pred": pred})
    chosen = one_se_best(trials, reps, seed)
    argmin = min(trials, key=lambda item: item["rmse"])
    best_params = {**base_params, **{k: chosen[k] for k in TUNED_KEYS}}
    _, stats, seed_check = _compare(data, features, features, (base_params, best_params), dev_years, reps, seed,
                                    check_seeds)
    accepted = accept(stats, seed_check)
    report = [{k: t[k] for k in (*TUNED_KEYS, "rmse")} for t in trials]
    return {"params": best_params if accepted else base_params, "best": chosen,
            "argmin": {k: argmin[k] for k in (*TUNED_KEYS, "rmse")}, "accepted": accepted,
            **{k: stats[k] for k in ("gain", "ci_low", "ci_high")}, "seed_check": seed_check, "trials": report}
