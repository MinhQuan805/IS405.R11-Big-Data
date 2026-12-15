"""Cài đặt tham chiếu (pandas + duckdb) của Modeler, dùng chung cho feature-analysis.ipynb và model-training.ipynb.

Mục đích: kiểm nghiệm định nghĩa phạm vi, nhãn và từng đặc trưng trước khi cài đặt Modeler bằng Spark.
Bản Spark phải cho kết quả trùng với bản tham chiếu này.

Đầu vào là các bảng Silver do Cleaner sinh ra (python -m admission_core clean).
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from admission_core.config import load_config  # noqa: E402
from admission_core.contracts import BLOCK_SUBJECTS  # noqa: E402

SUPPORTED_BLOCKS = tuple(sorted(BLOCK_SUBJECTS))
THPT = "Điểm thi THPT"
KEYS = ["school_id", "score_code", "score_year"]
GOLD_DECIMALS = 10  # số chữ số thập phân của mọi cột số thực trong Gold
SCOPE_ORDER = ["other_admission_method", "non_university", "outside_study_years", "cutoff_outside_0_30",
               "no_supported_block", "weighted_subject"]

# Bể đặc trưng ứng viên theo loại dữ liệu nguồn. Đặc trưng đánh dấu (mới) chưa có trong bản 4.0.
# Chỉ dùng thông tin có tại thời điểm dự báo: điểm chuẩn đến năm trước, phổ điểm, Google Trends (không có đề án năm nay).
FEATURE_SOURCES = {
    "program_history": ["prog_prior", "prog_lag2", "prog_lag3", "prog_mean_lag13", "prog_change_lag12",
                        "prog_std_lag13", "prog_history_years"],
    "cutoff_rows": ["cutoff_lag1", "cutoff_floor_lag1", "cutoff_rows_lag1"],
    "score_distribution": ["score_prior", "score_prior_delta", "score_density_at_prior", "block_population_ratio"],
    "school": ["school_mean_lag1", "school_median_lag1", "school_min_lag1", "school_max_lag1", "school_std_lag1",
               "school_n_lag1", "school_change_lag12", "school_major_city", "delta_prog_school",
               "inter_prior_school"],
    "major": ["major_mean_lag1", "major_median_lag1", "major_n_lag1", "major_std_lag1", "major_change_lag12",
              "group_mean_lag1", "group_n_lag1", "delta_prog_major", "delta_major_group", "inter_school_major"],
    "trends": ["trend_school_yoy", "trend_major_yoy", "trend_group_yoy", "trend_major_yoy_clean"],
}
NEW_FEATURES = {"prog_std_lag13", "prog_history_years", "cutoff_floor_lag1", "cutoff_rows_lag1",
                "score_prior_delta", "score_density_at_prior", "block_population_ratio", "school_change_lag12",
                "school_major_city", "major_std_lag1", "major_change_lag12", "group_n_lag1", "trend_major_yoy_clean"}
LATEST_ATTRIBUTES = ["school_name", "program_name", "province_name", "major_name", "major_group_name", "blocks"]
ALL_FEATURES = [f for names in FEATURE_SOURCES.values() for f in names]


def silver(config, name: str) -> str:
    """Đường dẫn glob các tệp Parquet của một bảng Silver, dùng cho duckdb."""
    return (config.lake("silver", name) / "*.parquet").as_posix()


def read_silver(config, name: str) -> pd.DataFrame:
    """Đọc một bảng Silver sang pandas."""
    return pd.read_parquet(config.lake("silver", name))


# ---------------------------------------------------------------- phổ điểm
def build_cdf(config) -> pd.DataFrame:
    """Phổ điểm theo (năm, tổ hợp, mức điểm) từ silver/exam_scores, cùng định nghĩa với Modeler.

    Returns:
        DataFrame score_year, block, score_value, candidate_count, candidates_below, total_candidates, cdf_le, rank_ge.
    """
    parts = [f"select score_year, '{b}' as block, round({x} + {y} + {z}, 2) as score_value from s "
             f"where {x} is not null and {y} is not null and {z} is not null"
             for b, (x, y, z) in BLOCK_SUBJECTS.items()]
    sql = f"""
        with s as (select * from read_parquet('{silver(config, "exam_scores")}')),
        pairs as ({" union all ".join(parts)}),
        counts as (select score_year, block, score_value, count(*) as candidate_count from pairs
                   where score_value between 0 and 30 group by all)
        select *, sum(candidate_count) over (partition by score_year, block) as total_candidates,
               sum(candidate_count) over (partition by score_year, block order by score_value
                                          rows between unbounded preceding and current row) - candidate_count
                   as candidates_below
        from counts"""
    cdf = duckdb.sql(sql).df()
    cdf["cdf_le"] = (cdf.candidates_below + cdf.candidate_count) / cdf.total_candidates
    cdf["rank_ge"] = 1 - cdf.candidates_below / cdf.total_candidates
    cols = ["score_year", "block", "score_value", "candidate_count", "candidates_below", "total_candidates",
            "cdf_le", "rank_ge"]
    return cdf[cols].sort_values(["score_year", "block", "score_value"]).reset_index(drop=True)


class RankLookup:
    """Tra rank_ge(x) = 1 - #{score < x} / N cho mức điểm bất kỳ (tìm kiếm nhị phân)."""

    def __init__(self, cdf: pd.DataFrame):
        self.tables = {(int(y), b): (g.score_value.to_numpy(), g.candidates_below.to_numpy(),
                                     int(g.total_candidates.iloc[0]))
                       for (y, b), g in cdf.groupby(["score_year", "block"])}
        self.years = sorted({y for y, _ in self.tables})

    def rank(self, year, block, score):
        """rank_ge của một hay nhiều mức điểm; NaN khi không có phổ điểm (năm, tổ hợp) hoặc điểm khuyết."""
        key = (int(year), block)
        # Làm tròn 9 chữ số như Modeler: trung bình 24.050000000000004 phải tra đúng mốc 24.05.
        score = np.round(np.asarray(score, dtype=float), 9)
        if key not in self.tables:
            return np.full(score.shape, np.nan)
        values, below, total = self.tables[key]
        index = np.searchsorted(values, np.nan_to_num(score, nan=0.0), side="left")
        count = np.where(index < len(values), below[np.minimum(index, len(values) - 1)], total)
        return np.where(np.isnan(score), np.nan, 1 - count / total)

    def total(self, year, block):
        key = (int(year), block)
        return self.tables[key][2] if key in self.tables else np.nan


