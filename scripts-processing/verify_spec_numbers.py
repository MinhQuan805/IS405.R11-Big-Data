"""Tính lại các số liệu của docs/draft/problem-specification.md từ dữ liệu thật.

Chạy từ thư mục gốc dự án:
    .venv\\Scripts\\python.exe scripts-processing\\verify_spec_numbers.py

Kết quả ghi vào reports/spec_verification.json. Mỗi khóa trong JSON tương ứng một nhóm số trong đặc tả
(ghi chú `mục` ở đầu từng khóa). Các số kết quả mô hình (mục 6.x) được đọc từ reports/evaluation.json (pipeline)
và models/releases/*/metadata.json. Với --with-model, script tính thêm bằng hàm của admission_core: khoảng tin cậy
toàn bể và mã hóa school_major_city (mục 5.5), K-fold ngẫu nhiên (mục 6.1), đối chiếu năm dự báo (mục 6.6) và vòng 1
của bản 5.4 với bootstrap chỉ theo trường (số lịch sử). Số lịch sử của các bản phát hành cũ (5.2–5.4) được tính lại từ
models/releases/<bản>/backtest.parquet và forecast.parquet.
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
    # Số dòng điểm chuẩn của mỗi chương trình-năm có nhãn (2016–2025), đặc tả mục 8.1 và #9.
    rows = pd.read_parquet(GOLD / "programs", columns=["cutoff_rows"]).cutoff_rows
    multi = rows[rows >= 2]
    out["programs_single_cutoff_row"] = int((rows == 1).sum())
    out["programs_multi_cutoff_rows"] = int(len(multi))
    out["programs_multi_cutoff_rows_max"] = int(multi.max())
    # Phương thức xét tuyển khác nhau giữa các trường (đặc tả mục 1; báo cáo Introduction): dòng hợp lệ của Silver.
    valid = pd.read_parquet(SILVER / "cutoff_scores", columns=["school_id", "score_admission_name", "clean_issue"])
    valid = valid[valid.clean_issue.isna()]
    per_school = valid.groupby("school_id").score_admission_name.nunique()
    out["valid_admission_methods"] = int(valid.score_admission_name.nunique())
    out["valid_share_national_exam_pct"] = r((valid.score_admission_name == "Điểm thi THPT").mean() * 100, 1)
    out["schools_with_valid_rows"] = int(len(per_school))
    out["schools_more_than_one_method_pct"] = r((per_school > 1).mean() * 100, 1)
    out["methods_per_school_median"] = r(per_school.median(), 1)
    out["methods_per_school_max"] = int(per_school.max())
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


def _model_data():
    """Cấu hình, Gold (đọc bằng hàm của pipeline) và các dòng có nhãn đến năm phát triển cuối."""
    sys.path.insert(0, str(ROOT / "src"))
    from admission_core.config import load_config  # noqa: WPS433 (script-local import)
    from admission_core.modeler.run import load_gold  # noqa: WPS433
    from admission_core.modeler.training import labelled  # noqa: WPS433

    config = load_config(ROOT / "config" / "pipeline.yaml")
    ev = config["evaluation"]
    dev = list(ev["development_years"])
    params = {**dict(config["model"]["params"]), "seeds": list(config["model"]["seeds"])}
    gold = load_gold(config)
    data = labelled(gold)
    data = data[data.score_year <= max(dev)].reset_index(drop=True)
    return config, gold, data, dev, params, int(ev["bootstrap_reps"]), int(ev["seed"])


def _gain_vs_lag1(pred, reps, seed) -> dict:
    """RMSE(lag-1) − RMSE(mô hình) trên các dòng của `pred` (kết quả expanding_predictions), bootstrap hai chiều."""
    from admission_core.modeler.training import cluster_bootstrap  # noqa: WPS433

    return cluster_bootstrap(pred.school_id, pred.score_year, (pred.cutoff_rank - pred.prog_prior) ** 2,
                             (pred.cutoff_rank - pred.mu) ** 2, reps, seed, root=True)


def weighted_and_full_pool_gain() -> dict:
    """Khoảng tin cậy của RMSE(lag-1) − RMSE(toàn bể 38 đặc trưng) trên năm phát triển (hàm của pipeline)."""
    from admission_core.modeler.features import CANDIDATE_FEATURES  # noqa: WPS433
    from admission_core.modeler.training import expanding_predictions  # noqa: WPS433

    _, _, data, dev, params, reps, seed = _model_data()
    pred = expanding_predictions(data, CANDIDATE_FEATURES, params, dev, quantiles=False)
    g = _gain_vs_lag1(pred, reps, seed)
    return {"lag1_minus_full_pool_gain": r(g["gain"], 5), "ci_low": r(g["ci_low"], 5),
            "ci_high": r(g["ci_high"], 5), "n": int(len(pred))}


def city_encoding_checks() -> dict:
    """#17: mã hóa school_major_city (0 tỉnh khác, 1 Hà Nội, 2 TP HCM) so với hai cờ nhị phân (phương án A), mỗi cách là một
    ứng viên vòng 1 của bước 1 (so với lag-1, bootstrap hai chiều, D21, D23)."""
    from admission_core.modeler.training import expanding_predictions  # noqa: WPS433

    _, _, data, dev, params, reps, seed = _model_data()
    data = data.assign(school_in_hanoi=(data.school_major_city == 1).astype(float),
                       school_in_hcmc=(data.school_major_city == 2).astype(float))
    out = {}
    for name, feats in (("ordinal_0_1_2", ["school_major_city"]), ("two_flags", ["school_in_hanoi", "school_in_hcmc"])):
        g = _gain_vs_lag1(expanding_predictions(data, feats, params, dev, quantiles=False), reps, seed)
        out[name] = {k: r(v, 5) for k, v in g.items()}
    return out


def school_only_round1() -> dict:
    """Số lịch sử bản 5.4 (mục 5.5, D21): vòng 1 của bước 1 với bootstrap **chỉ theo trường** (mọi dòng chung một năm khi
    lấy mẫu lại). Gold và mô hình vòng 1 không đổi từ bản 5.4; chỉ cách lấy mẫu khác, nên dựng lại được bằng hàm hiện tại."""
    from admission_core.modeler.features import CANDIDATE_FEATURES  # noqa: WPS433
    from admission_core.modeler.training import (cluster_bootstrap, correlated_groups,  # noqa: WPS433
                                                 expanding_predictions)

    config, _, data, dev, params, reps, seed = _model_data()
    candidates = {name: [name] for name in CANDIDATE_FEATURES}
    for members in correlated_groups(data, CANDIDATE_FEATURES, config["model"]["group_threshold"]):
        candidates["group:" + "+".join(members)] = members
    out = {}
    for feature, members in candidates.items():
        pred = expanding_predictions(data, members, params, dev, quantiles=False)
        g = cluster_bootstrap(pred.school_id, np.zeros(len(pred)), (pred.cutoff_rank - pred.prog_prior) ** 2,
                              (pred.cutoff_rank - pred.mu) ** 2, reps, seed, root=True)
        out[feature] = {k: r(g[k], 5) for k in ("gain", "ci_low", "ci_high")}
    return {"candidates": len(out), "better_ci_above_0": sum(v["ci_low"] > 0 for v in out.values()),
            "worse_ci_below_0": sum(v["ci_high"] < 0 for v in out.values()), "features": out}


def school_only_step2() -> dict:
    """Số lịch sử bản 5.4 (mục 6.3): bước 2 với tập {block_population_ratio}, cấu hình tốt nhất 7 / 20 / 200 so với
    `model.params` của bản phát hành 5.4 (đọc từ metadata.json), bootstrap chỉ theo trường như bản 5.4."""
    from admission_core.modeler.training import cluster_bootstrap, expanding_predictions  # noqa: WPS433

    _, _, data, dev, _, reps, seed = _model_data()
    meta = json.loads((ROOT / "models" / "releases" / HISTORICAL_RELEASES["5.4"] / "metadata.json").read_text("utf-8"))
    base, features = meta["params"], meta["features"]
    best = {**base, "num_leaves": 7, "min_child_samples": 20, "n_estimators": 200}
    a = expanding_predictions(data, features, base, dev, quantiles=False)
    b = expanding_predictions(data, features, best, dev, quantiles=False)
    assert (a.index == b.index).all()
    g = cluster_bootstrap(a.school_id, np.zeros(len(a)), (a.cutoff_rank - a.mu) ** 2, (b.cutoff_rank - b.mu) ** 2,
                          reps, seed, root=True)
    return {"features": features, "base": {k: base[k] for k in ("num_leaves", "min_child_samples", "n_estimators")},
            **{k: r(g[k], 5) for k in ("gain", "ci_low", "ci_high")}}


def _baseline_frame_53(frame: pd.DataFrame, level: float) -> pd.DataFrame:
    """Mốc lag-1 của bản 5.3–5.4 (`_baseline_frame`, bỏ ở bản 5.5, commit `aa5c022`): prog_prior ± q_hat, q_hat là lượng
    tử conformal của |sai số| năm trước, kẹp về [0, 1]."""
    from admission_core.modeler.training import conformal_quantile  # noqa: WPS433

    rows = []
    for year in sorted(frame.score_year.unique()):
        previous = frame.loc[frame.score_year == year - 1]
        if previous.empty:
            continue
        q_hat = conformal_quantile(np.abs(previous.cutoff_rank - previous.prog_prior).to_numpy(), level)
        current = frame.loc[frame.score_year == year].copy()
        current["lo"], current["hi"] = np.clip(current.prog_prior - q_hat, 0, 1), np.clip(current.prog_prior + q_hat, 0, 1)
        rows.append(current)
    return pd.concat(rows, ignore_index=True)


def d22_and_step3_54() -> dict:
    """Số lịch sử bản 5.4 (D21 bước 3, D22, #25): dựng lại dự báo ngoài mẫu của bản 5.4 bằng mã hiện tại với đặc trưng và
    `model.params` đọc từ metadata.json của bản phát hành. Khoảng dựng lại phải trùng `backtest.parquet` của bản 5.4 (CQR
    chuẩn hóa) và của bản 5.4 trước D22 (CQR cộng thêm, khoảng lật gộp về điểm giữa); có trùng thì các số trung gian là số
    của bản đó."""
    from admission_core.modeler.run import _probability_scores  # noqa: WPS433
    from admission_core.modeler.training import (calibrate, cluster_bootstrap, conformal_quantile,  # noqa: WPS433
                                                 expanding_predictions, from_space, labelled)
    from admission_core.probability import row_log_loss, sigma_from_interval  # noqa: WPS433

    config, gold, data, dev, _, reps, seed = _model_data()
    level = float(config["evaluation"]["interval_level"])
    releases = ROOT / "models" / "releases"
    meta = json.loads((releases / HISTORICAL_RELEASES["5.4"] / "metadata.json").read_text("utf-8"))
    features, params = meta["features"], meta["params"]
    years = list(range(int(data.score_year.min()) + 1, int(data.score_year.max()) + 1))
    keys = ["school_id", "score_code", "score_year"]
    out, oofs = {}, {}
    for space in ("raw", "logit"):
        # Như run._distribution_oof, giữ thêm dự báo năm đầu (2019) để học Q cộng thêm cho năm 2020.
        pred = expanding_predictions(data, features, params, years, space=space)
        oof = oofs[space] = calibrate(pred, level)
        oof["sigma_interval"] = sigma_from_interval(oof.lo_space, oof.hi_space)
        oof["sigma_residual"] = np.maximum(oof.residual_sd_prev, 1e-4)
        # CQR cộng thêm trước D22: Q học từ năm trước trên max(q10 - y, y - q90), khoảng lật gộp về điểm giữa.
        add_q = {int(y): conformal_quantile(np.maximum(g.q10 - g.y_space, g.y_space - g.q90).to_numpy(), level)
                 for y, g in pred.groupby("score_year")}
        qa = oof.score_year.map(lambda y: add_q.get(int(y) - 1, np.nan)).to_numpy()
        lo, hi = oof.q10.to_numpy() - qa, oof.q90.to_numpy() + qa
        mid = (lo + hi) / 2
        lo, hi = np.where(lo > hi, mid, lo), np.where(lo > hi, mid, hi)
        if space == "raw":
            lo, hi = np.clip(lo, 0, 1), np.clip(hi, 0, 1)
        oof["pre_lo"], oof["pre_hi"] = from_space(lo, space), from_space(hi, space)
        part = oof.loc[oof.score_year.isin(dev)]
        pre_sigma = sigma_from_interval(lo, hi)[oof.score_year.isin(dev).to_numpy()]
        out[space] = {
            "median_raw_width": {int(y): r(g.median(), 3) for y, g in (oof.q90 - oof.q10).groupby(oof.score_year)},
            "raw_coverage": {int(y): r(((g.y_space >= g.q10) & (g.y_space <= g.q90)).mean(), 3)
                             for y, g in oof.groupby("score_year")},
            "q_normalized": {int(y): r(g.conformal_q.iloc[0], 3) for y, g in oof.groupby("score_year")},
            "q_additive_learned_on": {int(y): r(q, 3) for y, q in add_q.items()},
            "log_loss_interval_before_d22": r(_probability_scores(part, "mu_space", pre_sigma, space)["log_loss"], 4),
            "log_loss_interval": r(_probability_scores(part, "mu_space", part.sigma_interval.to_numpy(), space)["log_loss"], 4),
            "log_loss_residual": r(_probability_scores(part, "mu_space", part.sigma_residual.to_numpy(), space)["log_loss"], 4)}
    logit = oofs["logit"]
    match = {}
    for name, cols in ((HISTORICAL_RELEASES["5.4"], ("lo", "hi")), (HISTORICAL_RELEASES["5.4 trước D22"], ("pre_lo", "pre_hi"))):
        m = pd.read_parquet(releases / name / "backtest.parquet").merge(logit, on=keys, suffixes=("_b", ""))
        match[name] = {"rows": len(m), "max_abs_diff": float(max((m.lo_b - m[cols[0]]).abs().max(),
                                                                  (m.hi_b - m[cols[1]]).abs().max()))}
    out["backtest_match"] = match
    # Bước 3 bản 5.4: logit/residual so với mốc _baseline_frame (sigma từ khoảng), log loss từng dòng, bootstrap theo trường.
    full = labelled(gold)
    base = _baseline_frame_53(full.loc[full.score_year >= years[0] - 1], level)
    base["sigma_interval"] = sigma_from_interval(base.lo, base.hi)
    chosen = logit.loc[logit.score_year.isin(dev)]
    dev_base = base[keys + ["prog_prior", "sigma_interval", "cutoff_rank"]].merge(chosen[keys + ["mu_space", "sigma_residual"]],
                                                                                 on=keys, validate="one_to_one")
    g = cluster_bootstrap(dev_base.school_id, np.zeros(len(dev_base)),
                          row_log_loss(dev_base.prog_prior, dev_base.sigma_interval, dev_base.cutoff_rank),
                          row_log_loss(dev_base.mu_space, dev_base.sigma_residual, dev_base.cutoff_rank, space="logit"),
                          reps, seed)
    out["step3_logit_residual_vs_baseline"] = {k: r(g[k], 4) for k in ("gain", "ci_low", "ci_high")}
    hold = base.loc[base.score_year.isin(config["evaluation"]["holdout_years"])]
    out["baseline_holdout_log_loss"] = r(_probability_scores(hold, "prog_prior", hold.sigma_interval.to_numpy())["log_loss"], 4)
    return out


def historical_51() -> dict:
    """Số lịch sử bản 5.1 (D10, #21; side-problem-plan mục 2, 6) và phép thử phụ (b) của bản 5.2 (side-problem-plan mục 6).

    Bản 5.1 học thẳng mức `cutoff_rank` (trước D19) trên các dòng có prog_prior: mô hình điểm trong không gian raw, mô hình
    trung vị (phân vị 0,5) trong không gian logit. Phép thử (b) của bản 5.2 học phần thay đổi so với lag-1 trừ đi mức thay
    đổi trung bình của từng năm huấn luyện. Dựng lại bằng SeedEnsemble và `model.params` hiện tại; tham số đã tinh chỉnh
    của bản 5.1 là cấu hình tốt nhất của lưới 27 cấu hình cho {prog_prior}. CI: bootstrap chỉ theo trường như bản 5.1.
    """
    from admission_core.modeler.features import CANDIDATE_FEATURES  # noqa: WPS433
    from admission_core.modeler.training import (BASE_PARAMS, TARGET, SeedEnsemble, cluster_bootstrap,  # noqa: WPS433
                                                 from_space, labelled, rmse, to_space)

    config, gold, _, dev, params, reps, seed = _model_data()
    data = labelled(gold)
    data = data[data.prog_prior.notna()].reset_index(drop=True)

    def fit(train, features, target, prm, objective="regression", alpha=None):
        settings = {**BASE_PARAMS, **{k: v for k, v in prm.items() if k != "seeds"}, "objective": objective}
        if alpha is not None:
            settings["alpha"] = alpha
        return SeedEnsemble(prm["seeds"], **settings).fit(train[features], target)

    def oof(features, years, prm, space="raw", median=False, demean=False):
        rows = []
        for year in years:
            train, test = data[data.score_year < year], data[data.score_year == year].copy()
            if demean:
                change = train[TARGET] - train.prog_prior
                target = change - change.groupby(train.score_year).transform("mean")
                test["mu"] = np.clip(test.prog_prior + fit(train, features, target, prm).predict(test[features]), 0, 1)
            else:
                test["mu"] = from_space(fit(train, features, to_space(train[TARGET], space), prm)
                                        .predict(test[features]), space)
            if median:
                test["med"] = from_space(fit(train, features, to_space(train[TARGET], "logit"), prm, "quantile", 0.5)
                                         .predict(test[features]), "logit")
            rows.append(test)
        return pd.concat(rows, ignore_index=True)

    def score(frame):
        return r(rmse(frame[TARGET], frame.mu), 4)

    out = {"section6_by_year": {}}
    for extra in ([], ["score_prior"], ["score_prior_delta"], ["block_population_ratio"]):
        pred = oof(["prog_prior"] + extra, dev, params)
        out["section6_by_year"]["+".join(["prog_prior"] + extra)] = {
            **{int(y): score(g) for y, g in pred.groupby("score_year")}, "pooled": score(pred)}
    grid = {}
    for leaves in (7, 15, 31):
        for child in (20, 40, 80):
            for trees in (200, 400, 800):
                prm = {**params, "num_leaves": leaves, "min_child_samples": child, "n_estimators": trees}
                grid[(leaves, child, trees)] = score(oof(["prog_prior"], dev, prm))
    best = min(grid, key=grid.get)
    tuned = {**params, "num_leaves": best[0], "min_child_samples": best[1], "n_estimators": best[2]}
    out["d10"] = {"tuned_params": list(best), "prog_prior_tuned": grid[best],
                  "prog_prior+score_prior+school_min_lag1_tuned":
                      score(oof(["prog_prior", "score_prior", "school_min_lag1"], dev, tuned))}
    out["full_pool_direct"] = score(oof(list(CANDIDATE_FEATURES), dev, params))
    out["v52_side_b_demeaned"] = {"base": score(oof(["prog_prior"], dev, params, demean=True)),
                                  "full_pool": score(oof(list(CANDIDATE_FEATURES), dev, params, demean=True))}
    years = list(range(min(dev) + 1, int(data.score_year.max()) + 1))
    pred = oof(["prog_prior"], years, tuned, median=True)
    holdout = list(config["evaluation"]["holdout_years"])
    sets = {"dev": pred.score_year.isin(dev), **{str(y): pred.score_year == y for y in holdout},
            "holdout": pred.score_year.isin(holdout)}
    table = {}
    for name, mask in sets.items():
        g = pred[mask]
        err = {k: (g[TARGET] - g[c]).abs() for k, c in (("lag1", "prog_prior"), ("mu", "mu"), ("median", "med"))}
        row = {"n": int(len(g)), "rmse_lag1": r(rmse(g[TARGET], g.prog_prior), 4), "rmse_mu": score(g),
               **{f"mae_{k}": r(v.mean(), 4) for k, v in err.items()}}
        for k in ("mu", "median"):
            b = cluster_bootstrap(g.school_id, np.zeros(len(g)), err["lag1"], err[k], reps, seed)
            row[f"mae_gain_{k}"] = [r(b[x], 4) for x in ("gain", "ci_low", "ci_high")]
        for k in ("lag1", "mu"):
            row[f"abs_err_{k}"] = {"median": r(err[k].median(), 3), "p90": r(err[k].quantile(0.9), 3),
                                   "share_above_0.3": r((err[k] > 0.3).mean(), 3)}
        table[name] = row
    out["section2_table"] = table
    return out


def kfold_check() -> dict:
    """Mục 6.1: K-fold ngẫu nhiên (5 phần) so với cửa sổ mở rộng theo năm, cùng 38 đặc trưng và siêu tham số, RMSE trên các
    năm phát triển. K-fold cho mô hình học từ chính chương trình đó ở năm sau, nên sai số bị đánh giá thấp."""
    from sklearn.model_selection import KFold  # noqa: WPS433
    from admission_core.modeler.features import CANDIDATE_FEATURES  # noqa: WPS433
    from admission_core.modeler.training import expanding_predictions, fit_model, predict_model, rmse  # noqa: WPS433

    _, _, data, dev, params, _, seed = _model_data()
    in_dev = data.score_year.isin(dev).to_numpy()
    kfold = np.zeros(len(data))
    for train, test in KFold(5, shuffle=True, random_state=seed).split(data):
        model = fit_model(data.iloc[train], CANDIDATE_FEATURES, params)
        kfold[test] = np.clip(predict_model(model, data.iloc[test], CANDIDATE_FEATURES), 0, 1)
    expanding = expanding_predictions(data, CANDIDATE_FEATURES, params, dev, quantiles=False)
    return {"kfold_random_rmse": r(rmse(data.cutoff_rank[in_dev], kfold[in_dev]), 5),
            "expanding_window_rmse": r(rmse(expanding.cutoff_rank, expanding.mu), 5), "n": int(in_dev.sum())}


def _compare_with_actual(future: pd.DataFrame) -> dict:
    """So dự báo cutoff_rank (`mu`) của năm dự báo với điểm chuẩn thật trên thang điểm thô.

    `mu` được đổi sang điểm bằng phổ điểm gần nhất: mức điểm thấp nhất có rank_ge <= dự báo, trung bình theo tổ hợp. Mốc: giữ
    nguyên điểm chuẩn thô năm trước (cutoff_lag1).
    """
    from admission_core.contracts import PROGRAM_KEYS  # noqa: WPS433

    rows = pd.read_parquet(GOLD / "cutoff_scope", columns=[*PROGRAM_KEYS, "score_mark", "blocks", "scope_reason"])
    rows = rows[(rows.scope_reason == "forecast_year") & rows.score_mark.between(0, 30) & (rows.blocks.map(len) > 0)]
    actual = rows.groupby(PROGRAM_KEYS).score_mark.mean().rename("actual_cutoff").reset_index()
    cdf = pd.read_parquet(GOLD / "score_distribution")
    last = int(cdf.score_year.max())
    tables = {b: (g.score_value.to_numpy(), 1 - g.candidates_below.to_numpy() / g.total_candidates.to_numpy())
              for b, g in cdf[cdf.score_year == last].sort_values("score_value").groupby("block")}

    def to_score(rank, blocks):
        values = []
        for block in blocks:
            if block in tables:
                knots, rank_ge = tables[block]
                index = np.nonzero(rank_ge <= rank)[0]
                values.append(knots[index[0]] if len(index) else knots[-1])
        return float(np.mean(values)) if values else np.nan

    future = future.assign(pred_cutoff=[to_score(m, list(b)) for m, b in zip(future.mu, future.blocks)])
    check = future.merge(actual, on=PROGRAM_KEYS)
    check = check[check.cutoff_lag1.notna() & check.pred_cutoff.notna()]
    err_model, err_lag = check.pred_cutoff - check.actual_cutoff, check.cutoff_lag1 - check.actual_cutoff
    return {"distribution_year": last, "actual_programs": int(len(actual)), "forecast_rows": int(len(future)),
            "programs": int(len(check)),
            "mae_model": r(err_model.abs().mean()), "mae_lag1_raw": r(err_lag.abs().mean()),
            "within_1_model": r((err_model.abs() <= 1).mean()), "within_1_lag1_raw": r((err_lag.abs() <= 1).mean()),
            "bias_model": r(err_model.mean()), "bias_lag1_raw": r(err_lag.mean())}


def forecast_year_check() -> dict:
    """Mục 6.6: đối chiếu dự báo của bản phát hành cho năm dự báo với điểm chuẩn thật đã công bố, trên thang điểm thô.

    Dự báo cutoff_rank (đặc trưng, siêu tham số theo reports/evaluation.json, học trên mọi năm có nhãn) được đổi sang điểm thô
    bằng `_compare_with_actual`.
    """
    from admission_core.modeler.training import fit_model, labelled, predict_model  # noqa: WPS433

    config, gold, _, _, _, _, _ = _model_data()
    ev = json.loads((ROOT / "reports" / "evaluation.json").read_text(encoding="utf-8"))
    features, params = list(ev["features"]), dict(ev["params"])
    fy = int(config.scope["forecast_year"])
    future = gold[gold.score_year == fy].copy()
    model = fit_model(labelled(gold), features, params)
    future["mu"] = np.clip(predict_model(model, future, features), 0, 1)
    return {"year": fy, "predictor": ev["predictor"], **_compare_with_actual(future)}


HISTORICAL_RELEASES = {"5.2": "20261211-122640-21a7e2", "5.3": "20261215-002537-d2148d",
                       "5.4 trước D22": "20261215-015130-16cf23", "5.4": "20261215-022843-057080"}


def historical_release_checks() -> dict:
    """Số lịch sử (mục 6.2, 6.5, 6.6, 9.1, 9.2, 10) tính lại từ các bản phát hành cũ còn trong models/releases/: dự báo năm
    dự báo so với điểm chuẩn thật (forecast.parquet), và theo từng năm của lịch sử dự báo (backtest.parquet): mức lợi RMSE so với
    lag-1, RMSE, MAE, độ bao phủ khoảng 80%, tỷ lệ khoảng độ rộng 0."""
    out = {}
    for version, release in HISTORICAL_RELEASES.items():
        folder = ROOT / "models" / "releases" / release
        by_year = {}
        for year, g in pd.read_parquet(folder / "backtest.parquet").groupby("score_year"):
            rmse_model = float(np.sqrt(((g.cutoff_rank - g.mu) ** 2).mean()))
            rmse_lag1 = float(np.sqrt(((g.cutoff_rank - g.prog_prior) ** 2).mean()))
            by_year[str(year)] = {"n": int(len(g)), "rmse": r(rmse_model), "mae": r((g.cutoff_rank - g.mu).abs().mean()),
                                  "rmse_gain_vs_lag1": r(rmse_lag1 - rmse_model),
                                  "coverage": r(((g.cutoff_rank >= g.lo) & (g.cutoff_rank <= g.hi)).mean()),
                                  "zero_width": r((g.lo == g.hi).mean())}
        out[version] = {"release": release, "by_year": by_year,
                        "forecast_year_check": _compare_with_actual(pd.read_parquet(folder / "forecast.parquet"))}
    return out


def cqr_checks() -> dict:
    """Khoảng CQR chuẩn hóa theo năm (mục 6.5, #25, D22): Q, độ rộng thô trung vị, tỷ lệ khoảng lật, độ rộng 0."""
    oof = pd.read_parquet(ROOT / "reports" / "out_of_time_predictions.parquet")
    out = {}
    for year, g in oof.groupby("score_year"):
        out[str(int(year))] = {"conformal_q": r(g.conformal_q.iloc[0]), "raw_width_median": r((g.q90 - g.q10).median()),
                               "inverted": r((g.lo > g.hi).mean()), "zero_width": r(((g.hi - g.lo) <= 0).mean()),
                               "n": int(len(g))}
    return out


def sigma_interval_checks() -> dict:
    """#27: số giá trị khác nhau của sigma_interval và sigma_residual trong từng năm (dự báo ngoài mẫu đã phát hành).

    Mô hình phân vị không đặc trưng (NoChange) trả một phân vị chung, nên khoảng có cùng độ rộng trên thang g và
    sigma_interval chung cho mọi chương trình trong năm.
    """
    oof = pd.read_parquet(ROOT / "reports" / "out_of_time_predictions.parquet")
    out = {}
    for (space, year), g in oof.groupby(["space", "score_year"]):
        out[f"{space} {int(year)}"] = {"n": int(len(g)), "sigma_interval_distinct": int(g.sigma_interval.round(6).nunique()),
                                       "sigma_interval": r(g.sigma_interval.median()),
                                       "sigma_residual_distinct": int(g.sigma_residual.round(6).nunique()),
                                       "sigma_residual": r(g.sigma_residual.median())}
    return out


# ---------------------------------------------------------------- mục 6.7: phân tích bổ sung (#4, #12, #13, #14, #16)
TIER_TARGETS = {"safe_min_admit": 0.90, "risky_max_admit": 0.50}  # quyết định sản phẩm, chốt trước khi xem số (D24)
SHOCK_YEARS = (2020, 2025)  # 2020: đề dễ; 2025: điểm gãy CT2018 (#4, #13)


def _released_oof():
    """Dự báo ngoài mẫu của bộ dự báo đã phát hành, kèm sigma theo phương án được chọn."""
    ev = json.loads((ROOT / "reports" / "evaluation.json").read_text(encoding="utf-8"))
    oof = pd.read_parquet(ROOT / "reports" / "out_of_time_predictions.parquet")
    space, method = ev["distribution"]["space"], ev["distribution"]["sigma_method"]
    oof = oof[oof.space == space].assign(sigma=lambda f: f[f"sigma_{method}"])
    return ev, oof, space, set(ev["protocol"]["development_years"]), set(ev["protocol"]["holdout_years"])


def _two_way_weights(cells: pd.MultiIndex, reps: int, seed: int):
    """Trọng số bootstrap hai chiều (trường, năm) cho từng ô: mảng (reps, số ô), cùng cách với cluster_bootstrap (D23)."""
    schools, s_idx = np.unique(cells.get_level_values(0), return_inverse=True)
    years, y_idx = np.unique(cells.get_level_values(1), return_inverse=True)
    rng = np.random.default_rng(seed)
    ws = np.stack([np.bincount(row, minlength=len(schools)) for row in rng.integers(0, len(schools), (reps, len(schools)))])
    wy = np.stack([np.bincount(row, minlength=len(years)) for row in rng.integers(0, len(years), (reps, len(years)))])
    return ws[:, s_idx] * wy[:, y_idx]


def _proxy_pairs(frame, space):
    """Xác suất và nhãn thay thế trên RANK_GRID cho từng chương trình (mỗi dòng một chương trình)."""
    from admission_core.probability import RANK_GRID, _grid_probabilities
    return _grid_probabilities(frame.mu_space, frame.sigma, frame.cutoff_rank, RANK_GRID, space)


def tier_thresholds(reps: int = 500, seed: int = 20261215) -> dict:
    """#16: ngưỡng phân tầng theo mức rủi ro mục tiêu của từng thí sinh, trên năm phát triển; holdout chỉ kiểm chứng.

    Nhãn tầng là lời hứa với từng thí sinh, nên tiêu chí đặt trên tỷ lệ đỗ (nhãn thay thế) trong từng dãy xác suất hẹp
    [t, t + BAND), không trên trung bình cả tầng (trung bình cả tầng cho ngưỡng thấp vì được các cặp xác suất gần 1 kéo lên).
    safe: t nhỏ nhất (bước 0,01) mà mọi dãy từ t trở lên có cận dưới CI 95% (bootstrap hai chiều) của tỷ lệ đỗ >= 0,90.
    risky: t lớn nhất (<= 0,5) mà mọi dãy dưới t có cận trên CI 95% của tỷ lệ đỗ <= 0,50.
    """
    band = 0.05
    ev, oof, space, dev, hold = _released_oof()
    starts = np.round(np.arange(0.0, 1.0, 0.01), 2)

    frame = oof[oof.score_year.isin(dev)]
    p, y = _proxy_pairs(frame, space)
    cell = pd.MultiIndex.from_arrays([frame.school_id.to_numpy(), frame.score_year.to_numpy()])
    codes, cells = pd.factorize(cell)
    band_n = np.zeros((len(cells), len(starts)))
    band_k = np.zeros_like(band_n)
    for j, t in enumerate(starts):
        inside = (p >= t) & (p < t + band) if t + band < 1 else p >= t
        band_n[:, j] = np.bincount(codes, inside.sum(1), len(cells))
        band_k[:, j] = np.bincount(codes, (inside * y).sum(1), len(cells))
    w = _two_way_weights(pd.MultiIndex.from_tuples(cells), reps, seed)
    with np.errstate(invalid="ignore", divide="ignore"):
        rates = (w @ band_k) / (w @ band_n)
    low, high = np.nanquantile(rates, 0.025, axis=0), np.nanquantile(rates, 0.975, axis=0)
    safe_band = low >= TIER_TARGETS["safe_min_admit"]
    # mọi dãy từ t trở lên đạt: tích lũy từ phải sang trái
    safe_all = np.flip(np.logical_and.accumulate(np.flip(safe_band)))
    t_safe = float(starts[safe_all].min()) if safe_all.any() else None
    risky_band = high <= TIER_TARGETS["risky_max_admit"]
    ends = np.round(starts + band, 2)
    risky_all = np.logical_and.accumulate(risky_band) & (ends <= 0.5 + 1e-9)
    t_risky = float(ends[risky_all].max()) if risky_all.any() else None
    bands = {f"{t:.2f}": {"pairs": int(band_n[:, j].sum()), "admit_rate": r(band_k[:, j].sum() / band_n[:, j].sum()),
                          "ci_low": r(low[j]), "ci_high": r(high[j])}
             for j, t in enumerate(starts) if j % 5 == 0}

    def tier_report(frame, t_hi, t_lo):
        p, y = _proxy_pairs(frame, space)
        out = {}
        for name, mask in (("safe", p >= t_hi), ("competitive", (p >= t_lo) & (p < t_hi)), ("risky", p < t_lo)):
            out[name] = {"pairs": int(mask.sum()), "admit_rate": r(y[mask].mean() if mask.any() else np.nan),
                         "mean_probability": r(p[mask].mean() if mask.any() else np.nan)}
        return out

    result = {"targets": TIER_TARGETS, "band": band, "space": space, "t_safe": t_safe, "t_risky": t_risky,
              "development_bands": bands,
              "development_at_old_thresholds_0.8_0.5": tier_report(oof[oof.score_year.isin(dev)], 0.8, 0.5)}
    if t_safe is not None and t_risky is not None:
        result["development"] = tier_report(oof[oof.score_year.isin(dev)], t_safe, t_risky)
        result["holdout_by_year"] = {str(int(yr)): tier_report(g, t_safe, t_risky)
                                     for yr, g in oof[oof.score_year.isin(hold)].groupby("score_year")}
    return result


def brier_decomposition(p, y, bins=10) -> dict:
    """Phân rã Murphy: brier = reliability - resolution + uncertainty (theo bin xác suất; sai lệch do gộp bin nhỏ)."""
    p, y = np.ravel(p), np.ravel(y)
    index = np.clip(np.digitize(p, np.linspace(0, 1, bins + 1)) - 1, 0, bins - 1)
    base = y.mean()
    rel = res = 0.0
    for b in range(bins):
        m = index == b
        if m.any():
            rel += m.sum() * (p[m].mean() - y[m].mean()) ** 2
            res += m.sum() * (y[m].mean() - base) ** 2
    return {"brier": r(np.mean((p - y) ** 2)), "reliability": r(rel / len(p)), "resolution": r(res / len(p)),
            "uncertainty": r(base * (1 - base))}


def probability_grid_checks() -> dict:
    """#14: phân rã Brier trên hai lưới và chỉ số vùng quyết định (thí sinh tại g^-1(mu + k sigma), k = -2..2 bước 0,5),
    cho bộ dự báo đã phát hành, trên năm phát triển và holdout."""
    from scipy.stats import norm
    from admission_core.probability import LOG_RANK_GRID, RANK_GRID, _grid_probabilities
    ev, oof, space, dev, hold = _released_oof()
    ks = np.arange(-2, 2.01, 0.5)

    def zone(frame, sp):
        g_inv = (lambda v: np.clip(v, 0, 1)) if sp == "raw" else (lambda v: 1 / (1 + np.exp(-v)))
        rank = g_inv(frame.mu_space.to_numpy()[:, None] + ks[None, :] * frame.sigma.to_numpy()[:, None])
        # P(cutoff_rank >= g^-1(mu + k sigma)) = Phi(-k), như nhau ở mọi chương trình.
        p = np.clip(np.broadcast_to(norm.cdf(-ks), rank.shape), 1e-6, 1 - 1e-6)
        y = (rank <= frame.cutoff_rank.to_numpy()[:, None]).astype(float)
        return {"brier": r(np.mean((p - y) ** 2)), "log_loss": r(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                "pairs": int(p.size)}

    out = {"predictor": ev["predictor"], "space": space}
    for name, years in (("development", dev), ("holdout", hold)):
        part = oof[oof.score_year.isin(years)]
        res = {}
        for grid_name, grid in (("rank_grid", RANK_GRID), ("log_rank_grid", LOG_RANK_GRID)):
            p, y = _grid_probabilities(part.mu_space, part.sigma, part.cutoff_rank, grid, space)
            res[grid_name] = brier_decomposition(p, y)
        res["decision_zone"] = zone(part, space)
        out[name] = res
    return out


def mae_checks(reps: int = 500, seed: int = 20261215) -> dict:
    """#12: MAE của mu và của trung vị so với lag-1, CI 95% bootstrap hai chiều; tách theo nhóm ổn định (prog_std_lag13)."""
    ev, oof, space, dev, hold = _released_oof()
    from_space = (lambda v: np.clip(v, 0, 1)) if space == "raw" else (lambda v: 1 / (1 + np.exp(-v)))
    gold = pd.read_parquet(GOLD / "program_features", columns=["school_id", "score_code", "score_year", "prog_std_lag13"])
    frame = oof.merge(gold, on=["school_id", "score_code", "score_year"], how="left").assign(median=lambda f: from_space(f.q50))

    def gain(part, col):
        errors = pd.DataFrame({"a": np.abs(part.cutoff_rank - part.prog_prior), "b": np.abs(part.cutoff_rank - part[col]),
                               "n": 1.0, "school_id": part.school_id, "score_year": part.score_year})
        cells = errors.groupby(["school_id", "score_year"])[["a", "b", "n"]].sum()
        a, b, n = cells.a, cells.b, cells.n
        w = _two_way_weights(n.index, reps, seed)
        gains = (w @ a.to_numpy()) / (w @ n.to_numpy()) - (w @ b.to_numpy()) / (w @ n.to_numpy())
        return {"mae_lag1": r(a.sum() / n.sum()), f"mae_{col}": r(b.sum() / n.sum()),
                "gain": r(a.sum() / n.sum() - b.sum() / n.sum()), "ci_low": r(np.quantile(gains, 0.025)),
                "ci_high": r(np.quantile(gains, 0.975)), "n": int(n.sum())}

    out = {}
    for name, years in (("development", dev), ("holdout", hold)):
        part = frame[frame.score_year.isin(years)]
        out[name] = {"mu": gain(part, "mu"), "median": gain(part, "median")}
    stable = frame[frame.score_year.isin(dev) & frame.prog_std_lag13.notna()]
    edges = stable.prog_std_lag13.quantile([1 / 3, 2 / 3]).to_numpy()
    for label, mask in (("stable", stable.prog_std_lag13 <= edges[0]),
                        ("volatile", stable.prog_std_lag13 > edges[1])):
        out[f"development_{label}"] = gain(stable[mask], "mu")
    out["stability_tertile_edges"] = [r(e) for e in edges]
    return out


def shock_year_checks() -> dict:
    """#4, #13: RMSE, mức lợi so với lag-1 và độ bao phủ, tách năm sốc (2020, 2025) khỏi năm thường."""
    ev, oof, space, dev, hold = _released_oof()
    out = {}
    for name, mask in (("shock", oof.score_year.isin(SHOCK_YEARS)), ("normal", ~oof.score_year.isin(SHOCK_YEARS))):
        part = oof[mask & oof.score_year.isin(dev | hold)]
        rm = np.sqrt(np.mean((part.cutoff_rank - part.mu) ** 2))
        rl = np.sqrt(np.mean((part.cutoff_rank - part.prog_prior) ** 2))
        out[name] = {"years": sorted(int(y) for y in part.score_year.unique()), "n": int(len(part)), "rmse_model": r(rm),
                     "rmse_lag1": r(rl), "gain": r(rl - rm),
                     "coverage": r(((part.cutoff_rank >= part.lo) & (part.cutoff_rank <= part.hi)).mean())}
    return out


def error_by_rank_region() -> dict:
    """Mục 6.5: sai số tuyệt đối của lag-1 theo vùng phân vị (căn cứ chọn không gian logit), dự báo ngoài mẫu năm phát triển."""
    ev, oof, space, dev, hold = _released_oof()
    part = oof[oof.score_year.isin(dev)]
    regions = pd.cut(part.prog_prior, [0, 0.1, 0.3, 0.7, 1.0001], include_lowest=True,
                     labels=["<=0.1", "0.1-0.3", "0.3-0.7", ">0.7"])
    err = (part.cutoff_rank - part.prog_prior).abs()
    return {str(k): {"n": int(len(g)), "abs_err_median": r(g.median(), 3), "abs_err_mean": r(g.mean(), 3)}
            for k, g in err.groupby(regions, observed=True)}


def holdout_probability_by_year() -> dict:
    """Brier, log loss, ECE (RANK_GRID) và độ bao phủ 80% của bộ dự báo đã phát hành, tổng holdout và từng năm holdout.

    Cùng hàm calibration_table của pipeline, nên dòng "tổng" phải trùng holdout.probability của evaluation.json."""
    from admission_core.probability import calibration_table
    ev, oof, space, dev, hold = _released_oof()
    part = oof[oof.score_year.isin(hold)]
    out = {}
    for name, g in [("total", part)] + [(str(int(yr)), f) for yr, f in part.groupby("score_year")]:
        t = calibration_table(g.mu_space, g.sigma, g.cutoff_rank, space=space)
        out[name] = {"n": int(len(g)), "brier": r(t["brier"]), "log_loss": r(t["log_loss"]), "ece": r(t["ece"]),
                     "coverage": r(((g.cutoff_rank >= g.lo) & (g.cutoff_rank <= g.hi)).mean())}
    return out


def main() -> None:
    result = {
        "mục 3, 4.4 (Trends)": trend_checks(),
        "mục 4.1 (Điểm thi)": exam_checks(),
        "mục 4.2 (Điểm chuẩn)": cutoff_checks(),
        "mục 4.3 (Danh mục)": {**majors_checks(), **score_block_checks()},
        "mục 5.0 (Phạm vi)": scope_checks(),
        "mục 5.5 (cặp đặc trưng có |Spearman| > 0,9)": pair_checks(),
        "mục 6.5 (khoảng CQR theo năm)": cqr_checks(),
        "mục 5.6 (sigma interval theo năm, #27)": sigma_interval_checks(),
        "mục 6.7 (ngưỡng phân tầng, #16)": tier_thresholds(),
        "mục 6.7 (lưới hậu kiểm xác suất, #14)": probability_grid_checks(),
        "mục 6.7 (MAE so với lag-1, #12)": mae_checks(),
        "mục 6.7 (năm sốc, #4, #13)": shock_year_checks(),
        "mục 6.5 (sai số lag-1 theo vùng phân vị)": error_by_rank_region(),
        "mục 6.5 (xác suất holdout theo năm)": holdout_probability_by_year(),
        "lịch sử (bản phát hành cũ)": historical_release_checks(),
    }
    if "--with-model" in sys.argv:
        result["mục 5.5 (toàn bể so với lag-1, bootstrap)"] = weighted_and_full_pool_gain()
        result["mục 5.5 (mã hóa school_major_city, #17)"] = city_encoding_checks()
        result["mục 6.1 (K-fold ngẫu nhiên so với cửa sổ theo năm)"] = kfold_check()
        result["mục 6.6 (đối chiếu năm dự báo với điểm chuẩn thật)"] = forecast_year_check()
        result["lịch sử 5.4 (vòng 1, bootstrap chỉ theo trường)"] = school_only_round1()
        result["lịch sử 5.4 (bước 2, bootstrap chỉ theo trường)"] = school_only_step2()
        result["lịch sử 5.4 (D22 và bước 3, dựng lại)"] = d22_and_step3_54()
        result["lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)"] = historical_51()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Wrote", OUT)  # ASCII: console Windows cp1252 không in được tiếng Việt


if __name__ == "__main__":
    main()
