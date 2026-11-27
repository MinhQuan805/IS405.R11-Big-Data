"""Phạm vi bài toán và nhãn cutoff_rank của chương trình-năm (đặc tả mục 5.0, 5.2)."""
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from admission_core.contracts import PROGRAM_KEYS, SUPPORTED_BLOCKS, TARGET
from admission_core.modeler.score_distribution import rank_lookup
from admission_core.spark import to_uri

THPT = "Điểm thi THPT"
UNIVERSITY = "Đại học"
# Thứ tự gán scope_reason: dòng nhận lý do đầu tiên thỏa. weighted_subject chỉ dùng khi
# modeler.exclude_weighted_subject = true.
SCOPE_ORDER = ["other_admission_method", "non_university", "forecast_year", "outside_study_years",
               "cutoff_outside_0_30", "no_supported_block", "weighted_subject"]


def scope_rows(spark: SparkSession, config) -> DataFrame:
    """Các dòng điểm chuẩn hợp lệ (clean_issue null) kèm blocks và scope_reason.

    Args:
        spark: SparkSession.
        config: Config. Dùng scope.first_year, last_year, forecast_year và modeler.exclude_weighted_subject.

    Returns:
        silver/cutoff_scores (chỉ dòng hợp lệ) thêm cột blocks (tổ hợp được hỗ trợ trong blocks_listed, đã sắp xếp,
        không trùng) và scope_reason (null nghĩa là trong phạm vi). Dòng năm dự báo có lý do "forecast_year": được
        giữ để đối chiếu, không làm nhãn.
    """
    scope = config.scope
    supported = F.array(*[F.lit(b) for b in SUPPORTED_BLOCKS])
    rows = (spark.read.parquet(to_uri(config.lake("silver", "cutoff_scores")))
            .filter(F.col("clean_issue").isNull())
            .withColumn("blocks", F.array_sort(F.array_intersect("blocks_listed", supported))))
    conditions = {
        "other_admission_method": F.col("score_admission_name") != THPT,
        "non_university": F.col("school_type") != UNIVERSITY,
        "forecast_year": F.col("score_year") == scope["forecast_year"],
        "outside_study_years": ~F.col("score_year").between(scope["first_year"], scope["last_year"]),
        "cutoff_outside_0_30": ~F.col("score_mark").between(0, 30),
        "no_supported_block": F.size("blocks") == 0,
        "weighted_subject": F.col("weighted_subject"),
    }
    exclude_weighted = bool(config.raw.get("modeler", {}).get("exclude_weighted_subject", False))
    reason = None
    for name in SCOPE_ORDER:
        if name == "weighted_subject" and not exclude_weighted:
            continue
        # Điều kiện null (ví dụ school_type khuyết) được coi là thỏa, như phép so sánh khác trong pandas.
        test = F.coalesce(conditions[name], F.lit(True))
        reason = F.when(test, F.lit(name)) if reason is None else reason.when(test, F.lit(name))
    return rows.withColumn("scope_reason", reason)


def build_programs(rows: DataFrame, distribution: DataFrame) -> DataFrame:
    """Nhãn cutoff_rank và đại lượng phụ của mỗi chương trình-năm.

    cutoff_rank = trung bình rank_ge trên mọi cặp (dòng điểm chuẩn, tổ hợp được hỗ trợ), tra trên phổ điểm cùng năm.

    Args:
        rows: kết quả scope_rows, chỉ các dòng trong phạm vi (scope_reason null).
        distribution: phổ điểm theo CDF_COLUMNS.

    Returns:
        DataFrame theo PROGRAM_KEYS với cutoff_rank, school_name, program_name, province_name (giá trị của dòng có row_id
        nhỏ nhất), cutoff_mean (trung bình điểm chuẩn trên các dòng), cutoff_rows, blocks (hợp các tổ hợp),
        num_blocks, num_blocks_listed (số tổ hợp lớn nhất trong một dòng, kể cả tổ hợp không hỗ trợ),
        weighted_subject (0/1), major_name, major_group_name (chỉ gán khi mọi dòng cùng một ngành, một nhóm ngành).

    Lỗi:
        ValueError nếu một cặp không có phổ điểm của (năm, tổ hợp).
    """
    pairs = (rows.select("row_id", *PROGRAM_KEYS, "score_mark", F.explode("blocks").alias("block"))
             .withColumn("query_id", F.col("row_id") * 16 + F.array_position(
                 F.array(*[F.lit(b) for b in SUPPORTED_BLOCKS]), F.col("block"))))
    ranks = rank_lookup(pairs.select("query_id", "score_year", "block", F.col("score_mark").alias("score_value")),
                        distribution)
    pairs = pairs.join(ranks, "query_id", "left")
    if pairs.filter(F.col("total_candidates").isNull()).limit(1).count():
        raise ValueError("Thiếu phổ điểm cho một số (năm, tổ hợp) của điểm chuẩn")
    label = pairs.groupBy(*PROGRAM_KEYS).agg(F.avg("rank_ge").alias(TARGET))

    first = {name: F.expr(f"min_by({column}, row_id)").alias(name)
             for name, column in (("school_name", "school_name"), ("program_name", "score_name"),
                                  ("province_name", "province_name"))}
    grouped = rows.groupBy(*PROGRAM_KEYS).agg(
        *first.values(),
        F.avg("score_mark").alias("cutoff_mean"),
        F.count(F.lit(1)).alias("cutoff_rows"),
        F.array_sort(F.array_distinct(F.flatten(F.collect_list("blocks")))).alias("blocks"),
        F.max(F.size("blocks_listed")).alias("num_blocks_listed"),
        F.max(F.col("weighted_subject").cast("int")).alias("weighted_subject"),
        F.collect_set("major_name").alias("_majors"),
        F.collect_set("major_group_name").alias("_groups"))
    single_major = F.size("_majors") == 1
    return (grouped.join(label, PROGRAM_KEYS)
            .withColumn("major_name", F.when(single_major, F.col("_majors")[0]))
            .withColumn("major_group_name", F.when(single_major & (F.size("_groups") == 1), F.col("_groups")[0]))
            .withColumn("num_blocks", F.size("blocks"))
            .drop("_majors", "_groups"))


def with_forecast_rows(programs: DataFrame, last_year: int, forecast_year: int) -> DataFrame:
    """Thêm dòng năm dự báo bằng cách chép danh sách chương trình năm cuối có nhãn.

    Args:
        programs: kết quả build_programs.
        last_year: năm có nhãn cuối cùng.
        forecast_year: năm dự báo.

    Returns:
        `programs` nối thêm các dòng năm dự báo (cutoff_rank, cutoff_mean, cutoff_rows null); cột
        offering_carried_forward bằng 1 cho dòng chép, 0 cho dòng gốc.
    """
    future = (programs.filter(F.col("score_year") == last_year)
              .withColumn("score_year", F.lit(forecast_year).cast(programs.schema["score_year"].dataType))
              .withColumn(TARGET, F.lit(None).cast("double"))
              .withColumn("cutoff_mean", F.lit(None).cast("double"))
              .withColumn("cutoff_rows", F.lit(None).cast("long")))
    return (programs.withColumn("offering_carried_forward", F.lit(0))
            .unionByName(future.withColumn("offering_carried_forward", F.lit(1))))