# ---------------------------------------------------------------- phạm vi và nhãn
def scope_rows(config, include_weighted: bool = True) -> pd.DataFrame:
    """Các dòng điểm chuẩn hợp lệ (clean_issue null) kèm lý do ngoài phạm vi (scope_reason, null = trong phạm vi).

    Năm dự báo (scope.forecast_year) có lý do riêng "forecast_year": được giữ để đối chiếu, không dùng làm nhãn.
    """
    scope = config.scope
    rows = read_silver(config, "cutoff_scores")
    rows = rows[rows.clean_issue.isna()].copy()
    rows["blocks"] = rows.blocks_listed.map(lambda b: sorted(set(b) & set(SUPPORTED_BLOCKS)))
    reason = pd.Series(pd.NA, index=rows.index, dtype="object")

    def mark(mask, name):
        reason.loc[mask & reason.isna()] = name

    mark(rows.score_admission_name != THPT, "other_admission_method")
    mark(rows.school_type != "Đại học", "non_university")
    mark(rows.score_year == scope["forecast_year"], "forecast_year")
    mark(~rows.score_year.between(scope["first_year"], scope["last_year"]), "outside_study_years")
    mark(~rows.score_mark.between(0, 30), "cutoff_outside_0_30")
    mark(rows.blocks.map(len) == 0, "no_supported_block")
    if not include_weighted:
        mark(rows.weighted_subject.astype(bool), "weighted_subject")
    rows["scope_reason"] = reason
    return rows


