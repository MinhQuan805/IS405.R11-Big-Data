"""Kiểm thử các phép biến đổi Spark của Modeler trên dữ liệu nhỏ có đáp án tính tay."""
import numpy as np
import pandas as pd
import pytest
from pyspark.sql import functions as F

from admission_core.modeler.features import CANDIDATE_FEATURES, build_gold
from admission_core.modeler.labels import build_programs, scope_rows
from admission_core.modeler.score_distribution import rank_lookup, summarize
from admission_core.modeler.trends import trends_yoy
from conftest import FakeConfig

pytestmark = pytest.mark.spark


def test_rank_ge_is_share_at_or_above_score(spark):
    rng = np.random.default_rng(0)
    scores = np.round(rng.choice(np.arange(0, 30.25, 0.25), 5000), 2)
    frame = spark.createDataFrame(pd.DataFrame({"score_year": 2024, "block": "A00", "score_value": scores}))
    cdf = summarize(frame)
    # 18.250000000000004 là sai số dấu phẩy động của 18.25 và phải tra như 18.25.
    queries = [0.0, 12.3, 18.25, 18.250000000000004, 18.26, 29.99, 30.0]
    ask = spark.createDataFrame([(i, 2024, "A00", q) for i, q in enumerate(queries)],
                                "query_id long, score_year int, block string, score_value double")
    got = {r.query_id: r.rank_ge for r in rank_lookup(ask, cdf).collect()}
    ordered = np.sort(scores)
    for i, q in enumerate(queries):
        expected = 1 - np.searchsorted(ordered, round(q, 9), side="left") / len(ordered)
        assert got[i] == pytest.approx(expected, abs=1e-12)
    assert got[2] == got[3]
    pdf = cdf.toPandas()
    assert pdf.cdf_le.max() == pytest.approx(1.0) and pdf.rank_ge.max() == pytest.approx(1.0)
    assert (pdf.sort_values("score_value").cdf_le.diff().dropna() > 0).all()


def _config(tmp_path, **extra):
    raw = {"paths": {"lakehouse": "lake"},
           "scope": {"first_year": 2016, "last_year": 2018, "forecast_year": 2019, "first_training_year": 2017},
           "trends": {"window_start_month": 1, "window_end_month": 6, "smoothing": 0.0}}
    raw.update(extra)
    return FakeConfig(raw, tmp_path)


def test_trend_yoy_is_invariant_to_series_scale(spark, tmp_path):
    config = _config(tmp_path)
    timeline = pd.DataFrame([(query, year, month, value * scale)
                             for query, scale in (("q1", 1.0), ("q2", 0.37))
                             for year, value in ((2023, 10.0), (2024, 15.0)) for month in range(1, 13)],
                            columns=["query_id", "year", "month", "interest"])
    keywords = pd.DataFrame({"query_id": ["q1", "q2"], "keyword": ["A", "B"], "keyword_type": ["school", "school"],
                             "topic_is_school": [True, True]})
    spark.createDataFrame(timeline).write.parquet(str(config.lake("silver", "trend_timeline")))
    spark.createDataFrame(keywords).write.parquet(str(config.lake("silver", "trend_keywords")))
    rows = {r.keyword: r for r in trends_yoy(spark, config).filter("year = 2024").collect()}
    assert rows["A"].window_sum == pytest.approx(90.0)
    assert rows["A"].yoy == pytest.approx(np.log(1.5)) and rows["B"].yoy == pytest.approx(rows["A"].yoy)


def test_scope_and_label_average_rank_over_row_block_pairs(spark, tmp_path):
    config = _config(tmp_path)
    base = {"school_id": "S1", "school_name": "Trường 1", "school_type": "Đại học", "province_name": "Hà Nội",
            "score_code": "P1", "score_name": "Prog", "score_admission_name": "Điểm thi THPT", "score_year": 2018,
            "weighted_subject": False, "major_name": "Ngành", "major_group_name": "Nhóm"}
    rows = pd.DataFrame([
        {**base, "row_id": 1, "score_mark": 20.0, "blocks_listed": ["A00", "D01", "C03"]},
        {**base, "row_id": 2, "score_mark": 24.0, "blocks_listed": ["A00"]},
        {**base, "row_id": 3, "score_mark": 20.0, "blocks_listed": ["A00"], "score_admission_name": "Học bạ"},
        {**base, "row_id": 4, "score_mark": 20.0, "blocks_listed": ["C03"], "score_code": "P2"},
        {**base, "row_id": 5, "score_mark": 35.0, "blocks_listed": ["A00"], "score_code": "P3"},
        {**base, "row_id": 6, "score_mark": 20.0, "blocks_listed": ["A00"], "score_year": 2019},
        {**base, "row_id": 7, "score_mark": 22.0, "blocks_listed": ["A00"], "score_code": "P4", "weighted_subject": True},
    ])
    (spark.createDataFrame(rows).withColumn("clean_issue", F.lit(None).cast("string"))
     .write.parquet(str(config.lake("silver", "cutoff_scores"))))
    scoped = scope_rows(spark, config).toPandas().set_index("row_id")
    assert scoped.scope_reason.to_dict() == {1: None, 2: None, 3: "other_admission_method", 4: "no_supported_block",
                                              5: "cutoff_outside_0_30", 6: "forecast_year", 7: None}
    # Dòng có môn hệ số chỉ bị loại khi cấu hình bật modeler.exclude_weighted_subject.
    excluded = scope_rows(spark, _config(tmp_path, modeler={"exclude_weighted_subject": True})).toPandas()
    assert excluded.set_index("row_id").scope_reason.to_dict()[7] == "weighted_subject"
    assert list(scoped.loc[1, "blocks"]) == ["A00", "D01"]

    exam = pd.DataFrame([(2018, b, s) for b in ("A00", "D01") for s in (16.0, 20.0, 24.0, 28.0)],
                        columns=["score_year", "block", "score_value"])
    cdf = summarize(spark.createDataFrame(exam))
    sdf = spark.createDataFrame(rows.loc[rows.row_id.isin([1, 2])].assign(blocks=[["A00", "D01"], ["A00"]]))
    program = build_programs(sdf, cdf).toPandas().iloc[0]
    # Ba cặp: (20, A00) -> 3/4, (20, D01) -> 3/4, (24, A00) -> 2/4. Điểm đúng bằng mức điểm chuẩn được tính là đỗ.
    assert program.cutoff_rank == pytest.approx((0.75 + 0.75 + 0.5) / 3)
    assert program.cutoff_mean == pytest.approx(22.0) and program.cutoff_rows == 2
    assert list(program.blocks) == ["A00", "D01"] and program.num_blocks_listed == 3


