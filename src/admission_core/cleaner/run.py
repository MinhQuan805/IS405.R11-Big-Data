"""Điều phối Cleaner: data-raw/ -> lakehouse/silver/ và báo cáo reports/clean_audit.json."""
import json
import time

from pyspark.sql import functions as F

from admission_core.cleaner.admissions import CLEAN_ISSUE_ORDER, clean_cutoff_scores, clean_majors, clean_score_blocks
from admission_core.cleaner.exam_scores import clean_exam_scores
from admission_core.cleaner.trends import clean_trends
from admission_core.spark import build_spark, to_uri

SILVER_TABLES = ["exam_scores", "cutoff_scores", "majors", "score_blocks", "trend_queries", "trend_keywords",
                 "trend_timeline", "trend_regions", "trend_related_queries"]


def _counts(frame, column) -> dict:
    """Đếm số dòng theo giá trị của một cột; null được ghi là "null".

    Args:
        frame: DataFrame.
        column: tên cột cần đếm.

    Returns:
        dict giá trị -> số dòng, sắp theo giá trị.
    """
    rows = frame.groupBy(column).count().collect()
    return dict(sorted(((str(r[column]) if r[column] is not None else "null"), r["count"]) for r in rows))


def run_cleaner(config) -> dict:
    """Chạy Cleaner: làm sạch mọi nguồn thô và ghi các bảng Silver trong SILVER_TABLES.

    Args:
        config: Config.

    Returns:
        dict kiểm toán (nội dung reports/clean_audit.json): số dòng mỗi bảng Silver, số dòng loại hoặc
        đánh dấu theo từng quy tắc, cách phân giải ngành, thời gian chạy.
    """
    started = time.perf_counter()
    spark = build_spark(config, "admission-cleaner")
    tables, audit = {}, {}
    try:
        def write(name, frame):
            frame.write.mode("overwrite").parquet(to_uri(config.lake("silver", name)))
            tables[name] = spark.read.parquet(to_uri(config.lake("silver", name)))

        scores, audit["exam_scores"] = clean_exam_scores(spark, config)
        write("exam_scores", scores)

        write("majors", clean_majors(spark, config))
        write("score_blocks", clean_score_blocks(spark, config))
        cutoffs, audit["cutoff_scores"] = clean_cutoff_scores(spark, config, tables["majors"], tables["score_blocks"])
        write("cutoff_scores", cutoffs)

        for name, frame in clean_trends(spark, config).items():
            write(name, frame)

        cut = tables["cutoff_scores"]
        valid = cut.filter(F.col("clean_issue").isNull())
        issues = _counts(cut, "clean_issue")
        audit["cutoff_scores"].update({
            "clean_issue": {name: issues.get(name, 0) for name in CLEAN_ISSUE_ORDER} | {"valid": issues.get("null", 0)},
            "valid_by_admission_method": _counts(valid, "score_admission_name"),
            "valid_weighted_subject": valid.filter("weighted_subject").count(),
            "valid_major_mapping_method": _counts(valid, "major_mapping_method"),
        })
        audit["exam_scores"]["rows_written_by_year_program"] = {
            f"{r.score_year}/{r.program}": r["count"]
            for r in tables["exam_scores"].groupBy("score_year", "program").count().orderBy("score_year", "program").collect()}
        audit["trend_keywords"] = {"by_type": _counts(tables["trend_keywords"], "keyword_type"),
                                   "topic_is_school_by_type": _counts(
                                       tables["trend_keywords"].filter("topic_is_school"), "keyword_type")}
        audit["rows"] = {name: frame.count() for name, frame in tables.items()}
        audit["seconds"] = round(time.perf_counter() - started, 1)
    finally:
        spark.stop()
    path = config.path("reports") / "clean_audit.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return audit