def build_programs(rows: pd.DataFrame, lookup: RankLookup) -> pd.DataFrame:
    """Nhãn cutoff_rank cho mỗi chương trình-năm: trung bình rank_ge trên mọi cặp (dòng điểm chuẩn, tổ hợp).

    Args:
        rows: kết quả scope_rows, chỉ các dòng trong phạm vi (scope_reason null).
        lookup: RankLookup trên phổ điểm.
    """
    pairs = rows[["row_id", *KEYS, "score_mark", "blocks"]].explode("blocks").rename(columns={"blocks": "block"})
    ranks = np.empty(len(pairs))
    for (year, block), idx in pairs.groupby(["score_year", "block"]).indices.items():
        ranks[idx] = lookup.rank(year, block, pairs.score_mark.to_numpy()[idx])
    pairs["rank_ge"] = ranks
    if pairs.rank_ge.isna().any():
        raise ValueError("Thiếu phổ điểm cho một số (năm, tổ hợp) của điểm chuẩn")
    label = pairs.groupby(KEYS).rank_ge.mean().rename("cutoff_rank")
    # Tên trường, chương trình, tỉnh: giá trị của dòng có row_id nhỏ nhất, như Modeler (min_by).
    grouped = rows.sort_values("row_id").groupby(KEYS)
    out = pd.DataFrame({
        "cutoff_rank": label,
        "school_name": grouped.school_name.first(),
        "program_name": grouped.score_name.first(),
        "province_name": grouped.province_name.first(),
        "cutoff_mean": grouped.score_mark.mean(),
        "cutoff_rows": grouped.size(),
        "blocks": grouped.blocks.agg(lambda s: sorted(set().union(*s))),
        "weighted_subject": grouped.weighted_subject.any().astype(int),  # chỉ để kiểm toán, không là đặc trưng
    })
    majors = grouped.major_name.agg(lambda s: set(s.dropna()))
    groups = grouped.major_group_name.agg(lambda s: set(s.dropna()))
    out["major_name"] = majors.map(lambda s: next(iter(s)) if len(s) == 1 else None)
    out["major_group_name"] = [next(iter(g)) if len(m) == 1 and len(g) == 1 else None
                               for m, g in zip(majors, groups)]
    return out.reset_index()


def model_scope(config, programs: pd.DataFrame) -> pd.DataFrame:
    """Chương trình-năm cần dự báo kèm lý do ngoài phạm vi mô hình (history_scope, null = trong phạm vi).

    Gồm chương trình-năm có nhãn từ first_training_year và dòng năm dự báo (danh sách chương trình năm last_year).
    Ngoài phạm vi khi không có nhãn năm year-1 (no_latest_cutoff) hoặc có ít hơn min_history_years năm có nhãn trước
    year (short_history).
    """
    scope = config.scope
    labelled = programs.dropna(subset=["cutoff_rank"])
    targets = labelled.loc[labelled.score_year >= scope["first_training_year"], KEYS + ["cutoff_rank", "cutoff_mean"]]
    future = labelled.loc[labelled.score_year == scope["last_year"], ["school_id", "score_code"]].assign(
        score_year=scope["forecast_year"], cutoff_rank=np.nan, cutoff_mean=np.nan)
    rows = pd.concat([targets.assign(offering_carried_forward=0), future.assign(offering_carried_forward=1)],
                     ignore_index=True)
    years = labelled.groupby(["school_id", "score_code"]).score_year.apply(np.array).rename("_years")
    rows = rows.merge(years, on=["school_id", "score_code"], how="left")
    rows["prog_history_years"] = [int(np.sum(ys < y)) for ys, y in zip(rows._years, rows.score_year)]
    has_latest = np.array([bool(np.any(ys == y - 1)) for ys, y in zip(rows._years, rows.score_year)])
    reason = np.where(~has_latest, "no_latest_cutoff",
                      np.where(rows.prog_history_years < int(scope["min_history_years"]), "short_history", None))
    return rows.drop(columns="_years").assign(history_scope=reason)