def _programs(spark):
    data = []
    for year, values in {2016: (0.10, 0.50), 2017: (0.12, 0.55), 2018: (0.11, 0.60)}.items():
        data.append(("S1", "School", "P1", "Prog 1", year, "Hà Nội", values[0], 25.0, 1, ["A00"], 1, 1, 0,
                     "Major A", "Group"))
        data.append(("S1", "School", "P2", "Prog 2", year, "Hà Nội", values[1], 18.0, 1, ["A00", "D01"], 2, 2, 0,
                     "Major B", "Group"))
    data.append(("S1", "School", "P3", "Prog 3", 2018, "Hà Nội", 0.30, 21.0, 1, ["A00"], 1, 1, 0, "Major A", "Group"))
    schema = ("school_id string, school_name string, score_code string, program_name string, score_year int, "
              "province_name string, cutoff_rank double, cutoff_mean double, cutoff_rows long, blocks array<string>, "
              "num_blocks int, num_blocks_listed int, weighted_subject int, major_name string, major_group_name string")
    return spark.createDataFrame(data, schema)


def test_gold_uses_only_previous_years_and_cold_start(spark, tmp_path):
    config = _config(tmp_path)
    empty_trends = spark.createDataFrame([], "keyword_type string, keyword string, year int, topic_is_school boolean, "
                                             "window_sum double, previous_sum double, yoy double")
    # Phổ điểm 4 thí sinh mỗi (năm, tổ hợp): 16, 20, 24, 28
    exam = pd.DataFrame([(y, b, s) for y in (2016, 2017, 2018) for b in ("A00", "D01") for s in (16.0, 20.0, 24.0, 28.0)],
                        columns=["score_year", "block", "score_value"])
    cdf = summarize(spark.createDataFrame(exam))
    gold = build_gold(_programs(spark), empty_trends, cdf, config).toPandas().set_index(["score_code", "score_year"])
    assert set(CANDIDATE_FEATURES) <= set(gold.columns)
    # năm 2018 của P1: trễ 1 = cutoff_rank 2017, trung bình trường năm 2017 = (0.12 + 0.55) / 2
    row = gold.loc[("P1", 2018)]
    assert row.prog_lag1 == pytest.approx(0.12) and row.prog_lag2 == pytest.approx(0.10)
    assert row.school_mean_lag1 == pytest.approx((0.12 + 0.55) / 2)
    assert row.school_change_lag12 == pytest.approx((0.12 + 0.55) / 2 - (0.10 + 0.50) / 2)
    assert row.prog_std_lag13 == pytest.approx(np.std([0.12, 0.10], ddof=1))
    assert row.prog_history_years == 2 and row.school_major_city == 1
    # P3 mới mở năm 2018: tiên nghiệm 0.5 * trường + 0.5 * ngành (Major A năm 2017 chỉ có P1 = 0.12)
    new = gold.loc[("P3", 2018)]
    assert new.is_new_program == 1 and new.prog_history_years == 0
    assert new.prog_prior == pytest.approx(0.5 * (0.12 + 0.55) / 2 + 0.5 * 0.12)
    # dòng dự báo 2019 lấy nhãn 2018 làm trễ 1, không có nhãn
    future = gold.loc[("P3", 2019)]
    assert np.isnan(future.cutoff_rank) and future.prog_lag1 == pytest.approx(0.30)
    assert future.offering_carried_forward == 1
    # score_prior của P1 năm 2018: điểm chuẩn 2017 = 25 trên phổ điểm 2018 -> #{S >= 25} / 4 = 1/4;
    # mật độ quanh 25: rank(24.5) - rank(25.5) = 1/4 - 1/4 = 0
    assert row.cutoff_lag1 == pytest.approx(25.0) and row.score_prior == pytest.approx(0.25)
    assert row.score_density_at_prior == pytest.approx(0.0) and row.cutoff_floor_lag1 == 0
    assert row.score_prior_delta == pytest.approx(0.25 - 0.12)
    # P2 xét A00 và D01, điểm chuẩn 2017 = 18 -> 3/4 cho cả hai tổ hợp; 18 là ngưỡng sàn
    p2 = gold.loc[("P2", 2018)]
    assert p2.score_prior == pytest.approx(0.75) and p2.cutoff_floor_lag1 == 1
    assert p2.block_science_share == pytest.approx(0.5) and p2.block_population_ratio == pytest.approx(0.0)
    # năm dự báo 2019 chưa có phổ điểm: dùng phổ điểm 2018 và gắn cờ
    assert future.score_prior_proxy_cdf == 1 and row.score_prior_proxy_cdf == 0
    # năm 2016 chỉ là nguồn trễ, không thành dòng huấn luyện
    assert 2016 not in gold.index.get_level_values("score_year")
