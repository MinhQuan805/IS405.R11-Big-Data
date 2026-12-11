"""Giai đoạn dữ liệu của Modeler (Spark): Silver -> Gold."""
import json
import time

from pyspark.sql import functions as F

from admission_core.contracts import TARGET
from admission_core.modeler.features import HISTORY_SCOPE, build_gold, model_scope
from admission_core.modeler.labels import SCOPE_ORDER, build_programs, scope_rows
from admission_core.modeler.score_distribution import build_score_distribution
from admission_core.modeler.trends import trends_yoy
from admission_core.spark import build_spark, to_uri

GOLD_TABLES = ["score_distribution", "exam_population", "cutoff_scope", "programs", "trends_yoy",
               "program_features"]


def run_modeler_data(config) -> dict:
    """Dựng các bảng Gold từ Silver và ghi reports/modeler_audit.json.

    Bảng (lakehouse/gold/): score_distribution (phổ điểm), exam_population (số thí sinh đủ ba môn theo năm, chương
    trình thi, tổ hợp), cutoff_scope (dòng điểm chuẩn hợp lệ kèm scope_reason), programs (nhãn cutoff_rank),
    trends_yoy, program_features (bảng huấn luyện và dự báo).

    Args:
        config: Config.

    Returns:
        dict kiểm toán: số mốc phổ điểm, số cặp thí sinh-tổ hợp theo năm, số dòng theo scope_reason, số chương
        trình-năm có nhãn, số chương trình-năm trong / ngoài phạm vi mô hình theo năm (model_scope), số dòng Gold theo
        năm, thời gian chạy.
    """
    started = time.perf_counter()
    spark = build_spark(config, "admission-modeler")
    gold = lambda name: to_uri(config.lake("gold", name))  # noqa: E731
    try:
        distribution, population = build_score_distribution(spark, config)
        distribution.write.mode("overwrite").parquet(gold("score_distribution"))
        population.write.mode("overwrite").parquet(gold("exam_population"))
        distribution = spark.read.parquet(gold("score_distribution"))
        population = spark.read.parquet(gold("exam_population"))

        rows = scope_rows(spark, config)
        rows.write.mode("overwrite").parquet(gold("cutoff_scope"))
        rows = spark.read.parquet(gold("cutoff_scope"))
        build_programs(rows.filter(F.col("scope_reason").isNull()), distribution) \
            .write.mode("overwrite").parquet(gold("programs"))
        programs = spark.read.parquet(gold("programs"))

        trends_yoy(spark, config).write.mode("overwrite").parquet(gold("trends_yoy"))
        yoy = spark.read.parquet(gold("trends_yoy"))

        build_gold(programs, yoy, distribution, config).write.mode("overwrite").parquet(gold("program_features"))
        features = spark.read.parquet(gold("program_features"))

        reasons = {r["scope_reason"]: r["count"] for r in rows.groupBy("scope_reason").count().collect()}
        history = model_scope(programs, config).groupBy("score_year", "history_scope").count().collect()
        history_scope = {}
        for r in sorted(history, key=lambda r: r.score_year):
            history_scope.setdefault(r.score_year, {"in_scope": 0, **{name: 0 for name in HISTORY_SCOPE}})[
                r.history_scope or "in_scope"] = r["count"]
        by_year = (features.groupBy("score_year").agg(F.count("*").alias("rows"),
                                                      F.sum(F.col(TARGET).isNotNull().cast("int")).alias("labelled"))
                   .orderBy("score_year").collect())
        audit = {
            "score_distribution_knots": distribution.count(),
            "exam_block_pairs_by_year": {r.score_year: r.pairs for r in population.groupBy("score_year")
                                         .agg(F.sum("count").alias("pairs")).orderBy("score_year").collect()},
            "cutoff_rows_valid": sum(reasons.values()),
            "scope_reason": {"in_scope": reasons.get(None, 0),
                             **{name: reasons[name] for name in SCOPE_ORDER if name in reasons}},
            "labelled_program_years": programs.count(),
            "program_years_major_unknown": programs.filter(F.col("major_name").isNull()).count(),
            "model_scope_by_year": history_scope,
            "gold_by_year": {r.score_year: {"rows": r.rows, "labelled": r.labelled} for r in by_year},
            "seconds": round(time.perf_counter() - started, 1),
        }
    finally:
        spark.stop()
    path = config.path("reports") / "modeler_audit.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    return audit
