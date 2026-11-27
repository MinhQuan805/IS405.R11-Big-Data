"""Giai đoạn huấn luyện của Modeler: chọn đặc trưng, tinh chỉnh, kiểm định theo năm, chọn phân phối, cổng chất
lượng, phát hành (đặc tả mục 6)."""
import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from admission_core.contracts import QUANTILES, SCHEMA_VERSION, TARGET
from admission_core.modeler.features import validate_gold
from admission_core.modeler.training import (SPACES, bootstrap_rmse_gain, calibrate, conformal_quantile, evaluate,
                                             expanding_predictions, fit_model, forward_feature_selection, from_space,
                                             interval_metrics, labelled, tune)
from admission_core.probability import LOG_RANK_GRID, calibration_table, sigma_from_interval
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
    # Thứ tự dòng ảnh hưởng tới lấy mẫu con của LightGBM (subsample); giữ thứ tự của Gold (PROGRAM_KEYS), giống bản
    # tham chiếu prototype.py, để kết quả tái lập được giữa pipeline và notebook.
    return gold.sort_values(["school_id", "score_code", "score_year"]).reset_index(drop=True)


def _baseline_frame(frame: pd.DataFrame, level: float) -> pd.DataFrame:
    """Mốc so sánh lag-1 với khoảng conformal đối xứng từ |sai số| năm trước.

    Args:
        frame: bảng Gold có nhãn (cần cutoff_rank, prog_prior, score_year).
        level: mức bao phủ, ví dụ 0.8.

    Returns:
        
        `frame` (bỏ năm đầu không có năm trước) thêm cột lo, hi (prog_prior ± q_hat, kẹp về [0, 1]) và conformal_q.
    """
    rows = []
    for year in sorted(frame.score_year.unique()):
        previous = frame.loc[frame.score_year == year - 1]
        if previous.empty:
            continue
        q_hat = conformal_quantile(np.abs(previous[TARGET] - previous.prog_prior).to_numpy(), level)
        current = frame.loc[frame.score_year == year].copy()
        current["lo"] = np.clip(current.prog_prior - q_hat, 0, 1)
        current["hi"] = np.clip(current.prog_prior + q_hat, 0, 1)
        current["conformal_q"] = q_hat
        rows.append(current)
    return pd.concat(rows, ignore_index=True)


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
    q_hat = conformal_quantile(np.maximum(last_oof.q10 - last_oof.y_space,
                                          last_oof.y_space - last_oof.q90).to_numpy(), level)
    models = {"point_" + space: fit_model(data, features, params, space=space)}
    for q in QUANTILES:
        models[f"q{int(q * 100)}_{space}"] = fit_model(data, features, params, "quantile", q, space)
    point = models["point_" + space].predict(forecast[features])
    raw = np.sort(np.column_stack([models[f"q{int(q * 100)}_{space}"].predict(forecast[features])
                                   for q in QUANTILES]), axis=1)
    lo, hi = raw[:, 0] - q_hat, raw[:, 2] + q_hat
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
    """Chạy tầng huấn luyện: chọn đặc trưng, tinh chỉnh, kiểm định theo năm, chọn phân phối, cổng chất lượng, phát hành.

    Ghi reports/evaluation.json và reports/out_of_time_predictions.parquet. Nếu qua cổng chất lượng thì phát hành
    LightGBM; nếu không thì phát hành mốc lag-1 khi khoảng của nó đạt độ bao phủ; ngược lại không phát hành.

    Args:
        config: Config. Dùng các mục evaluation, model, quality_gate, scope.

    Returns:
        
        dict báo cáo đánh giá (nội dung evaluation.json), thêm khóa release khi có phát hành.
    """
    started = time.perf_counter()
    ev = config["evaluation"]
    dev, holdout = list(ev["development_years"]), list(ev["holdout_years"])
    level, reps, seed = float(ev["interval_level"]), int(ev["bootstrap_reps"]), int(ev["seed"])
    gold = load_gold(config)
    data = labelled(gold)

    # 1. Đặc trưng và siêu tham số: chỉ dùng năm phát triển, tiêu chí RMSE ngoài mẫu của mô hình điểm.
    model_cfg = config["model"]
    base_params = {**model_cfg["params"], "seeds": list(model_cfg["seeds"])}
    selection = forward_feature_selection(data, model_cfg["candidate_features"], model_cfg["base_features"],
                                          base_params, dev, reps, seed)
    features = selection["features"]
    tuning = tune(data, features, base_params, model_cfg["search_space"], dev)
    params = tuning["params"]

    # 2. Dự báo ngoài mẫu mọi năm (năm đầu chỉ để hiệu chỉnh năm kế tiếp) trong hai không gian.
    first_test = int(data.score_year.min()) + 1
    years = list(range(first_test, int(data.score_year.max()) + 1))
    oofs = {space: _distribution_oof(data, features, params, years, level, space) for space in SPACES}
    point_oof = oofs["raw"]
    base = _baseline_frame(data.loc[data.score_year >= first_test - 1], level)
    base = base.loc[base.score_year.isin(years)]
    base["sigma_interval"] = sigma_from_interval(base.lo, base.hi)

    # 3. Chọn không gian phân phối và cách tính sigma bằng log loss (lưới đều = trọng số dân số thí sinh) trên năm phát triển.
    candidates = {}
    for space, oof in oofs.items():
        part = oof.loc[oof.score_year.isin(dev)]
        for method in ("interval", "residual"):
            candidates[f"{space}/{method}"] = _probability_scores(part, "mu_space", part[f"sigma_{method}"].to_numpy(),
                                                                  space)
    chosen = min(candidates, key=lambda name: candidates[name]["log_loss"])
    space, sigma_method = chosen.split("/")
    dist_oof = oofs[space]

    dev_point, hold_point = (point_oof.loc[point_oof.score_year.isin(y)] for y in (dev, holdout))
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
    gate_cfg = config["quality_gate"]
    gain = holdout_report["rmse_gain_bootstrap"]
    coverage = holdout_report["lightgbm"]["interval"]["coverage_calibrated"]
    checks = {"beats_baseline": gain["ci_low"] > 0,
              "coverage_in_range": gate_cfg["min_coverage"] <= coverage <= gate_cfg["max_coverage"]}
    base_cov = holdout_report["baseline_interval"]["coverage_calibrated"]
    passed = all(checks.values())
    predictor = "lightgbm" if passed else "baseline_lag1"
    if not passed and not gate_cfg["min_coverage"] <= base_cov <= gate_cfg["max_coverage"]:
        predictor = None

    report = {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="seconds"),
        "protocol": {"development_years": dev, "holdout_years": holdout, "interval_level": level,
                     "bootstrap": f"cluster bootstrap theo trường, {reps} lần", "seed": seed},
        "feature_selection": selection, "tuning": tuning, "features": features, "params": params,
        "distribution": {"chosen": chosen, "space": space, "sigma_method": sigma_method,
                         "development": candidates},
        "development": {**evaluate(dev_point), "interval": interval_metrics(dev_dist),
                        "interval_by_year": {int(y): interval_metrics(p) for y, p in dev_dist.groupby("score_year")}},
        "holdout": holdout_report,
        "quality_gate": {"checks": checks, "passed": passed, "baseline_coverage": base_cov,
                         "predictor": predictor, **gate_cfg},
    }
    report["seconds"] = round(time.perf_counter() - started, 1)
    _write_json(config.path("reports") / "evaluation.json", report)
    keep = ["school_id", "score_code", "score_year", TARGET, "prog_prior", "is_new_program", "mu"]
    export = point_oof[keep].merge(
        dist_oof[["school_id", "score_code", "score_year", "space", "mu_space", "y_space", "q10", "q50", "q90",
                  "quantiles_crossed", "conformal_q", "lo", "hi", "sigma_interval", "sigma_residual"]],
        on=["school_id", "score_code", "score_year"], validate="one_to_one")
    export.to_parquet(config.path("reports") / "out_of_time_predictions.parquet", index=False)
    if predictor is None:
        return report

    # 4. Bản phát hành: mô hình điểm (thang cutoff_rank) + mô hình phân phối (không gian đã chọn), học trên mọi năm có nhãn.
    last = int(data.score_year.max())
    forecast = gold.loc[gold.score_year == config.scope["forecast_year"]].copy()
    if predictor == "lightgbm":
        point_model = fit_model(data, features, params)
        forecast["mu"] = np.clip(point_model.predict(forecast[features]), 0, 1)
        dist, models, q_hat = _fit_distribution(data, forecast, features, params, space, sigma_method,
                                                dist_oof.loc[dist_oof.score_year == last], level)
        models["point"] = point_model
        forecast = forecast.join(dist)
        backtest = export.loc[export.score_year.isin(holdout)].assign(
            dist_mu=lambda f: f.mu_space, dist_sigma=lambda f: f[f"sigma_{sigma_method}"])
        distribution = {"space": space, "sigma_method": sigma_method}
    else:
        last_base = base.loc[base.score_year == last]
        q_hat = conformal_quantile(np.abs(last_base[TARGET] - last_base.prog_prior).to_numpy(), level)
        models = {}
        forecast["mu"] = forecast["dist_mu"] = forecast.prog_prior
        forecast["q10"] = forecast["q50"] = forecast["q90"] = forecast.prog_prior
        forecast["lo"] = np.clip(forecast.prog_prior - q_hat, 0, 1)
        forecast["hi"] = np.clip(forecast.prog_prior + q_hat, 0, 1)
        forecast["dist_sigma"] = sigma_from_interval(forecast.lo, forecast.hi)
        backtest = hold_base.assign(mu=hold_base.prog_prior, dist_mu=hold_base.prog_prior,
                                    dist_sigma=hold_base.sigma_interval)
        distribution = {"space": "raw", "sigma_method": "interval"}
    report["release"] = publish_release(config, report, predictor, features, models, forecast, backtest,
                                        q_hat, distribution)
    _write_json(config.path("reports") / "evaluation.json", report)
    return report