# ---------------------------------------------------------------- Trends
def trends_yoy(config) -> pd.DataFrame:
    """yoy theo từ khóa-năm trên cửa sổ trends.window_start_month..window_end_month (Module 1 của bản 4.0)."""
    t = config["trends"]
    sql = f"""
        with k as (select distinct query_id, keyword, keyword_type, topic_is_school
                   from read_parquet('{silver(config, "trend_keywords")}')
                   where keyword_type in ('school', 'major', 'major_group')),
        s as (select k.keyword_type, k.keyword, bool_or(k.topic_is_school) as topic_is_school, t.year,
                     sum(t.interest)::double as window_sum
              from read_parquet('{silver(config, "trend_timeline")}') t join k using (query_id)
              where t.month between {int(t["window_start_month"])} and {int(t["window_end_month"])}
              group by all)
        select a.*, b.window_sum as previous_sum from s a
        left join s b on a.keyword_type = b.keyword_type and a.keyword = b.keyword and a.year = b.year + 1"""
    frame = duckdb.sql(sql).df()
    eps = float(t["smoothing"])
    both_zero = (frame.window_sum == 0) & (frame.previous_sum == 0)
    frame["yoy"] = np.where(frame.previous_sum.isna() | both_zero, np.nan,
                            np.log((frame.window_sum + eps) / (frame.previous_sum + eps)))
    return frame


# ---------------------------------------------------------------- đặc trưng
def _lag_stats(labelled: pd.DataFrame, key: str, prefix: str, stats) -> pd.DataFrame:
    """Thống kê nhãn theo nhóm `key` ở mỗi năm, gắn vào năm kế tiếp."""
    table = labelled.dropna(subset=[key]).groupby([key, "score_year"]).cutoff_rank.agg(stats)
    table.columns = [f"{prefix}_{c}_lag1" for c in table.columns]
    table = table.reset_index()
    table["score_year"] += 1
    return table


