"""Phát hành bản mô hình bất biến: thư mục phiên bản + manifest checksum + con trỏ current.json nguyên tử."""
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import pandas as pd

from admission_core.contracts import PROGRAM_KEYS, SCHEMA_VERSION

IDENTITY = ["school_id", "school_name", "score_code", "program_name", "score_year", "major_name",
            "major_group_name", "blocks", "offering_carried_forward"]
# mu: dự báo điểm trên thang cutoff_rank. dist_mu, dist_sigma: tham số phân phối chuẩn trong không gian metadata.distribution.space.
# q10..q90, lo, hi: trên thang cutoff_rank.
PREDICTION = ["mu", "dist_mu", "dist_sigma", "q10", "q50", "q90", "lo", "hi", "prog_prior", "prog_lag1",
              "cutoff_lag1", "prog_history_years", "score_prior_proxy_cdf"]
# Lịch sử điểm chuẩn của mọi chương trình-năm có nhãn, hiển thị kèm mọi dự báo.
HISTORY = ["school_id", "score_code", "score_year", "cutoff_mean", "cutoff_rank", "cutoff_rows", "blocks"]


def checksum(path: Path) -> str:
    """SHA-256 của một tệp, đọc theo khối 1 MiB.

    Args:
        path: đường dẫn tệp.

    Returns:
        
        Chuỗi hex của SHA-256.
    """
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def publish_release(config, report, features, models, forecast, backtest, q_hat, distribution) -> dict:
    """Phát hành một bản mô hình bất biến vào models/releases/<phiên bản>/ và trỏ models/current.json tới nó.

    Ghi mô hình LightGBM dạng văn bản, forecast.parquet, backtest.parquet (lịch sử dự báo ngoài mẫu mọi năm),
    cutoff_history.parquet (lịch sử điểm chuẩn),
    bản sao score_distribution và trends_yoy, metadata.json, manifest.json (SHA-256 mọi tệp). Con trỏ current.json được thay thế nguyên tử bằng os.replace.

    Args:
        config: Config.
        report: báo cáo đánh giá từ run_training.
        features: đặc trưng đã chọn.
        models: dict tên -> SeedEnsemble. Mỗi mô hình dự báo phần thay đổi so với lag-1 trong không gian của nó
            (metadata.target); dự báo = g^-1(g(prog_prior) + đầu ra mô hình).
        forecast: dự báo năm dự báo (cột IDENTITY + PREDICTION).
        backtest: dự báo ngoài mẫu của mọi năm (mỗi năm chỉ học từ các năm trước), cột holdout đánh dấu năm holdout.
        q_hat: giá trị hiệu chỉnh conformal.
        distribution: dict space, sigma_method.

    Returns:
        
        dict {"version", "path"}: nội dung con trỏ current.json.
    """
    root = config.path("models")
    stamp = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%d-%H%M%S")
    version = f"{stamp}-{uuid4().hex[:6]}"
    target = root / "releases" / version
    target.mkdir(parents=True, exist_ok=False)

    model_files = {}
    for name, ensemble in models.items():
        # Mỗi mô hình là một SeedEnsemble: lưu từng thành viên; dự báo = trung bình các thành viên. Mô hình không đặc
        # trưng (NoChange, mốc lag-1) chỉ là một hằng số, ghi thẳng vào metadata.
        model_files[name] = {"constant": ensemble.value} if hasattr(ensemble, "value") else []
        for seed, member in zip(ensemble.seeds, ensemble.models):
            filename = f"lightgbm_{name}_seed{seed}.txt"
            member.booster_.save_model(str(target / filename))
            model_files[name].append(filename)

    forecast[IDENTITY + PREDICTION].to_parquet(target / "forecast.parquet", index=False)
    gold = pd.read_parquet(config.lake("gold", "program_features"),
                           columns=IDENTITY + ["cutoff_mean"])
    gold["blocks"] = gold["blocks"].map(list)
    columns = PROGRAM_KEYS + ["cutoff_rank", "mu", "dist_mu", "dist_sigma", "lo", "hi", "prog_prior", "holdout"]
    backtest[columns].merge(gold, on=PROGRAM_KEYS, how="left", validate="one_to_one").to_parquet(
        target / "backtest.parquet", index=False)
    history = pd.read_parquet(config.lake("gold", "programs"), columns=HISTORY)
    history["blocks"] = history["blocks"].map(list)
    history.sort_values(PROGRAM_KEYS).to_parquet(target / "cutoff_history.parquet", index=False)
    cdf = pd.read_parquet(config.lake("gold", "score_distribution"))
    cdf.sort_values(["score_year", "block", "score_value"]).to_parquet(target / "score_distribution.parquet", index=False)
    pd.read_parquet(config.lake("gold", "trends_yoy")).to_parquet(target / "trends_yoy.parquet", index=False)

    holdout = report["holdout"]
    metadata = {
        "schema_version": SCHEMA_VERSION, "version": version, "predictor": report["predictor"],
        "target": "thay đổi so với lag-1: g(cutoff_rank) - g(prog_prior), g theo không gian của từng mô hình",
        "created_at": report["created_at"], "forecast_year": config.scope["forecast_year"],
        "training_years": [config.scope["first_training_year"], config.scope["last_year"]],
        "features": features, "params": report["params"],
        "model_files": model_files, "conformal_q": q_hat, "interval_level": report["protocol"]["interval_level"],
        "distribution": distribution,
        "holdout_summary": {
            "years": report["protocol"]["holdout_years"],
            "backtest_years": sorted(int(y) for y in backtest.score_year.unique()),
            "lightgbm": holdout["lightgbm"]["model"], "baseline": holdout["lightgbm"]["baseline"],
            "rmse_gain_bootstrap": holdout["rmse_gain_bootstrap"],
            "interval": holdout["lightgbm"].get("interval"),
            "baseline_interval": holdout["baseline_interval"],
            "probability": {k: {m: v[m] for m in ("brier", "log_loss", "ece", "log_grid")}
                            for k, v in holdout["probability"].items()},
        },
        "cdf_years": sorted(int(y) for y in cdf.score_year.unique()),
        "trends_window_months": [config["trends"]["window_start_month"], config["trends"]["window_end_month"]],
    }
    (target / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {path.name: checksum(path) for path in sorted(target.iterdir()) if path.is_file()}
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    pointer = {"version": version, "path": f"releases/{version}"}
    temporary = root / f".current-{uuid4().hex}.json"
    temporary.write_text(json.dumps(pointer), encoding="utf-8")
    os.replace(temporary, root / "current.json")
    return pointer


def resolve_release(root) -> Path:
    """Tìm bản phát hành hiện hành và kiểm tra toàn vẹn.

    Args:
        root: thư mục models.

    Returns:
        
        Path tuyệt đối của thư mục bản phát hành.

    Lỗi:
        FileNotFoundError nếu chưa có current.json; ValueError nếu con trỏ ra ngoài thư mục models
        hoặc có tệp sai checksum.
    """
    root = Path(root).resolve()
    pointer = root / "current.json"
    if not pointer.exists():
        raise FileNotFoundError("Chưa có bản phát hành: models/current.json không tồn tại")
    release = (root / json.loads(pointer.read_text(encoding="utf-8"))["path"]).resolve()
    if not release.is_relative_to(root):
        raise ValueError("Con trỏ phiên bản trỏ ra ngoài thư mục models")
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.items():
        if checksum(release / name) != expected:
            raise ValueError(f"Artifact không toàn vẹn: {name}")
    return release
