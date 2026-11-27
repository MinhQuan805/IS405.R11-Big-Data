"""Cleaner cho điểm thi từng thí sinh (hai nguồn CT2006 và CT2018) -> silver/exam_scores."""
from functools import reduce

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

# Mọi môn thi xuất hiện ở ít nhất một nguồn. Môn không có ở một nguồn được để null.
SUBJECT_COLUMNS = ["Toan", "NguVan", "NgoaiNgu", "VatLy", "HoaHoc", "SinhHoc", "LichSu", "DiaLy",
                   "GDCD", "KinhTePhapLuat", "TinHoc", "CongNgheCongNghiep", "CongNgheNongNghiep"]
# exam_area_code: mã tỉnh nơi dự thi; riêng năm 2016 là mã trường đại học chủ trì cụm thi (ví dụ "BKA").
EXAM_COLUMNS = ["score_year", "exam_round", "program", "exam_area_code", "foreign_language_code"] + SUBJECT_COLUMNS


def _read_source(spark: SparkSession, path: str, program: str) -> DataFrame:
    """Đọc một nguồn điểm thi và đưa về schema chung.

    Args:
        spark: SparkSession.
        path: đường dẫn Parquet của nguồn.
        program: "CT2006" hoặc "CT2018".

    Returns:
        DataFrame theo EXAM_COLUMNS. exam_round là nhãn đợt gốc (cột Nam, ví dụ "20-2"); score_year là
        2000 cộng hai ký tự đầu của nhãn đợt. Môn không có trong nguồn là null.
    """
    frame = spark.read.parquet(path)
    exam_round = F.col("Nam").cast("string")
    subjects = [(F.col(c) if c in frame.columns else F.lit(None)).cast("double").alias(c) for c in SUBJECT_COLUMNS]
    return frame.select(
        (F.lit(2000) + F.substring(exam_round, 1, 2).cast("int")).alias("score_year"),
        exam_round.alias("exam_round"),
        F.lit(program).alias("program"),
        F.trim(F.col("Tinh").cast("string")).alias("exam_area_code"),
        F.nullif(F.trim(F.col("MaMonNgoaiNgu")), F.lit("")).alias("foreign_language_code"),
        *subjects)


def clean_exam_scores(spark: SparkSession, config) -> tuple[DataFrame, dict]:
    """Làm sạch điểm thi từng thí sinh của hai nguồn và gộp thành một bảng.

    Quy tắc, theo thứ tự:
        1. Loại các đợt thi trong cleaner.exam_scores.excluded_exam_rounds (đợt trùng hoàn toàn với đợt chính).
        2. Điểm môn ngoài cleaner.exam_scores.subject_range được coi là khuyết (null).
        3. Loại thí sinh không có điểm môn nào.

    Args:
        spark: SparkSession.
        config: Config. Dùng paths.raw_score_distribution_ct2006, paths.raw_score_distribution_ct2018 và
            mục cleaner.exam_scores.

    Returns:
        (scores, audit):
            scores: DataFrame theo EXAM_COLUMNS, mỗi dòng một thí sinh (bảng silver/exam_scores).
            audit: dict số dòng đọc vào, số dòng loại theo từng quy tắc, số điểm môn bị đặt null.
    """
    settings = config["cleaner"]["exam_scores"]
    low, high = (float(v) for v in settings["subject_range"])
    excluded = [str(r) for r in settings["excluded_exam_rounds"]]
    raw = reduce(DataFrame.unionByName, [
        _read_source(spark, str(config.path("raw_score_distribution_ct2006")), "CT2006"),
        _read_source(spark, str(config.path("raw_score_distribution_ct2018")), "CT2018")])

    kept = raw.filter(~F.col("exam_round").isin(excluded))
    valid = {c: F.coalesce(F.col(c).between(low, high), F.lit(False)) for c in SUBJECT_COLUMNS}
    any_valid = reduce(lambda a, b: a | b, valid.values())
    stats = kept.agg(*[F.sum((F.col(c).isNotNull() & ~valid[c]).cast("int")).alias(c) for c in SUBJECT_COLUMNS],
                     F.sum((~any_valid).cast("int")).alias("no_subject")).first()
    scores = (kept.filter(any_valid)
              .select(*[c for c in EXAM_COLUMNS if c not in SUBJECT_COLUMNS],
                      *[F.when(valid[c], F.col(c)).alias(c) for c in SUBJECT_COLUMNS]))

    by_round = {r["exam_round"]: r["count"] for r in raw.groupBy("exam_round").count().collect()}
    audit = {
        "rows_read": sum(by_round.values()),
        "rows_by_exam_round": dict(sorted(by_round.items())),
        "excluded_exam_rounds": {r: by_round.get(r, 0) for r in excluded},
        "subject_scores_out_of_range_set_null": {c: int(stats[c] or 0) for c in SUBJECT_COLUMNS if stats[c]},
        "candidates_without_any_subject": int(stats["no_subject"] or 0),
    }
    return scores, audit