def build_gold(config, programs: pd.DataFrame, lookup: RankLookup, yoy: pd.DataFrame) -> pd.DataFrame:
    """Bảng Gold tham chiếu: mỗi chương trình-năm trong phạm vi mô hình với nhãn và toàn bộ ALL_FEATURES.

    Ràng buộc thông tin: điểm chuẩn chỉ đến năm year-1 (thuộc tính chương trình lấy từ dòng điểm chuẩn năm year-1),
    phổ điểm năm year (năm chưa có phổ điểm dùng năm gần nhất) và Trends tháng 1-6 năm year. Không có đề án năm nay.
    """
    labelled = programs.dropna(subset=["cutoff_rank"])
    rows = model_scope(config, programs)
    rows = rows[rows.history_scope.isna()].drop(columns="history_scope")

    latest = labelled[["school_id", "score_code", "score_year", *LATEST_ATTRIBUTES, "cutoff_rank", "cutoff_mean",
                       "cutoff_rows"]].rename(columns={"cutoff_rank": "prog_lag1", "cutoff_mean": "cutoff_lag1",
                                                       "cutoff_rows": "cutoff_rows_lag1"})
    rows = rows.merge(latest.assign(score_year=latest.score_year + 1), on=KEYS, how="inner")
    for lag in (2, 3):
        shifted = labelled[KEYS + ["cutoff_rank"]].rename(columns={"cutoff_rank": f"prog_lag{lag}"})
        rows = rows.merge(shifted.assign(score_year=shifted.score_year + lag), on=KEYS, how="left")

    stats = ["mean", "median", "min", "max", "std", "count"]
    school = _lag_stats(labelled, "school_id", "school", stats).rename(columns={"school_count_lag1": "school_n_lag1"})
    school2 = school[["school_id", "score_year", "school_mean_lag1"]].assign(
        score_year=lambda f: f.score_year + 1).rename(columns={"school_mean_lag1": "school_mean_lag2"})
    major = _lag_stats(labelled, "major_name", "major", ["mean", "median", "std", "count"]).rename(
        columns={"major_count_lag1": "major_n_lag1"})
    major2 = major[["major_name", "score_year", "major_mean_lag1"]].assign(
        score_year=lambda f: f.score_year + 1).rename(columns={"major_mean_lag1": "major_mean_lag2"})
    group = _lag_stats(labelled, "major_group_name", "group", ["mean", "count"]).rename(
        columns={"group_count_lag1": "group_n_lag1"})
    rows = (rows.merge(school, on=["school_id", "score_year"], how="left")
            .merge(school2, on=["school_id", "score_year"], how="left")
            .merge(major, on=["major_name", "score_year"], how="left")
            .merge(major2, on=["major_name", "score_year"], how="left")
            .merge(group, on=["major_group_name", "score_year"], how="left"))

    lags = rows[["prog_lag1", "prog_lag2", "prog_lag3"]]
    rows["prog_prior"] = rows.prog_lag1
    rows["prog_mean_lag13"] = lags.mean(axis=1)
    rows["prog_change_lag12"] = rows.prog_lag1 - rows.prog_lag2
    rows["prog_std_lag13"] = lags.std(axis=1, ddof=1)
    rows["school_change_lag12"] = rows.school_mean_lag1 - rows.school_mean_lag2
    rows["major_change_lag12"] = rows.major_mean_lag1 - rows.major_mean_lag2
    rows["delta_prog_school"] = rows.prog_prior - rows.school_mean_lag1
    rows["delta_prog_major"] = rows.prog_prior - rows.major_mean_lag1
    rows["delta_major_group"] = rows.major_mean_lag1 - rows.group_mean_lag1
    rows["inter_prior_school"] = rows.prog_prior * rows.school_mean_lag1
    rows["inter_school_major"] = rows.school_mean_lag1 * rows.major_mean_lag1

    # Điểm chuẩn thô năm trước.
    frac = rows.cutoff_lag1 % 1
    rows["cutoff_floor_lag1"] = ((rows.cutoff_lag1 <= 18) & np.isin(frac, [0.0, 0.5])).astype(float)
    city = rows.province_name.fillna("")
    rows["school_major_city"] = np.select([city.str.contains("Hà Nội"), city.str.contains("Hồ Chí Minh")], [1, 2], 0)

    # Phổ điểm năm year (năm chưa có phổ điểm dùng năm gần nhất), tổ hợp của dòng điểm chuẩn năm trước.
    last_cdf = max(lookup.years)
    prior, density, ratio = [], [], []
    for year, blocks, cut in zip(rows.score_year, rows.blocks, rows.cutoff_lag1):
        cdf_year = min(int(year), last_cdf)
        prior.append(float(np.mean([lookup.rank(cdf_year, b, cut) for b in blocks])))
        density.append(float(np.mean([lookup.rank(cdf_year, b, cut - 0.5) - lookup.rank(cdf_year, b, cut + 0.5)
                                      for b in blocks])))
        logs = [np.log(lookup.total(cdf_year, b) / lookup.total(cdf_year - 1, b)) for b in blocks]
        ratio.append(float(np.nanmean(logs)) if len(logs) and not np.all(np.isnan(logs)) else np.nan)
    rows["score_prior"] = prior
    rows["score_density_at_prior"] = density
    rows["block_population_ratio"] = ratio
    rows["score_prior_delta"] = rows.score_prior - rows.prog_lag1
    rows["score_prior_proxy_cdf"] = (rows.score_year > last_cdf).astype(int)

    # Google Trends.
    for kind, column, name in (("school", "school_name", "trend_school_yoy"), ("major", "major_name", "trend_major_yoy"),
                               ("major_group", "major_group_name", "trend_group_yoy")):
        values = yoy[yoy.keyword_type == kind][["keyword", "year", "yoy", "topic_is_school"]].rename(
            columns={"keyword": column, "year": "score_year", "yoy": name, "topic_is_school": f"_{kind}_topic_school"})
        rows = rows.merge(values, on=[column, "score_year"], how="left")
    topic_school = rows._major_topic_school.astype("boolean").fillna(False).astype(bool)
    rows["trend_major_yoy_clean"] = rows.trend_major_yoy.where(~topic_school)

    keep = (KEYS + ["school_name", "program_name", "province_name", "major_name", "major_group_name", "blocks",
                    "offering_carried_forward", "cutoff_rank", "cutoff_mean", "prog_lag1",
                    "score_prior_proxy_cdf"] + ALL_FEATURES)
    rows = rows[keep].sort_values(KEYS).reset_index(drop=True)
    # Làm tròn như Modeler (GOLD_DECIMALS): Spark và pandas cộng theo thứ tự khác nhau nên lệch ~1e-15, đủ làm đổi ngưỡng
    # chia của LightGBM. Sau khi làm tròn, hai bản cho cùng một bảng.
    floats = [c for c in ["cutoff_rank", "cutoff_mean", "prog_lag1"] + ALL_FEATURES if rows[c].dtype.kind == "f"]
    rows[floats] = rows[floats].round(GOLD_DECIMALS)
    return rows


