"""Giai đoạn huấn luyện của Modeler: chuỗi quyết định theo một quy tắc chung (chọn đặc trưng, tinh chỉnh, chọn phân
phối), kiểm định theo năm, phát hành (đặc tả mục 6, D21)."""
import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from admission_core.contracts import QUANTILES, SCHEMA_VERSION, TARGET
from admission_core.modeler.features import CANDIDATE_FEATURES, validate_gold
from admission_core.modeler.training import (SPACES, accept, bootstrap_rmse_gain, calibrate, cluster_bootstrap,
                                             conformal_bounds, conformal_quantile, correlated_groups, cqr_scores,
                                             evaluate, expanding_predictions, fit_model, forward_feature_selection, from_space,
                                             interval_metrics, labelled, predict_model, tune)
from admission_core.probability import LOG_RANK_GRID, calibration_table, row_log_loss, sigma_from_interval
from admission_core.release import publish_release


def _write_json(path, payload):
    """Ghi một đối tượng ra tệp JSON UTF-8, tự tạo thư mục cha.

    Args:
        path: đường dẫn tệp đích (Path).
        payload: đối tượng cần ghi. NaN/vô cực bị từ chối; số numpy được chuyển bởi _json_default.

    Returns:
        
        None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False, default=_json_default),
                    encoding="utf-8")


def _json_default(value):
    """Chuyển số nguyên và số thực numpy sang kiểu Python khi ghi JSON.

    Args:
        value: giá trị json không tự tuần tự hóa được.

    Returns:
        
        int hoặc float.

    Lỗi:
        TypeError với kiểu khác.
    """
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    raise TypeError(type(value))


def load_gold(config) -> pd.DataFrame:
    """Đọc bảng Gold sang pandas và kiểm tra bất biến.

    Args:
        config: Config.

    Returns:
        
        DataFrame Gold sắp theo school_id, score_code, score_year.

    Lỗi:
        ValueError từ validate_gold nếu vi phạm bất biến.
    """
    gold = pd.read_parquet(config.lake("gold", "program_features"))
    gold["blocks"] = gold["blocks"].map(list)
    validate_gold(gold)
    # Thứ tự dòng ảnh hưởng tới lấy mẫu con của LightGBM (subsample); sắp theo PROGRAM_KEYS để kết quả tái lập được giữa
    # pipeline và notebook (cùng hàm này).
    return gold.sort_values(["school_id", "score_code", "score_year"]).reset_index(drop=True)


def _probability_scores(frame, mu_column, sigma, space="raw") -> dict:
    """Chỉ số độ tin cậy xác suất trên lưới đều và lưới log.

    Args:
        frame: dự báo ngoài mẫu có cutoff_rank và cột trung bình.
        mu_column: tên cột trung bình phân phối, ví dụ "mu_space" hoặc "prog_prior".
        sigma: mảng độ lệch chuẩn tương ứng từng dòng.
        space: "raw" hoặc "logit".

    Returns:
        
        Kết quả calibration_table trên RANK_GRID, thêm khóa log_grid chứa brier, log_loss, ece trên LOG_RANK_GRID.
    """
    mu, actual = frame[mu_column].to_numpy(), frame[TARGET].to_numpy()
    uniform = calibration_table(mu, sigma, actual, space=space)
    log_grid = calibration_table(mu, sigma, actual, grid=LOG_RANK_GRID, space=space)
    uniform["log_grid"] = {k: log_grid[k] for k in ("brier", "log_loss", "ece")}
    return uniform


def _distribution_oof(data, features, params, years, level, space):
    """Dự báo ngoài mẫu đã hiệu chỉnh conformal và hai phương án sigma cho một không gian.

    Args:
        data: bảng Gold có nhãn.
        features: đặc trưng đã chọn.
        params: siêu tham số đã tinh chỉnh.
        years: các năm cần dự báo ngoài mẫu.
        level: mức bao phủ.
        space: "raw" hoặc "logit".

    Returns:
        
        Kết quả calibrate thêm cột sigma_interval (từ khoảng 80%) và sigma_residual (độ lệch chuẩn sai số năm trước).
    """
    oof = calibrate(expanding_predictions(data, features, params, years, space=space), level)
    oof["sigma_interval"] = sigma_from_interval(oof.lo_space, oof.hi_space)
    oof["sigma_residual"] = np.maximum(oof.residual_sd_prev, 1e-4)
    return oof


def _fit_distribution(data, forecast, features, params, space, sigma_method, last_oof, level):
    """Mô hình phân phối cuối cùng trong không gian `space`, khoảng conformal từ dự báo ngoài mẫu năm cuối.

    Args:
        data: bảng Gold có nhãn (mọi năm).
        forecast: các dòng năm dự báo.
        features: đặc trưng đã chọn.
        params: siêu tham số đã tinh chỉnh.
        space: "raw" hoặc "logit".
        sigma_method: "interval" hoặc "residual".
        last_oof: dự báo ngoài mẫu của năm có nhãn cuối, dùng làm tập hiệu chỉnh.
        level: mức bao phủ.

    Returns:
        
        (out, models, q_hat):
            out: DataFrame theo chỉ số của `forecast` với dist_mu, dist_sigma (không gian `space`),
                q10, q50, q90, lo, hi (thang cutoff_rank).
            models: dict tên -> SeedEnsemble (mô hình điểm và ba mô hình phân vị).
            q_hat: giá trị hiệu chỉnh conformal.
    """
    q_hat = conformal_quantile(cqr_scores(last_oof.q10, last_oof.q90, last_oof.y_space), level)
    models = {"point_" + space: fit_model(data, features, params, space=space)}
    for q in QUANTILES:
        models[f"q{int(q * 100)}_{space}"] = fit_model(data, features, params, "quantile", q, space)
    point = predict_model(models["point_" + space], forecast, features, space)
    raw = np.sort(np.column_stack([predict_model(models[f"q{int(q * 100)}_{space}"], forecast, features, space)
                                   for q in QUANTILES]), axis=1)
    lo, hi = conformal_bounds(raw[:, 0], raw[:, 2], q_hat)
    if space == "raw":
        point, raw, lo, hi = np.clip(point, 0, 1), np.clip(raw, 0, 1), np.clip(lo, 0, 1), np.clip(hi, 0, 1)
    out = pd.DataFrame(index=forecast.index)
    out["dist_mu"] = point
    if sigma_method == "interval":
        out["dist_sigma"] = sigma_from_interval(lo, hi)
    else:
        out["dist_sigma"] = max(float(np.sqrt(np.mean((last_oof.y_space - last_oof.mu_space) ** 2))), 1e-4)
    for index, q in enumerate(QUANTILES):
        out[f"q{int(q * 100)}"] = from_space(raw[:, index], space)
    out["lo"], out["hi"] = from_space(lo, space), from_space(hi, space)
    return out, models, q_hat


def run_training(config) -> dict:
    """Chạy tầng huấn luyện: chuỗi quyết định (đặc trưng, siêu tham số, phân phối), kiểm định theo năm, phát hành.

    Mọi quyết định xuất phát từ mốc lag-1 và theo một quy tắc (đặc tả D21): ứng viên được nhận chỉ khi cận dưới CI 95% của
    mức lợi so với trạng thái hiện tại > 0 trên năm phát triển. Bản phát hành là kết quả của chuỗi quyết định. Ghi
    reports/evaluation.json và reports/out_of_time_predictions.parquet. Holdout chỉ để báo cáo.

    Args:
        config: Config. Dùng các mục evaluation, model, scope.

    Returns:
        
        dict báo cáo đánh giá (nội dung evaluation.json), thêm khóa release khi có phát hành.
    """
    started = time.perf_counter()
    ev = config["evaluation"]
    dev, holdout = list(ev["development_years"]), list(ev["holdout_years"])
    level, reps, seed = float(ev["interval_level"]), int(ev["bootstrap_reps"]), int(ev["seed"])
    gold = load_gold(config)
    data = labelled(gold)

    # Bước 1, 2: đặc trưng và siêu tham số, tiêu chí RMSE ngoài mẫu của mô hình điểm trên năm phát triển.
    model_cfg = config["model"]
    base_params = {**model_cfg["params"], "seeds": list(model_cfg["seeds"])}
    check_seeds = [list(seeds) for seeds in model_cfg["check_seeds"]]
    groups = correlated_groups(data.loc[data.score_year <= max(dev)], CANDIDATE_FEATURES, model_cfg["group_threshold"])
    candidates = {name: [name] for name in CANDIDATE_FEATURES}
    candidates.update({"group:" + "+".join(members): members for members in groups})
    selection = forward_feature_selection(data, candidates, base_params, dev, reps, seed, check_seeds)
    # Bước 1 không nhận đặc trưng nào thì mô hình điểm là mốc lag-1 (NoChange); các bước sau chạy như thường (D23).
    features = selection["features"]
    predictor = "lightgbm" if features else "lag1"
    tuning = tune(data, features, base_params, model_cfg["search_space"], dev, reps, seed, check_seeds)
    params = tuning["params"]
    # Ablation: bỏ từng thay đổi đã nhận khỏi mô hình cuối, đo mức mất trên năm phát triển (cùng quy tắc so sánh).
    final_dev = expanding_predictions(data, features, params, dev, quantiles=False)
    ablation = {name: bootstrap_rmse_gain(final_dev.assign(previous=expanding_predictions(
        data, [f for f in features if f != name], params, dev, quantiles=False).mu.to_numpy()),
        reps, seed, a="previous", b="mu") for name in features}
    if tuning["accepted"]:
        ablation["params"] = bootstrap_rmse_gain(final_dev.assign(previous=expanding_predictions(
            data, features, base_params, dev, quantiles=False).mu.to_numpy()), reps, seed, a="previous", b="mu")

    # 2. Dự báo ngoài mẫu mọi năm (năm đầu chỉ để hiệu chỉnh năm kế tiếp) trong hai không gian.
    first_test = int(data.score_year.min()) + 1
    years = list(range(first_test, int(data.score_year.max()) + 1))
    oofs = {space: _distribution_oof(data, features, params, years, level, space) for space in SPACES}
    point_oof = oofs["raw"]
    # Phân phối của mốc lag-1: mô hình không đặc trưng, raw / interval (khoảng CQR quanh prog_prior từ phân vị thực
    # nghiệm của phần thay đổi). Cùng định nghĩa với bản phát hành khi không nhận gì (D23).
    lag1_oof = oofs["raw"] if not features else _distribution_oof(data, [], base_params, years, level, "raw")
    base = lag1_oof

    # Bước 3: phân phối. Phương án có log loss thấp nhất (lưới đều = trọng số dân số thí sinh) phải hơn phân phối của mốc
    # lag-1 theo cùng quy tắc, bootstrap hai chiều trên log loss từng chương trình.
    keys = ["school_id", "score_code", "score_year"]
    dist_candidates = {}
    for space, oof in oofs.items():
        part = oof.loc[oof.score_year.isin(dev)]
        for method in ("interval", "residual"):
            dist_candidates[f"{space}/{method}"] = _probability_scores(part, "mu_space",
                                                                       part[f"sigma_{method}"].to_numpy(), space)
    chosen = min(dist_candidates, key=lambda name: dist_candidates[name]["log_loss"])
    space, sigma_method = chosen.split("/")
    dist_oof = oofs[space]
    # Cùng các dòng với phương án được chọn (năm đầu của backtest không có khoảng CQR nên không có trong dist_oof).
    dev_base = base.merge(dist_oof.loc[dist_oof.score_year.isin(dev), keys], on=keys, validate="one_to_one")
    part = dev_base[keys].merge(dist_oof, on=keys, validate="one_to_one")
    distribution_test = cluster_bootstrap(
        dev_base.school_id, dev_base.score_year,
        row_log_loss(dev_base.prog_prior, dev_base.sigma_interval, dev_base[TARGET]),
        row_log_loss(part.mu_space, part[f"sigma_{sigma_method}"], part[TARGET], space=space), reps, seed)
    distribution_accepted = accept(distribution_test)
    if not distribution_accepted:
        # Giữ trạng thái hiện tại: phân phối của mốc lag-1 (mô hình không đặc trưng, raw / interval) (D21, D23).
        features, params, predictor = [], base_params, "lag1"
        chosen, space, sigma_method = "raw/interval", "raw", "interval"
        point_oof = dist_oof = lag1_oof

    # Điểm năm phát triển tính trên cùng các dòng với bước 2 (mọi năm phát triển, kể cả năm đầu không có khoảng CQR).
    dev_point = expanding_predictions(data, features, params, dev, quantiles=False)
    hold_point = point_oof.loc[point_oof.score_year.isin(holdout)]
    dev_dist, hold_dist = (dist_oof.loc[dist_oof.score_year.isin(y)] for y in (dev, holdout))
    hold_base = base.loc[base.score_year.isin(holdout)]
    holdout_report = {
        "lightgbm": {**evaluate(hold_point), "interval": interval_metrics(hold_dist),
                     "interval_by_year": {int(y): interval_metrics(p) for y, p in hold_dist.groupby("score_year")}},
        "baseline_interval": {"coverage_calibrated": float(((hold_base[TARGET] >= hold_base.lo) &
                                                             (hold_base[TARGET] <= hold_base.hi)).mean()),
                              "width_calibrated": float((hold_base.hi - hold_base.lo).mean())},
        "rmse_gain_bootstrap": bootstrap_rmse_gain(hold_point, reps, seed),
        "probability": {"lightgbm": _probability_scores(hold_dist, "mu_space",
                                                        hold_dist[f"sigma_{sigma_method}"].to_numpy(), space),
                        "baseline": _probability_scores(hold_base, "prog_prior", hold_base.sigma_interval.to_numpy())},
    }
    # Holdout chỉ để báo cáo: bản phát hành là kết quả của chuỗi quyết định trên năm phát triển (D21), không xem holdout.
    report = {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="seconds"),
        "protocol": {"development_years": dev, "holdout_years": holdout, "interval_level": level,
                     "backtest_years": sorted(int(y) for y in dist_oof.score_year.unique()),
                     "bootstrap": f"bootstrap hai chiều theo trường và năm, {reps} lần", "seed": seed},
        "predictor": predictor,
        "feature_selection": {**selection, "groups": groups}, "tuning": tuning, "features": features, "params": params,
        "distribution": {"chosen": chosen, "space": space, "sigma_method": sigma_method,
                         "development": dist_candidates, "vs_lag1": distribution_test,
                         "accepted": distribution_accepted},
        "decisions": [
            {"step": "features", "accepted": selection["features"],
             "rounds": [{k: st[k] for k in ("best", "gain", "ci_low", "ci_high", "added")}
                        for st in selection["steps"][1:]]},
            {"step": "params", "accepted": tuning["accepted"],
             **{k: tuning[k] for k in ("gain", "ci_low", "ci_high")}},
            {"step": "distribution", "accepted": distribution_accepted, "chosen": chosen,
             **{k: distribution_test[k] for k in ("gain", "ci_low", "ci_high")}}],
        "ablation": ablation,
        "development": {**evaluate(dev_point), "interval": interval_metrics(dev_dist),
                        "interval_by_year": {int(y): interval_metrics(p) for y, p in dev_dist.groupby("score_year")}},
        "holdout": holdout_report,
    }
    report["seconds"] = round(time.perf_counter() - started, 1)
    _write_json(config.path("reports") / "evaluation.json", report)
    keep = ["school_id", "score_code", "score_year", TARGET, "prog_prior", "mu"]
    export = point_oof[keep].merge(
        dist_oof[["school_id", "score_code", "score_year", "space", "mu_space", "y_space", "q10", "q50", "q90",
                  "quantiles_crossed", "conformal_q", "lo", "hi", "sigma_interval", "sigma_residual"]],
        on=["school_id", "score_code", "score_year"], validate="one_to_one")
    export.to_parquet(config.path("reports") / "out_of_time_predictions.parquet", index=False)
    # 4. Bản phát hành: mô hình điểm (thang cutoff_rank) + mô hình phân phối (không gian đã chọn), học trên mọi năm có nhãn.
    last = int(data.score_year.max())
    forecast = gold.loc[gold.score_year == config.scope["forecast_year"]].copy()
    point_model = fit_model(data, features, params)
    forecast["mu"] = np.clip(predict_model(point_model, forecast, features), 0, 1)
    dist, models, q_hat = _fit_distribution(data, forecast, features, params, space, sigma_method,
                                            dist_oof.loc[dist_oof.score_year == last], level)
    models["point"] = point_model
    forecast = forecast.join(dist)
    # Lịch sử dự báo: dự báo ngoài mẫu của mọi năm (mỗi năm chỉ học từ các năm trước), hiển thị kèm mọi dự báo.
    backtest = export.assign(dist_mu=lambda f: f.mu_space, dist_sigma=lambda f: f[f"sigma_{sigma_method}"],
                             holdout=lambda f: f.score_year.isin(holdout))
    distribution = {"space": space, "sigma_method": sigma_method}
    report["release"] = publish_release(config, report, features, models, forecast, backtest, q_hat, distribution)
    _write_json(config.path("reports") / "evaluation.json", report)
    return report


