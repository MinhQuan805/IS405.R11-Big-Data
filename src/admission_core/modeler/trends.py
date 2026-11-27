"""Tín hiệu Google Trends theo cửa sổ nowcasting (đặc tả mục 5.4).

    window_sum_{entity,year} = tổng interest các tháng window_start_month..window_end_month của năm year
    yoy_{entity,year}        = ln((window_sum_{year} + smoothing) / (window_sum_{year-1} + smoothing))

yoy để trống khi năm trước khuyết hoặc cả hai năm bằng 0.
"""
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from admission_core.spark import to_uri

# Loại thực thể -> cột chương trình dùng để ghép, và tên đặc trưng.
ENTITY_TYPES = {"school": ("school_name", "trend_school_yoy"),
                "major": ("major_name", "trend_major_yoy"),
                "major_group": ("major_group_name", "trend_group_yoy")}


def trends_yoy(spark: SparkSession, config) -> DataFrame:
    """yoy của mỗi thực thể-năm từ silver/trend_timeline và silver/trend_keywords.

    Args:
        spark: SparkSession.
        config: Config. Dùng trends.window_start_month, window_end_month, smoothing.

    Returns:
        DataFrame cột keyword_type, keyword, year, topic_is_school (có truy vấn của thực thể được Google ghép với chủ đề
        là một trường), window_sum, previous_sum, yoy (bảng gold/trends_yoy).
    """
    settings = config["trends"]
    start, end = int(settings["window_start_month"]), int(settings["window_end_month"])
    smoothing = float(settings["smoothing"])
    keywords = (spark.read.parquet(to_uri(config.lake("silver", "trend_keywords")))
                .filter(F.col("keyword_type").isin(list(ENTITY_TYPES)))
                .select("query_id", "keyword", "keyword_type", "topic_is_school").distinct())
    sums = (spark.read.parquet(to_uri(config.lake("silver", "trend_timeline")))
            .filter(F.col("month").between(start, end))
            .join(keywords, "query_id")
            .groupBy("keyword_type", "keyword", "year")
            .agg(F.bool_or("topic_is_school").alias("topic_is_school"),
                 F.sum("interest").cast("double").alias("window_sum")))
    previous = sums.select("keyword_type", "keyword", (F.col("year") + 1).alias("year"),
                           F.col("window_sum").alias("previous_sum"))
    joined = sums.join(previous, ["keyword_type", "keyword", "year"], "left")
    both_zero = (F.col("window_sum") == 0) & (F.col("previous_sum") == 0)
    yoy = F.when(F.col("previous_sum").isNull() | both_zero, F.lit(None).cast("double")).otherwise(
        F.log((F.col("window_sum") + smoothing) / (F.col("previous_sum") + smoothing)))
    return joined.select("keyword_type", "keyword", "year", "topic_is_school", "window_sum", "previous_sum",
                         yoy.alias("yoy"))


def attach_trends(rows: DataFrame, yoy: DataFrame) -> DataFrame:
    """Gắn trend_school_yoy, trend_major_yoy, trend_group_yoy và trend_major_yoy_clean vào chương trình-năm.

    Ghép khi tên trường, ngành, nhóm ngành trùng đúng từ khóa và cùng năm. trend_major_yoy_clean là trend_major_yoy,
    để trống khi từ khóa ngành được ghép với chủ đề là một trường.

    Args:
        rows: DataFrame chương trình-năm (cần school_name, major_name, major_group_name, score_year).
        yoy: kết quả trends_yoy.

    Returns:
        `rows` thêm bốn cột đặc trưng Trends.
    """
    for kind, (column, name) in ENTITY_TYPES.items():
        values = yoy.filter(F.col("keyword_type") == kind).select(
            F.col("keyword").alias(column), F.col("year").alias("score_year"), F.col("yoy").alias(name),
            F.col("topic_is_school").alias(f"_{kind}_topic_school"))
        rows = rows.join(values, [column, "score_year"], "left")
    clean = F.when(~F.coalesce(F.col("_major_topic_school"), F.lit(False)), F.col("trend_major_yoy"))
    return (rows.withColumn("trend_major_yoy_clean", clean)
            .drop(*[f"_{kind}_topic_school" for kind in ENTITY_TYPES]))