def load_reference(config=None, include_weighted=None):
    """Dựng toàn bộ dữ liệu tham chiếu từ Silver.

    Returns:
        dict config, cdf, lookup, rows (dòng điểm chuẩn kèm scope_reason), programs, yoy, gold.
    """
    config = config or load_config(ROOT / "config" / "pipeline.yaml")
    if include_weighted is None:  # mặc định theo cấu hình, như Modeler
        include_weighted = not config.raw.get("modeler", {}).get("exclude_weighted_subject", False)
    cdf = build_cdf(config)
    lookup = RankLookup(cdf)
    rows = scope_rows(config, include_weighted)
    programs = build_programs(rows[rows.scope_reason.isna()], lookup)
    yoy = trends_yoy(config)
    gold = build_gold(config, programs, lookup, yoy)
    return {"config": config, "cdf": cdf, "lookup": lookup, "rows": rows, "programs": programs, "yoy": yoy,
            "gold": gold}


# ---------------------------------------------------------------- kiểm định ngoài mẫu
BASE_PARAMS = {"n_jobs": 4, "verbosity": -1, "deterministic": True, "force_row_wise": True}
# Mỗi "mô hình" là trung bình dự báo của các LightGBM chỉ khác random_state (model.seeds), để kết luận không phụ thuộc
# vào một lần lấy mẫu con (subsample, colsample_bytree). Đặc tả mục 5.5.
SEEDS = tuple(int(s) for s in load_config(ROOT / "config" / "pipeline.yaml")["model"]["seeds"])


class SeedEnsemble:
    """Trung bình dự báo của len(seeds) LGBMRegressor cùng tham số, khác random_state."""

    def __init__(self, seeds=None, **settings):
        self.seeds = tuple(seeds or SEEDS)
        self.settings = settings

    def fit(self, X, y):
        import lightgbm as lgb
        # Huấn luyện tuần tự: chạy song song các seed (mỗi seed n_jobs=4) làm CPU quá tải và chậm gấp ~3 lần (đo:
        # feature-analysis 2.688 s song song so với 876 s tuần tự).
        self.models = [lgb.LGBMRegressor(**self.settings, random_state=seed).fit(X, y) for seed in self.seeds]
        return self

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.models], axis=0)


def rmse(y, p) -> float:
    """Căn bậc hai trung bình bình phương sai số."""
    return float(np.sqrt(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2)))


# Mục tiêu học là phần thay đổi so với lag-1 (đặc tả D19): mô hình học g(cutoff_rank) - g(prog_prior) và dự báo
# g^-1(g(prog_prior) + f). Mô hình rỗng (f = 0) chính là mốc lag-1.
OFFSET = "prog_prior"


def expanding_oof(data: pd.DataFrame, features, params, years, objective="regression", alpha=None,
                  target="cutoff_rank") -> pd.Series:
    """Dự báo ngoài mẫu theo cửa sổ mở rộng: năm y dùng mô hình học từ các năm < y.

    Mỗi năm dùng một SeedEnsemble (trung bình các seed của model.seeds), học phần thay đổi `target` − prog_prior trên
    thang thô; dự báo = prog_prior + đầu ra mô hình. `features` rỗng là mốc lag-1 (phần thay đổi bằng 0, đặc tả D21).

    Returns:
        Series dự báo (chỉ số theo `data`) cho các dòng thuộc `years`; dự báo điểm được cắt về [0, 1].
    """
    out = pd.Series(np.nan, index=data.index)
    settings = {**BASE_PARAMS, **params, "objective": objective}
    if alpha is not None:
        settings["alpha"] = alpha
    for year in years:
        train, test = data[data.score_year < year], data[data.score_year == year]
        change = train[target] - train[OFFSET]
        if features:
            shift = SeedEnsemble(**settings).fit(train[list(features)], change).predict(test[list(features)])
        elif objective == "regression":  # không đặc trưng: mốc lag-1, trạng thái xuất phát của mọi quyết định (D21)
            shift = 0.0
        else:  # phân vị không đặc trưng: phân vị thực nghiệm của phần thay đổi (D23)
            shift = float(np.quantile(change, alpha))
        pred = test[OFFSET].to_numpy(dtype=float) + shift
        out.loc[test.index] = np.clip(pred, 0, 1) if objective == "regression" else pred
    return out


