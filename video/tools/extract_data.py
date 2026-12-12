"""Trích số liệu thật từ reports/*.json của đồ án sang data/video-data.json.

python tools/extract_data.py "<đường dẫn tới IS405.R11-Big-Data/reports>"
Mọi con số trên màn hình đọc từ tệp này; không gõ tay.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REP = Path(sys.argv[1])


def load(name):
    return json.loads((REP / f"{name}.json").read_text(encoding="utf-8"))


ca, ma, fa, mt, ev, sv = (load(n) for n in ["clean_audit", "modeler_audit", "feature_analysis", "model_training", "evaluation", "spec_verification"])

out = {
    "exam_rounds": ca["exam_scores"]["rows_by_exam_round"],
    "exam_rows_read": ca["exam_scores"]["rows_read"],
    "exam_no_subject": ca["exam_scores"]["candidates_without_any_subject"],
    "a00_ge24": {y: sv["mục 4.1 (Điểm thi)"][f"A00_{y}_share_total_ge_24_pct"] for y in ["2018", "2019", "2020"]},
    "a00_candidates": {y: sv["mục 4.1 (Điểm thi)"][f"A00_{y}_candidates_with_block"] for y in ["2018", "2019", "2020"]},
    "clean_issue": ca["cutoff_scores"]["clean_issue"] if "cutoff_scores" in ca else None,
    "scope_reason": ma["scope_reason"],
    "labelled_program_years": ma["labelled_program_years"],
    "model_scope_by_year": ma["model_scope_by_year"],
    "gold_rows": fa["gold_rows"],
    "top8_marks": sv["mục 4.2 (Điểm chuẩn)"]["in_scope_top8_score_mark"],
    "population_2025_over_2024": fa["population_2025_over_2024"],
    "trends": fa["trends_batches"],
    "seasonality": sv["mục 3, 4.4 (Trends)"]["seasonality_profile_2004_2025"],
    "pacf": fa["pacf"],
    "rmse_dev": fa["rmse_dev"],
    "seed_check": fa["seed_check"],
    "features": [
        {
            "name": f["feature"],
            "group": f["nguồn"],
            "verdict": f["kết luận"],
            "sp_label": f["Spearman với nhãn"],
            "sp_resid": f["Spearman với phần dư"],
            "add": [f["add_gain"], f["add_ci_low"], f["add_ci_high"]],
            "drop": [f["drop_gain"], f["drop_ci_low"], f["drop_ci_high"]],
        }
        for f in fa["features"]
    ],
    "selection_steps": mt["selection_steps"],
    "tuning_trials": ev["tuning"]["trials"],
    "distribution_dev": mt["distribution"]["development"],
    "coverage": mt["coverage"],
    "holdout_by": mt["holdout"]["by"],
    "holdout_gain": mt["holdout"]["rmse_gain_bootstrap"],
    "holdout_prob": ev["holdout"]["probability"]["lightgbm"],
    "baseline_prob": {k: v for k, v in ev["holdout"]["probability"]["baseline"].items() if k != "reliability"},
    "development": {"model": ev["development"]["model"], "baseline": ev["development"]["baseline"]},
    "forecast_2026": mt["forecast_year_check"],
}
for k in ("reliability",):
    out["holdout_prob"] = {kk: vv for kk, vv in out["holdout_prob"].items()}

(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "data" / "video-data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

# Tự kiểm: các số được đọc lên trong lời dẫn phải khớp số trong reports
assert out["exam_rounds"]["20-2"] == 10857
assert round(out["a00_ge24"]["2020"], 1) == 23.7 and round(out["a00_ge24"]["2018"], 1) == 0.8
assert out["scope_reason"]["in_scope"] == 42852 and out["labelled_program_years"] == 38819
assert round(out["pacf"][0]["PACF"], 3) == 0.878 or round(out["pacf"][0]["PACF"], 4) == 0.8775
assert round(out["holdout_gain"]["gain"], 4) == 0.0082
assert sum(1 for f in out["features"] if f["verdict"] == "gây hại") == 24
print("ok", len(out["features"]), "đặc trưng")
