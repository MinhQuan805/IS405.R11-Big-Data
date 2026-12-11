"""Cleaner cho Google Trends: tách trends.json (lồng nhau) thành các bảng quan hệ silver/trend_*."""
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

# Chủ đề (topic) Google mà mô tả loại cho thấy là một cơ sở đào tạo. Dùng để phát hiện từ khóa ngành
# hoặc nhóm ngành bị ghép nhầm với chủ đề của một trường.
SCHOOL_TOPIC_PATTERN = r"(?i)(trường|học viện|đại học|cao đẳng)"

# Schema tường minh của trends.json (các trường Cleaner dùng). Không để Spark tự suy kiểu: một mảng luôn rỗng
# trong một lần thu thập sẽ bị suy thành array<string> và làm hỏng phép tách.
_RELATED = "array<struct<rank: bigint, query: string, value: string, is_breakout: boolean>>"
RAW_TRENDS_SCHEMA = (
    "query_id string, query string, query_kind string, mid string, title string, type string, "
    "selection_score double, geo string, date_range string, status string, "
    "keywords array<string>, keyword_types array<string>, "
    "keyword_metadata array<struct<keyword: string, keyword_type: string, selected_mid: string, "
    "selected_title: string, selected_type: string, relevance_score: double, selection_reason: string, "
    "candidate_count: bigint>>, "
    # max_interest được ghi dạng số thực (100.0): khai báo bigint làm Spark đọc ra null.
    "interest_over_time struct<nonzero_points: bigint, average_interest: double, max_interest: double, "
    "request_terms: array<string>, timeline: array<struct<date: string, value: bigint>>>, "
    "interest_by_region struct<regions: array<struct<region: string, value: bigint, rank: bigint>>>, "
    f"commonly_searched_queries struct<top_queries: {_RELATED}, rising_queries: {_RELATED}>")


def _clean_text(column):
    """Gộp khoảng trắng liên tiếp và cắt hai đầu; chuỗi rỗng thành null.

    Args:
        column: tên cột hoặc biểu thức cột chuỗi.

    Returns:
        Biểu thức cột chuỗi đã làm gọn.
    """
    expr = F.col(column) if isinstance(column, str) else column
    return F.nullif(F.trim(F.regexp_replace(expr, r"\s+", " ")), F.lit(""))


def clean_trends(spark: SparkSession, config) -> dict:
    """Tách và làm sạch dữ liệu Google Trends thô.

    Args:
        spark: SparkSession.
        config: Config. Dùng paths.raw_trends (mảng JSON, mỗi phần tử là một truy vấn đã thu thập).

    Returns:
        dict tên bảng -> DataFrame:
            trend_queries: một dòng mỗi truy vấn (query_id, query, query_kind, mid, title, topic_type,
                selection_score, status, geo, date_range, nonzero_points, average_interest, max_interest,
                request_terms: các truy vấn gửi chung một yêu cầu, được Google chuẩn hóa chung về đỉnh 100).
            trend_keywords: ánh xạ thực thể tuyển sinh -> truy vấn (query_id, keyword, keyword_type, selected_mid,
                selected_title, selected_type, relevance_score, selection_reason, candidate_count,
                topic_is_school: chủ đề được chọn là một cơ sở đào tạo).
            trend_timeline: chỉ số theo tháng (query_id, date, year, month, interest).
            trend_regions: chỉ số theo tỉnh, ảnh chụp toàn kỳ (query_id, region, rank, value).
            trend_related_queries: truy vấn liên quan, ảnh chụp toàn kỳ (query_id, query_type: top/rising,
                related_query, rank, value, is_breakout).
    """
    raw = (spark.read.schema(RAW_TRENDS_SCHEMA).option("multiLine", True)
           .json(str(config.path("raw_trends"))).localCheckpoint(eager=True))
    queries = raw.select(
        "query_id", _clean_text("query").alias("query"), "query_kind", "mid", _clean_text("title").alias("title"),
        _clean_text("type").alias("topic_type"), F.col("selection_score").cast("double").alias("selection_score"),
        "status", "geo", "date_range",
        F.col("interest_over_time.nonzero_points").cast("int").alias("nonzero_points"),
        F.col("interest_over_time.average_interest").cast("double").alias("average_interest"),
        F.col("interest_over_time.max_interest").cast("double").alias("max_interest"),
        F.col("interest_over_time.request_terms").alias("request_terms"))

    with_meta = raw.filter(F.size("keyword_metadata") > 0).select(
        "query_id", F.explode("keyword_metadata").alias("m")).select(
        "query_id", _clean_text("m.keyword").alias("keyword"), _clean_text("m.keyword_type").alias("keyword_type"),
        _clean_text("m.selected_mid").alias("selected_mid"), _clean_text("m.selected_title").alias("selected_title"),
        _clean_text("m.selected_type").alias("selected_type"),
        F.col("m.relevance_score").cast("double").alias("relevance_score"),
        F.col("m.selection_reason").alias("selection_reason"),
        F.col("m.candidate_count").cast("int").alias("candidate_count"))
    # Truy vấn không có keyword_metadata: ghép keywords với keyword_types theo vị trí.
    fallback = raw.filter(F.coalesce(F.size("keyword_metadata"), F.lit(0)) <= 0).select(
        "query_id", "mid", "title", "type", "selection_score",
        F.explode(F.arrays_zip("keywords", "keyword_types")).alias("k")).select(
        "query_id", _clean_text("k.keywords").alias("keyword"), _clean_text("k.keyword_types").alias("keyword_type"),
        _clean_text("mid").alias("selected_mid"), _clean_text("title").alias("selected_title"),
        _clean_text("type").alias("selected_type"), F.col("selection_score").cast("double").alias("relevance_score"),
        F.lit("default").alias("selection_reason"), F.lit(1).alias("candidate_count"))
    keywords = (with_meta.unionByName(fallback)
                .filter(F.col("keyword").isNotNull())
                .withColumn("topic_is_school", F.coalesce(F.col("selected_type").rlike(SCHOOL_TOPIC_PATTERN), F.lit(False)))
                .dropDuplicates())

    timeline = raw.select("query_id", F.explode("interest_over_time.timeline").alias("p")).select(
        "query_id", F.to_date(F.substring("p.date", 1, 10)).alias("date"), F.col("p.value").cast("int").alias("interest"))
    timeline = timeline.select("query_id", "date", F.year("date").alias("year"), F.month("date").alias("month"),
                               "interest")

    regions = raw.filter(F.col("interest_by_region").isNotNull()).select(
        "query_id", F.explode("interest_by_region.regions").alias("r")).select(
        "query_id", _clean_text("r.region").alias("region"), F.col("r.rank").cast("int").alias("rank"),
        F.col("r.value").cast("int").alias("value"))

    related = None
    for kind, field in (("top", "top_queries"), ("rising", "rising_queries")):
        part = raw.filter(F.col("commonly_searched_queries").isNotNull()).select(
            "query_id", F.explode(f"commonly_searched_queries.{field}").alias("q")).select(
            "query_id", F.lit(kind).alias("query_type"), _clean_text("q.query").alias("related_query"),
            F.col("q.rank").cast("int").alias("rank"), F.col("q.value").cast("string").alias("value"),
            F.coalesce(F.col("q.is_breakout").cast("boolean"), F.lit(False)).alias("is_breakout"))
        related = part if related is None else related.unionByName(part)

    return {"trend_queries": queries, "trend_keywords": keywords, "trend_timeline": timeline,
            "trend_regions": regions, "trend_related_queries": related}