def cluster_bootstrap_gain_loss(clusters, years, loss_a, loss_b, reps=500, seed=42, root=False) -> dict:
    """Mức lợi mean(loss_a) − mean(loss_b) (căn trước khi trừ nếu root) và CI 95% bằng bootstrap hai chiều (trường, năm).

    Mỗi lần lấy mẫu lại chọn có hoàn lại các trường và, độc lập, các năm; ô (trường, năm) có trọng số bằng tích số lần
    được chọn (D23). gain > 0 nghĩa là b tốt hơn a. Cùng phép tính với admission_core.modeler.training.cluster_bootstrap.
    """
    frame = pd.DataFrame({"c": np.asarray(clusters), "y": np.asarray(years), "a": np.asarray(loss_a, float),
                          "b": np.asarray(loss_b, float), "n": 1.0})
    cells = frame.groupby(["c", "y"])[["a", "b", "n"]].sum()
    a, b, n = (cells[k].unstack(fill_value=0.0).to_numpy() for k in ("a", "b", "n"))
    rng = np.random.default_rng(seed)
    ws = np.stack([np.bincount(r, minlength=n.shape[0]) for r in rng.integers(0, n.shape[0], (reps, n.shape[0]))])
    wy = np.stack([np.bincount(r, minlength=n.shape[1]) for r in rng.integers(0, n.shape[1], (reps, n.shape[1]))])
    finish = np.sqrt if root else (lambda v: v)
    total = np.einsum("rs,sy,ry->r", ws, n, wy)
    gains = finish(np.einsum("rs,sy,ry->r", ws, a, wy) / total) - finish(np.einsum("rs,sy,ry->r", ws, b, wy) / total)
    point = finish(a.sum() / n.sum()) - finish(b.sum() / n.sum())
    return {"gain": float(point), "ci_low": float(np.quantile(gains, 0.025)), "ci_high": float(np.quantile(gains, 0.975))}


def cluster_bootstrap_gain(y, pred_a, pred_b, clusters, years, reps=500, seed=42) -> dict:
    """RMSE(a) − RMSE(b) và khoảng tin cậy 95% bằng bootstrap hai chiều (trường, năm). gain > 0 nghĩa là b tốt hơn a."""
    y = np.asarray(y, float)
    return cluster_bootstrap_gain_loss(clusters, years, (y - np.asarray(pred_a, float)) ** 2,
                                       (y - np.asarray(pred_b, float)) ** 2, reps, seed, root=True)


# ---------------------------------------------------------------- mô hình phân phối
QUANTILES = (0.1, 0.5, 0.9)
LOGIT_EPS = 1e-4


def to_space(values, space: str) -> np.ndarray:
    """Đưa cutoff_rank sang không gian mô hình: "raw" giữ nguyên, "logit" lấy ln(r / (1 - r)) sau khi kẹp."""
    values = np.asarray(values, dtype=float)
    if space == "raw":
        return values
    clipped = np.clip(values, LOGIT_EPS, 1 - LOGIT_EPS)
    return np.log(clipped / (1 - clipped))


def from_space(values, space: str) -> np.ndarray:
    """Đưa giá trị từ không gian mô hình về thang [0, 1]."""
    values = np.asarray(values, dtype=float)
    return np.clip(values, 0, 1) if space == "raw" else 1 / (1 + np.exp(-values))


