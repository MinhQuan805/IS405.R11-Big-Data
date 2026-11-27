"""Phổ điểm theo (năm, tổ hợp) và phép tra phân vị (đặc tả mục 5.1).

rank_{block,year}(score_value) = 1 - CDF_{block,year}(score_value^-) = tỷ lệ thí sinh có tổng điểm >= score_value.
"""
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from admission_core.contracts import BLOCK_SUBJECTS, CDF_COLUMNS
from admission_core.spark import to_uri

# Số chữ số thập phân của mức điểm truy vấn trước khi tra phổ điểm (mốc phổ điểm có 2 chữ số).
QUERY_DECIMALS = 9


def block_scores(exam_scores: DataFrame) -> DataFrame:
    """Tổng điểm ba môn của từng thí sinh theo từng tổ hợp, chỉ khi thí sinh có đủ ba môn.

    Args:
        exam_scores: bảng silver/exam_scores (score_year, program và các cột điểm môn).

    Returns:
        DataFrame cột score_year, program, block, score_value (làm tròn 2 chữ số, trong [0, 30]).
    """
    parts = []
    for block, (a, b, c) in BLOCK_SUBJECTS.items():
        complete = F.col(a).isNotNull() & F.col(b).isNotNull() & F.col(c).isNotNull()
        parts.append(exam_scores.filter(complete).select(
            "score_year", "program", F.lit(block).alias("block"),
            F.round(F.col(a) + F.col(b) + F.col(c), 2).alias("score_value")))
    stacked = parts[0]
    for part in parts[1:]:
        stacked = stacked.unionByName(part)
    return stacked.filter(F.col("score_value").between(0, 30))


def summarize(scores: DataFrame) -> DataFrame:
    """Hàm phân phối thực nghiệm theo (năm, tổ hợp) tại mọi mức điểm có thí sinh.

    Args:
        scores: DataFrame cột score_year, block, score_value.

    Returns:
        DataFrame theo CDF_COLUMNS. candidates_below = số thí sinh có điểm < score_value; cdf_le = CDF(score_value);
        rank_ge = 1 - CDF(score_value^-).
    """
    counts = scores.groupBy("score_year", "block", "score_value").agg(F.count(F.lit(1)).alias("candidate_count"))
    group = Window.partitionBy("score_year", "block")
    cumulative = F.sum("candidate_count").over(
        group.orderBy("score_value").rowsBetween(Window.unboundedPreceding, Window.currentRow))
    return (counts
            .withColumn("total_candidates", F.sum("candidate_count").over(group))
            .withColumn("candidates_below", cumulative - F.col("candidate_count"))
            .withColumn("cdf_le", cumulative / F.col("total_candidates"))
            .withColumn("rank_ge", 1 - F.col("candidates_below") / F.col("total_candidates"))
            .select(*CDF_COLUMNS))


def build_score_distribution(spark: SparkSession, config) -> tuple[DataFrame, DataFrame]:
    """Dựng phổ điểm từ silver/exam_scores.

    Args:
        spark: SparkSession.
        config: Config.

    Returns:
        (distribution, population):
            distribution: bảng theo CDF_COLUMNS (gold/score_distribution).
            population: số thí sinh có đủ ba môn theo (score_year, program, block), cột count.
    """
    scores = block_scores(spark.read.parquet(to_uri(config.lake("silver", "exam_scores"))))
    population = scores.groupBy("score_year", "program", "block").count()
    return summarize(scores), population


def rank_lookup(queries: DataFrame, distribution: DataFrame, score_column: str = "score_value") -> DataFrame:
    """Tra rank_ge của nhiều mức điểm cùng lúc, không cần join theo khoảng.

    Mốc phổ điểm và câu truy vấn được xếp chung theo (điểm, loại) trong từng (năm, tổ hợp); câu truy vấn đứng trước
    mốc cùng điểm, nên số thí sinh lũy kế của mốc gần nhất phía trước là số thí sinh có điểm nhỏ hơn hẳn mức truy vấn.

    Args:
        queries: DataFrame cột query_id (long, duy nhất), score_year, block và cột điểm `score_column`.
        distribution: bảng theo CDF_COLUMNS.
        score_column: tên cột điểm trong `queries`.

    Returns:
        DataFrame cột query_id, rank_ge, total_candidates. Điểm thấp hơn mọi mốc cho rank_ge = 1; (năm, tổ hợp) không có
        phổ điểm cho null.
    """
    knots = distribution.select("score_year", "block", F.col("score_value").alias("_score"),
                                (F.col("candidates_below") + F.col("candidate_count")).alias("_cum_le"),
                                F.lit(None).cast("long").alias("query_id"), F.lit(1).alias("_kind"))
    # Làm tròn mức truy vấn để sai số dấu phẩy động (ví dụ trung bình 24.050000000000004) không đẩy mức điểm sang
    # phía bên kia của mốc 24.05 và bỏ sót thí sinh đạt đúng mức đó.
    asks = queries.select("score_year", "block", F.round(F.col(score_column).cast("double"), QUERY_DECIMALS).alias("_score"),
                          F.lit(None).cast("long").alias("_cum_le"), "query_id", F.lit(0).alias("_kind"))
    window = (Window.partitionBy("score_year", "block").orderBy("_score", "_kind")
              .rowsBetween(Window.unboundedPreceding, Window.currentRow))
    merged = knots.unionByName(asks).withColumn("_below", F.last("_cum_le", ignorenulls=True).over(window))
    totals = distribution.select("score_year", "block", "total_candidates").distinct()
    return (merged.filter("_kind = 0").join(totals, ["score_year", "block"], "left")
            .select("query_id", (1 - F.coalesce("_below", F.lit(0)) / F.col("total_candidates")).alias("rank_ge"),
                    "total_candidates"))
