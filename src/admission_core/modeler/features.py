"""Bảng Gold: mỗi chương trình-năm với nhãn và toàn bộ 43 đặc trưng ứng viên (đặc tả mục 5.1–5.4).

Ràng buộc thời gian: đặc trưng dựa trên nhãn chỉ dùng năm year-1 trở về trước. Thông tin năm year chỉ gồm thông tin
công bố trước điểm chuẩn: danh sách tổ hợp và cờ môn hệ số (đề án), phổ điểm (tháng 7) và Trends tháng 1–6.
Giá trị khuyết để trống (null); LightGBM học hướng rẽ nhánh cho giá trị khuyết.
"""
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from admission_core.contracts import PROGRAM_KEYS, SCIENCE_BLOCKS, TARGET
from admission_core.modeler.labels import with_forecast_rows
from admission_core.modeler.score_distribution import rank_lookup
from admission_core.modeler.trends import attach_trends

# Bể đặc trưng ứng viên theo loại dữ liệu nguồn (đặc tả mục 5). Kết luận kiểm nghiệm ở mục 5.5.
FEATURE_SOURCES = {
    "program_history": ["prog_prior", "is_new_program", "prog_lag2", "prog_lag3", "prog_mean_lag13",
                        "prog_change_lag12", "prog_std_lag13", "prog_history_years"],
    "cutoff_rows": ["cutoff_lag1", "cutoff_floor_lag1", "cutoff_rows_lag1", "num_blocks", "num_blocks_listed",
                    "weighted_subject", "block_science_share"],
    "score_distribution": ["score_prior", "score_prior_delta", "score_density_at_prior", "block_population_ratio"],
    "school": ["school_mean_lag1", "school_median_lag1", "school_min_lag1", "school_max_lag1", "school_std_lag1",
               "school_n_lag1", "school_change_lag12", "school_major_city", "delta_prog_school",
               "inter_prior_school"],
    "major": ["major_mean_lag1", "major_median_lag1", "major_n_lag1", "major_std_lag1", "major_change_lag12",
              "group_mean_lag1", "group_n_lag1", "delta_prog_major", "delta_major_group", "inter_school_major"],
    "trends": ["trend_school_yoy", "trend_major_yoy", "trend_group_yoy", "trend_major_yoy_clean"],
}
CANDIDATE_FEATURES = [name for names in FEATURE_SOURCES.values() for name in names]
IDENTITY = ["school_id", "school_name", "score_code", "program_name", "score_year", "province_name", "major_name",
            "major_group_name", "blocks", "offering_carried_forward"]
# Số chữ số thập phân của mọi cột số thực trong Gold.
GOLD_DECIMALS = 10
# Ngưỡng của cutoff_floor_lag1: điểm chuẩn tròn (phần lẻ 0 hoặc 0,5) không quá mức này được coi là ngưỡng sàn.
FLOOR_MAX = 18


def _group_stats(labelled: DataFrame, key: str, prefix: str, stats, lag: int = 1) -> DataFrame:
    """Thống kê nhãn theo nhóm `key` ở mỗi năm, gắn vào năm year + lag.

    Args:
        labelled: chương trình-năm có nhãn.
        key: cột nhóm (school_id, major_name hoặc major_group_name).
        prefix: tiền tố tên cột kết quả (school, major, group).
        stats: tập con của mean, median, min, max, std, n.
        lag: số năm dịch.

    Returns:
        DataFrame cột key, score_year và {prefix}_{stat}_lag{lag}.
    """
    target = F.col(TARGET)
    exprs = {"mean": F.avg(target), "median": F.median(target), "min": F.min(target), "max": F.max(target),
             "std": F.stddev_samp(target), "n": F.count(target)}
    return (labelled.filter(F.col(key).isNotNull()).groupBy(key, "score_year")
            .agg(*[exprs[s].alias(f"{prefix}_{s}_lag{lag}") for s in stats])
            .withColumn("score_year", F.col("score_year") + lag))


