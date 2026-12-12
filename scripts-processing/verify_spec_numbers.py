"""Tính lại các số liệu của docs/draft/problem-specification.md từ dữ liệu thật.

Chạy từ thư mục gốc dự án:
    .venv\\Scripts\\python.exe scripts-processing\\verify_spec_numbers.py

Kết quả ghi vào reports/spec_verification.json. Mỗi khóa trong JSON tương ứng một nhóm số trong đặc tả
(ghi chú `mục` ở đầu từng khóa). Các số kết quả mô hình (mục 5.5, 6.x) được đọc từ reports/*.json
và models/releases/*/metadata.json, không tính lại ở đây, trừ khoảng tin cậy toàn bể (mục 5.5) được
tính lại bằng cùng hàm của notebook.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SILVER = ROOT / "lakehouse" / "silver"
GOLD = ROOT / "lakehouse" / "gold"
RAW = ROOT / "data-raw"
OUT = ROOT / "reports" / "spec_verification.json"

SUBJECT_COLUMNS = ["Toan", "NguVan", "NgoaiNgu", "VatLy", "HoaHoc", "SinhHoc", "LichSu", "DiaLy", "GDCD",
                   "KinhTePhapLuat", "TinHoc", "CongNgheCongNghiep", "CongNgheNongNghiep"]
TREND_STUDY_YEARS = (2016, 2025)


def r(x, nd=4):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), nd)


def exam_checks() -> dict:
    ex = pd.read_parquet(SILVER / "exam_scores", columns=["score_year", *SUBJECT_COLUMNS])
    out = {"subject_columns": len(SUBJECT_COLUMNS)}
    blocks = {"A00": (["Toan", "VatLy", "HoaHoc"], [2018, 2019, 2020]),
              "D01": (["Toan", "NguVan", "NgoaiNgu"], [2018, 2021, 2025])}
    for name, (cols, years) in blocks.items():
        for y in years:
            g = ex[ex.score_year == y]
            g = g[g[cols].notna().all(axis=1)]
            total = g[cols].sum(axis=1)
            out[f"{name}_{y}_candidates_with_block"] = int(len(g))
            out[f"{name}_{y}_share_total_ge_24_pct"] = r((total >= 24).mean() * 100, 3)
    return out


def cutoff_checks() -> dict:
    sc = pd.read_parquet(GOLD / "cutoff_scope", columns=["score_year", "score_mark", "scope_reason",
                                                          "major_mapping_method"])
    ins = sc[sc.scope_reason.isna()]
    top = ins.score_mark.value_counts().head(8)
    out = {"in_scope_rows": int(len(ins)),
           "in_scope_top8_score_mark": {str(k): int(v) for k, v in top.items()},
           "in_scope_mapping": {k: int(v) for k, v in ins.major_mapping_method.value_counts().items()}}
    for y in TREND_STUDY_YEARS:
        g = ins[ins.score_year == y]
        out[f"in_scope_share_le_16_{y}_pct"] = r((g.score_mark <= 16).mean() * 100, 2)
        out[f"in_scope_rows_{y}"] = int(len(g))
    pf = pd.read_parquet(GOLD / "program_features", columns=["school_id", "score_year", "cutoff_rank",
                                                              "cutoff_mean", "cutoff_rows_lag1"])
    lab = pf[pf.cutoff_rank.notna()]
    per = lab.groupby(["school_id", "score_year"]).size()
    out["labelled_school_year_groups"] = int(len(per))
    out["labelled_programs_per_school_year_median"] = r(per.median(), 1)
    out["labelled_programs_per_school_year_max"] = int(per.max())
    # 2025 is the last labelled year; persistence/PACF are in feature_analysis.json
    out["labelled_program_years"] = int(len(lab))
    out["labelled_program_years_score_year_le_2023"] = int((lab.score_year <= 2023).sum())
    return out


def scope_checks() -> dict:
    import pyarrow.parquet as pq
    pf = pd.read_parquet(GOLD / "program_features", columns=["score_year", "cutoff_rank"])
    return {"gold_rows": int(len(pf)), "gold_labelled_rows": int(pf.cutoff_rank.notna().sum()),
            "gold_columns": int(pq.read_schema(next((GOLD / "program_features").glob("*.parquet"))).__len__())}


def majors_checks() -> dict:
    mj = pd.read_parquet(SILVER / "majors")
    code2 = {}
    for _, row in mj.iterrows():
        for c in (row.score_codes if row.score_codes is not None else []):
            code2.setdefault(c, []).append(row.major_name)
    sc = pd.read_parquet(GOLD / "cutoff_scope", columns=["score_code", "scope_reason", "major_mapping_method"])
    amb = sc[sc.scope_reason.isna() & (sc.major_mapping_method == "ambiguous")]
    codes = amb.score_code.unique()
    same = sum(1 for c in codes if code2.get(c) and len(set(code2[c])) == 1)
    return {"majors_rows": int(len(mj)), "distinct_major_names": int(mj.major_name.nunique()),
            "names_in_more_than_one_group": int((mj.groupby("major_name").major_group_name.nunique() > 1).sum()),
            "in_scope_ambiguous_rows": int(len(amb)), "in_scope_ambiguous_codes": int(len(codes)),
            "ambiguous_codes_all_candidates_same_name": int(same)}


def score_block_checks() -> dict:
    raw = pd.read_parquet(RAW / "admission-cutoff-score" / "score-blocks.parquet")
    sil = pd.read_parquet(SILVER / "score_blocks")
    return {"raw_rows": int(len(raw)), "raw_code_V10_rows": int((raw.code == "V10").sum()),
            "raw_duplicate_rows": int(raw.duplicated().sum()),
            "silver_rows": int(len(sil)), "silver_distinct_codes": int(sil.code.nunique())}


def trend_checks() -> dict:
    tl = pd.read_parquet(SILVER / "trend_timeline")
    tq = pd.read_parquet(SILVER / "trend_queries")
    kw = pd.read_parquet(SILVER / "trend_keywords", columns=["query_id", "keyword_type", "topic_is_school"])
    out = {"timeline_rows": int(len(tl)), "timeline_first": str(tl.date.min())[:10],
           "timeline_last": str(tl.date.max())[:10], "months_per_series": int(tl.groupby("query_id").size().max()),
           "queries": int(len(tq)), "queries_geo": tq.geo.unique().tolist(),
           "queries_date_range": tq.date_range.unique().tolist(),
           "regions_queries": int(pd.read_parquet(SILVER / "trend_regions").query_id.nunique()),
           "related_queries": int(pd.read_parquet(SILVER / "trend_related_queries").query_id.nunique()),
           "keyword_type_counts": {k: int(v) for k, v in kw.keyword_type.value_counts().items()},
           "topic_is_school_by_type": {k: int(v) for k, v in
                                       kw[kw.topic_is_school].keyword_type.value_counts().items()}}
    # request groups: queries sent together in one request (request_terms is identical within a request)
    groups = tq.request_terms.apply(lambda a: tuple(sorted(a)) if a is not None else ())
    sizes = groups.value_counts()
    out["request_groups"] = int(len(sizes))
    out["request_group_size_counts"] = {str(k): int(v) for k, v in pd.Series([len(k) for k in sizes.index]).value_counts().items()}
    # collection dates from the cache (interest stage)
    import sqlite3
    con = sqlite3.connect(RAW / "google-trends" / "trends-cache.sqlite3")
    ts = pd.read_sql_query("select updated_at from trend_cache where stage = 'interest'", con)
    con.close()
    d = pd.to_datetime(ts.updated_at, utc=True).dt.tz_convert("Asia/Ho_Chi_Minh").dt.date
    out["interest_collection_dates_vn"] = sorted({str(x) for x in d})
    # seasonality: each series divided by its own mean over 2004-2025 (non-zero series), averaged per month
    tl2 = tl[tl.year <= 2025].copy()
    tl2["series_mean"] = tl2.groupby("query_id").interest.transform("mean")
    tl2 = tl2[tl2.series_mean > 0]
    tl2["ratio"] = tl2.interest / tl2.series_mean
    prof = tl2.groupby("month").ratio.mean()
    out["seasonality_series_used"] = int(tl2.query_id.nunique())
    out["seasonality_profile_2004_2025"] = {int(m): r(v, 2) for m, v in prof.items()}
    out["seasonality_peak_month"] = int(prof.idxmax())
    # sparsity from gold trends_yoy (entity-year rows)
    ty = pd.read_parquet(GOLD / "trends_yoy")
    y0, y1 = TREND_STUDY_YEARS
    ty = ty[ty.year.between(y0, y1)]
    out["trends_yoy_rows_2016_2025"] = {k: int(v) for k, v in ty.keyword_type.value_counts().items()}
    out["zero_window_share_pct"] = {k: r(v, 1) for k, v in
                                    ty.assign(z=ty.window_sum.eq(0)).groupby("keyword_type").z.mean().mul(100).items()}
    out["yoy_missing_share_pct"] = {k: r(v, 1) for k, v in
                                    ty.groupby("keyword_type").yoy.apply(lambda s: s.isna().mean() * 100).items()}
    return out


def pair_checks() -> dict:
    pf = pd.read_parquet(GOLD / "program_features")
    train = pf[pf.cutoff_rank.notna() & (pf.score_year <= 2023)]
    pairs = [("trend_major_yoy", "trend_major_yoy_clean"), ("school_mean_lag1", "school_median_lag1"),
             ("prog_lag2", "prog_mean_lag13"), ("prog_prior", "inter_prior_school"),
             ("major_mean_lag1", "major_median_lag1"), ("prog_prior", "prog_mean_lag13"),
             ("prog_prior", "score_prior")]
    out = {}
    for a, b in pairs:
        s = train[[a, b]].dropna()
        out[f"{a}|{b}"] = r(s[a].rank().corr(s[b].rank()), 3)
    out["prog_prior_mean_lag13_spearman_n"] = int(len(train))
    return out


def weighted_and_full_pool_gain() -> dict:
    """Khoảng tin cậy của RMSE(lag-1) − RMSE(toàn bể) trên năm phát triển, cùng cách làm của notebook."""
    sys.path.insert(0, str(ROOT / "scripts-processing" / "notebooks"))
    import prototype as P  # noqa: WPS433 (script-local import)

    ref = P.load_reference()
    config = ref["config"]
    dev = list(config["evaluation"]["development_years"])
    params = dict(config["model"]["params"])
    reps, seed = int(config["evaluation"]["bootstrap_reps"]), int(config["evaluation"]["seed"])
    gold = ref["gold"]
    data = gold[gold.cutoff_rank.notna() & (gold.score_year <= max(dev))].reset_index(drop=True)
    in_dev = data.score_year.isin(dev)
    y = data.loc[in_dev, "cutoff_rank"]
    clusters = data.loc[in_dev, "school_id"]
    lag1 = data.loc[in_dev, "prog_prior"]
    full = P.expanding_oof(data, P.ALL_FEATURES, params, dev).loc[in_dev]
    g = P.cluster_bootstrap_gain(y, lag1, full, clusters, reps, seed)
    return {"lag1_minus_full_pool_gain": r(g["gain"], 5), "ci_low": r(g["ci_low"], 5),
            "ci_high": r(g["ci_high"], 5), "n": int(in_dev.sum())}


def main() -> None:
    result = {
        "mục 3, 4.4 (Trends)": trend_checks(),
        "mục 4.1 (Điểm thi)": exam_checks(),
        "mục 4.2 (Điểm chuẩn)": cutoff_checks(),
        "mục 4.3 (Danh mục)": {**majors_checks(), **score_block_checks()},
        "mục 5.0 (Phạm vi)": scope_checks(),
        "mục 5.5 (cặp đặc trưng có |Spearman| > 0,9)": pair_checks(),
    }
    if "--with-model" in sys.argv:
        result["mục 5.5 (toàn bể so với lag-1, bootstrap)"] = weighted_and_full_pool_gain()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Đã ghi", OUT)


if __name__ == "__main__":
    main()
