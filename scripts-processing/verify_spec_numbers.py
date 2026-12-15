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
    # Số dòng điểm chuẩn của mỗi chương trình-năm có nhãn (2016–2025), đặc tả mục 8.1 và #9.
    rows = pd.read_parquet(GOLD / "programs", columns=["cutoff_rows"]).cutoff_rows
    multi = rows[rows >= 2]
    out["programs_single_cutoff_row"] = int((rows == 1).sum())
    out["programs_multi_cutoff_rows"] = int(len(multi))
    out["programs_multi_cutoff_rows_max"] = int(multi.max())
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
    g = P.cluster_bootstrap_gain(y, lag1, full, clusters, data.loc[in_dev, "score_year"], reps, seed)
    return {"lag1_minus_full_pool_gain": r(g["gain"], 5), "ci_low": r(g["ci_low"], 5),
            "ci_high": r(g["ci_high"], 5), "n": int(in_dev.sum())}


def city_encoding_checks() -> dict:
    """#17: mã hóa school_major_city (0 tỉnh khác, 1 Hà Nội, 2 TP HCM) so với hai cờ nhị phân (phương án A), mỗi cách là một
    ứng viên vòng 1 của bước 1 (so với lag-1, bootstrap hai chiều, D21, D23)."""
    sys.path.insert(0, str(ROOT / "scripts-processing" / "notebooks"))
    import prototype as P  # noqa: WPS433 (script-local import)

    ref = P.load_reference()
    config = ref["config"]
    dev = list(config["evaluation"]["development_years"])
    params = dict(config["model"]["params"])
    reps, seed = int(config["evaluation"]["bootstrap_reps"]), int(config["evaluation"]["seed"])
    gold = ref["gold"]
    data = gold[gold.cutoff_rank.notna() & (gold.score_year <= max(dev))].reset_index(drop=True)
    data = data.assign(school_in_hanoi=(data.school_major_city == 1).astype(float),
                       school_in_hcmc=(data.school_major_city == 2).astype(float))
    in_dev = data.score_year.isin(dev)
    d = data.loc[in_dev]
    out = {}
    for name, feats in (("ordinal_0_1_2", ["school_major_city"]), ("two_flags", ["school_in_hanoi", "school_in_hcmc"])):
        pred = P.expanding_oof(data, feats, params, dev).loc[in_dev]
        g = P.cluster_bootstrap_gain(d.cutoff_rank, d.prog_prior, pred, d.school_id, d.score_year, reps, seed)
        out[name] = {k: r(v, 5) for k, v in g.items()}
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

    Nhãn tầng là lời hứa với từng thí sinh, nên tiêu chí đặt trên tỷ lệ đỗ (nhãn thay thế) trong từng dải xác suất hẹp
    [t, t + BAND), không trên trung bình cả tầng (trung bình cả tầng cho ngưỡng thấp vì được các cặp xác suất gần 1 kéo lên).
    safe: t nhỏ nhất (bước 0,01) mà mọi dải từ t trở lên có cận dưới CI 95% (bootstrap hai chiều) của tỷ lệ đỗ >= 0,90.
    risky: t lớn nhất (<= 0,5) mà mọi dải dưới t có cận trên CI 95% của tỷ lệ đỗ <= 0,50.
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
    # mọi dải từ t trở lên đạt: tích lũy từ phải sang trái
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


def main() -> None:
    result = {
        "mục 3, 4.4 (Trends)": trend_checks(),
        "mục 4.1 (Điểm thi)": exam_checks(),
        "mục 4.2 (Điểm chuẩn)": cutoff_checks(),
        "mục 4.3 (Danh mục)": {**majors_checks(), **score_block_checks()},
        "mục 5.0 (Phạm vi)": scope_checks(),
        "mục 5.5 (cặp đặc trưng có |Spearman| > 0,9)": pair_checks(),
        "mục 6.5 (khoảng CQR theo năm)": cqr_checks(),
        "mục 6.7 (ngưỡng phân tầng, #16)": tier_thresholds(),
        "mục 6.7 (lưới hậu kiểm xác suất, #14)": probability_grid_checks(),
        "mục 6.7 (MAE so với lag-1, #12)": mae_checks(),
        "mục 6.7 (năm sốc, #4, #13)": shock_year_checks(),
    }
    if "--with-model" in sys.argv:
        result["mục 5.5 (toàn bể so với lag-1, bootstrap)"] = weighted_and_full_pool_gain()
        result["mục 5.5 (mã hóa school_major_city, #17)"] = city_encoding_checks()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Wrote", OUT)  # ASCII: console Windows cp1252 không in được tiếng Việt


if __name__ == "__main__":
    main()