def _score_distribution_features(rows: DataFrame, distribution: DataFrame) -> DataFrame:
    """score_prior, score_density_at_prior, block_population_ratio, score_prior_proxy_cdf.

    Phép tra dùng phổ điểm năm cdf_year = min(year, năm cuối có phổ điểm) và danh sách tổ hợp năm year.

    Args:
        rows: chương trình-năm có blocks, cutoff_lag1.
        distribution: phổ điểm theo CDF_COLUMNS.

    Returns:
        `rows` thêm bốn cột trên.
    """
    last_cdf = distribution.agg(F.max("score_year")).first()[0]
    keyed = rows.withColumn("_row", F.row_number().over(Window.orderBy(*PROGRAM_KEYS)).cast("long"))
    exploded = keyed.select("_row", F.least(F.col("score_year"), F.lit(last_cdf)).alias("cdf_year"), "cutoff_lag1",
                            F.posexplode("blocks").alias("_pos", "block"))

    # Phân vị của điểm chuẩn năm trước (offset 0) và hai mức lân cận -0,5 / +0,5 điểm.
    offsets = (0.0, -0.5, 0.5)
    asks = exploded.filter(F.col("cutoff_lag1").isNotNull())
    queries = None
    for kind, delta in enumerate(offsets):
        part = asks.select("_row", F.lit(kind).alias("_kind"),
                           (F.col("_row") * 64 + F.col("_pos") * 4 + kind).alias("query_id"),
                           F.col("cdf_year").alias("score_year"), "block",
                           (F.col("cutoff_lag1") + delta).alias("score_value"))
        queries = part if queries is None else queries.unionByName(part)
    ranked = queries.select("_row", "_kind", "query_id").join(
        rank_lookup(queries, distribution).select("query_id", "rank_ge"), "query_id")
    by_kind = [F.avg(F.when(F.col("_kind") == kind, F.col("rank_ge"))) for kind in range(len(offsets))]
    # Cùng một tập tổ hợp ở ba mức, nên trung bình của hiệu bằng hiệu của trung bình.
    priors = ranked.groupBy("_row").agg(by_kind[0].alias("score_prior"),
                                        (by_kind[1] - by_kind[2]).alias("score_density_at_prior"))

    # Log tỷ số quần thể tổ hợp so với năm trước (không cần điểm chuẩn năm trước).
    totals = distribution.select("score_year", "block", "total_candidates").distinct()
    current = totals.select(F.col("score_year").alias("cdf_year"), "block", F.col("total_candidates").alias("_now"))
    before = totals.select((F.col("score_year") + 1).alias("cdf_year"), "block",
                           F.col("total_candidates").alias("_before"))
    ratio = (exploded.join(current, ["cdf_year", "block"], "left").join(before, ["cdf_year", "block"], "left")
             .groupBy("_row").agg(F.avg(F.log(F.col("_now") / F.col("_before"))).alias("block_population_ratio")))

    return (keyed.join(priors, "_row", "left").join(ratio, "_row", "left").drop("_row")
            .withColumn("score_prior_proxy_cdf", (F.col("score_year") > F.lit(last_cdf)).cast("int")))