def distribution_oof(data: pd.DataFrame, features, params, years, space: str) -> pd.DataFrame:
    """Dự báo ngoài mẫu của mô hình điểm và ba mô hình phân vị trong không gian `space`.

    Mọi mô hình học phần thay đổi g(cutoff_rank) − g(prog_prior); dự báo = g(prog_prior) + đầu ra mô hình.

    Returns:
        DataFrame (chỉ số theo `data`, các dòng thuộc `years`) cột mu_space, mu, y_space, q10, q50, q90 (không gian
        `space`, đã sắp xếp lại nếu cắt nhau) và quantiles_crossed.
    """
    frames = []
    for year in years:
        train, test = data[data.score_year < year], data[data.score_year == year]
        target = to_space(train.cutoff_rank, space) - to_space(train[OFFSET], space)
        offset = to_space(test[OFFSET], space)
        if features:
            point = SeedEnsemble(**BASE_PARAMS, **params, objective="regression").fit(train[list(features)], target)
            raw = np.column_stack([offset + SeedEnsemble(**BASE_PARAMS, **params, objective="quantile", alpha=q)
                                   .fit(train[list(features)], target).predict(test[list(features)]) for q in QUANTILES])
            mu = offset + point.predict(test[list(features)])
        else:  # mốc lag-1 (D23): phần thay đổi 0, phân vị thực nghiệm của phần thay đổi trên năm huấn luyện
            raw = np.column_stack([offset + float(np.quantile(target, q)) for q in QUANTILES])
            mu = offset
        out = pd.DataFrame(index=test.index)
        out["mu_space"] = np.clip(mu, 0, 1) if space == "raw" else mu
        out["mu"] = from_space(mu, space)
        out["y_space"] = to_space(test.cutoff_rank, space)
        out["quantiles_crossed"] = (np.diff(raw, axis=1) < 0).any(axis=1)
        ordered = np.sort(raw, axis=1)
        if space == "raw":
            ordered = np.clip(ordered, 0, 1)
        for i, q in enumerate(QUANTILES):
            out[f"q{int(q * 100)}"] = ordered[:, i]
        frames.append(out)
    return pd.concat(frames)


def conformal_quantile(scores, level: float) -> float:
    """Phần tử thứ ceil((n + 1) * level) của điểm phù hợp đã sắp xếp (tối đa phần tử thứ n)."""
    scores = np.sort(np.asarray(scores, dtype=float))
    return float(scores[min(int(np.ceil((len(scores) + 1) * level)), len(scores)) - 1])


def calibrate_cqr(oof: pd.DataFrame, years: pd.Series, level: float, space: str) -> pd.DataFrame:
    """Khoảng conformal (CQR) cho năm y từ dự báo ngoài mẫu năm y-1; thêm sigma theo hai phương án.

    Args:
        oof: kết quả distribution_oof.
        years: năm của từng dòng (cùng chỉ số với oof).
        level: mức bao phủ, ví dụ 0.8.
        space: "raw" hoặc "logit".

    Returns:
        oof (bỏ năm đầu) thêm conformal_q, lo_space, hi_space, lo, hi (thang [0, 1]), sigma_interval, sigma_residual.
    """
    from scipy.stats import norm
    frame = oof.assign(score_year=years.loc[oof.index].to_numpy())
    parts = []
    for year in sorted(frame.score_year.unique()):
        prev = frame[frame.score_year == year - 1]
        if prev.empty:
            continue
        # CQR chuẩn hóa theo độ rộng (D22): điểm >= -0,5 nên khoảng không bao giờ bị lật (#25).
        q_hat = conformal_quantile(np.maximum(prev.q10 - prev.y_space, prev.y_space - prev.q90)
                                   / np.maximum(prev.q90 - prev.q10, 1e-6), level)
        cur = frame[frame.score_year == year].copy()
        width = np.maximum(cur.q90 - cur.q10, 1e-6)
        lo, hi = cur.q10 - q_hat * width, cur.q90 + q_hat * width
        if space == "raw":
            lo, hi = lo.clip(0, 1), hi.clip(0, 1)
        cur["conformal_q"], cur["lo_space"], cur["hi_space"] = q_hat, lo, hi
        cur["lo"], cur["hi"] = from_space(lo, space), from_space(hi, space)
        z = norm.ppf(0.5 + level / 2)
        cur["sigma_interval"] = np.maximum((hi - lo) / (2 * z), 1e-4)
        cur["sigma_residual"] = max(float(np.sqrt(np.mean((prev.y_space - prev.mu_space) ** 2))), 1e-4)
        parts.append(cur)
    return pd.concat(parts)