def build_gold(programs: DataFrame, yoy: DataFrame, distribution: DataFrame, config) -> DataFrame:
    """Dựng bảng gold/program_features.

    Args:
        programs: kết quả build_programs (chương trình-năm có nhãn, mọi năm trong phạm vi).
        yoy: kết quả trends_yoy.
        distribution: phổ điểm theo CDF_COLUMNS.
        config: Config. Dùng scope.last_year, forecast_year, first_training_year.

    Returns:
        DataFrame cột IDENTITY, cutoff_rank, cutoff_mean, prog_lag1, score_prior_proxy_cdf và CANDIDATE_FEATURES, từ
        first_training_year tới forecast_year, sắp theo PROGRAM_KEYS.
    """
    scope = config.scope
    labelled = programs.filter(F.col(TARGET).isNotNull())
    rows = (with_forecast_rows(programs, scope["last_year"], scope["forecast_year"])
            .filter(F.col("score_year") >= scope["first_training_year"]))

    # Lịch sử của chính chương trình.
    history = labelled.select("school_id", "score_code", "score_year", TARGET, "cutoff_mean", "cutoff_rows")
    for lag in (1, 2, 3):
        columns = [F.col(TARGET).alias(f"prog_lag{lag}")]
        if lag == 1:
            columns += [F.col("cutoff_mean").alias("cutoff_lag1"), F.col("cutoff_rows").alias("cutoff_rows_lag1")]
        shifted = history.select("school_id", "score_code", (F.col("score_year") + lag).alias("score_year"), *columns)
        rows = rows.join(shifted, PROGRAM_KEYS, "left")
    seen = labelled.select("school_id", "score_code", F.col("score_year").alias("_seen"))
    years = (rows.select(*PROGRAM_KEYS).join(seen, ["school_id", "score_code"])
             .groupBy(*PROGRAM_KEYS).agg(F.sum((F.col("_seen") < F.col("score_year")).cast("int"))
                                         .alias("prog_history_years")))
    rows = (rows.join(years, PROGRAM_KEYS, "left")
            .withColumn("prog_history_years", F.coalesce("prog_history_years", F.lit(0))))

    # Mặt bằng trường, ngành, nhóm ngành, toàn quốc năm trước.
    school = _group_stats(labelled, "school_id", "school", ["mean", "median", "min", "max", "std", "n"])
    school2 = _group_stats(labelled, "school_id", "school", ["mean"], lag=2)
    major = _group_stats(labelled, "major_name", "major", ["mean", "median", "std", "n"])
    major2 = _group_stats(labelled, "major_name", "major", ["mean"], lag=2)
    group = _group_stats(labelled, "major_group_name", "group", ["mean", "n"])
    national = (labelled.groupBy("score_year").agg(F.avg(TARGET).alias("national_mean_lag1"))
                .withColumn("score_year", F.col("score_year") + 1))
    rows = (rows.join(school, ["school_id", "score_year"], "left")
            .join(school2, ["school_id", "score_year"], "left")
            .join(major, ["major_name", "score_year"], "left")
            .join(major2, ["major_name", "score_year"], "left")
            .join(group, ["major_group_name", "score_year"], "left")
            .join(national, ["score_year"], "left"))

    c = F.col
    lags = [c(f"prog_lag{lag}") for lag in (1, 2, 3)]
    available = sum(F.when(v.isNotNull(), 1).otherwise(0) for v in lags)
    total = sum(F.coalesce(v, F.lit(0.0)) for v in lags)
    mean13 = total / available
    squares = sum(F.when(v.isNotNull(), (v - mean13) ** 2).otherwise(0.0) for v in lags)
    cold_start = F.coalesce(0.5 * c("school_mean_lag1") + 0.5 * c("major_mean_lag1"), c("school_mean_lag1"),
                            c("major_mean_lag1"), c("group_mean_lag1"), c("national_mean_lag1"))
    floor = (c("cutoff_lag1") <= FLOOR_MAX) & (c("cutoff_lag1") % 1).isin(0.0, 0.5)
    science = F.array(*[F.lit(b) for b in SCIENCE_BLOCKS])
    province = F.coalesce(c("province_name"), F.lit(""))
    rows = (rows
            .withColumn("is_new_program", c("prog_lag1").isNull().cast("int"))
            .withColumn("prog_prior", F.coalesce(c("prog_lag1"), cold_start))
            .withColumn("prog_mean_lag13", F.when(available > 0, mean13))
            .withColumn("prog_change_lag12", c("prog_lag1") - c("prog_lag2"))
            .withColumn("prog_std_lag13", F.when(available >= 2, F.sqrt(squares / (available - 1))))
            .withColumn("school_change_lag12", c("school_mean_lag1") - c("school_mean_lag2"))
            .withColumn("major_change_lag12", c("major_mean_lag1") - c("major_mean_lag2"))
            .withColumn("delta_prog_school", c("prog_prior") - c("school_mean_lag1"))
            .withColumn("delta_prog_major", c("prog_prior") - c("major_mean_lag1"))
            .withColumn("delta_major_group", c("major_mean_lag1") - c("group_mean_lag1"))
            .withColumn("inter_prior_school", c("prog_prior") * c("school_mean_lag1"))
            .withColumn("inter_school_major", c("school_mean_lag1") * c("major_mean_lag1"))
            .withColumn("cutoff_floor_lag1", F.when(c("cutoff_lag1").isNotNull(), floor.cast("double")))
            .withColumn("block_science_share", F.when(F.size("blocks") > 0, F.size(F.array_intersect("blocks", science))
                                                      / F.size("blocks")))
            .withColumn("school_major_city", F.when(province.contains("Hà Nội"), 1)
                        .when(province.contains("Hồ Chí Minh"), 2).otherwise(0)))
    rows = _score_distribution_features(rows, distribution)
    rows = rows.withColumn("score_prior_delta", c("score_prior") - c("prog_lag1"))
    rows = attach_trends(rows, yoy)
    columns = IDENTITY + [TARGET, "cutoff_mean", "prog_lag1", "score_prior_proxy_cdf"] + CANDIDATE_FEATURES
    rows = rows.select(*columns)
    # Spark cộng theo thứ tự khác pandas nên kết quả lệch ~1e-15; lệch nhỏ vậy vẫn đổi được ngưỡng chia của LightGBM.
    # Làm tròn mọi cột số thực để Gold không phụ thuộc thứ tự cộng (bản tham chiếu làm tròn giống hệt).
    doubles = {f.name for f in rows.schema.fields if f.dataType.typeName() == "double"}
    rounded = [F.round(c, GOLD_DECIMALS).alias(c) if c in doubles else c for c in columns]
    return rows.select(*rounded).orderBy(*PROGRAM_KEYS)


def validate_gold(frame) -> None:
    """Kiểm tra bất biến trên bảng Gold đã thu về driver (pandas).

    Args:
        frame: bảng Gold dạng pandas DataFrame.

    Returns:
        None.

    Lỗi:
        ValueError nếu trùng khóa chương trình-năm, nhãn ngoài [0, 1], prog_prior khuyết, hoặc đặc trưng chứa vô cực.
    """
    import numpy as np
    if frame.duplicated(PROGRAM_KEYS).any():
        raise ValueError("Gold trùng khóa chương trình-năm")
    if not frame[TARGET].dropna().between(0, 1).all():
        raise ValueError("cutoff_rank ngoài [0, 1]")
    if frame["prog_prior"].isna().any():
        raise ValueError("prog_prior khuyết: thiếu cả dữ liệu trường, ngành, nhóm ngành và toàn quốc")
    if np.isinf(frame[CANDIDATE_FEATURES].to_numpy(dtype=float)).any():
        raise ValueError("Đặc trưng chứa vô cực")
