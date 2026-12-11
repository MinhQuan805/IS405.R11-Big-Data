"""Kiểm thử các quy tắc của Cleaner trên dữ liệu thô dựng tay."""
import json

import pandas as pd
import pytest

from admission_core.cleaner.admissions import clean_cutoff_scores, clean_majors, normalize_subject
from admission_core.cleaner.exam_scores import clean_exam_scores
from admission_core.cleaner.text import repair_mojibake, resolve_major
from admission_core.cleaner.trends import clean_trends
from conftest import FakeConfig

BROKEN = "�"


def _config(tmp_path):
    raw = {
        "paths": {"raw_score_distribution_ct2006": "ct2006.parquet", "raw_score_distribution_ct2018": "ct2018.parquet",
                  "raw_cutoff_scores": "cutoffs.parquet", "raw_majors": "majors.parquet", "raw_trends": "trends.json"},
        "cleaner": {"exam_scores": {"excluded_exam_rounds": ["20-2"], "subject_range": [0, 10]},
                    "cutoff_scores": {"valid_years": [2010, 2026],
                                      "weighted_subject_keywords": ["thang diem 40", "he so 2", "nhan 2"]}},
    }
    return FakeConfig(raw, tmp_path)


def test_repair_mojibake_only_fixes_unique_matches():
    values = {"Điểm thi THPT", "Điểm học bạ", f"Đi{BROKEN * 3}m thi THPT", f"{BROKEN * 2}iểm thi THPT", f"Điểm {BROKEN}"}
    fixes = repair_mojibake(values)
    assert fixes == {f"Đi{BROKEN * 3}m thi THPT": "Điểm thi THPT", f"{BROKEN * 2}iểm thi THPT": "Điểm thi THPT"}


def test_normalize_subject_and_resolve_major():
    assert normalize_subject("hoá") == "Hóa học"
    assert normalize_subject("tiếng anh") == "Tiếng Anh"
    assert normalize_subject("Lý / hoá") == "Vật lí/Hóa học"
    assert resolve_major("Kinh tế đầu tư (CLC)", [("Kinh tế", "G"), ("Kinh tế đầu tư", "G")])[2] == "exact_title"
    assert resolve_major("Bất kỳ", [])[2] == "code_not_in_catalog"


@pytest.mark.spark
def test_clean_exam_scores_rules(spark, tmp_path):
    pd.DataFrame({"Nam": ["20", "20-2", "21-2", "19"], "Tinh": ["1", "1", "BKA", "2"],
                  "MaMonNgoaiNgu": ["N1", "", None, "N1"], "Toan": [8.0, 8.0, 11.0, None],
                  "NguVan": [7.0, 7.0, 6.0, None], "GDCD": [9.0, 9.0, None, None]}).to_parquet(tmp_path / "ct2006.parquet")
    pd.DataFrame({"Nam": [25], "Tinh": [1], "MaMonNgoaiNgu": ["N1"], "Toan": [6.0], "NguVan": [5.0],
                  "TinHoc": [7.5]}).to_parquet(tmp_path / "ct2018.parquet")
    scores, audit = clean_exam_scores(spark, _config(tmp_path))
    rows = scores.orderBy("score_year").toPandas()
    assert rows.exam_round.tolist() == ["20", "21-2", "25"]           # bỏ đợt 20-2 và thí sinh không có điểm môn
    assert rows.score_year.tolist() == [2020, 2021, 2025]
    assert pd.isna(rows.Toan[1]) and rows.NguVan[1] == 6.0             # điểm 11 ngoài [0, 10] thành null
    assert rows.exam_area_code.tolist() == ["1", "BKA", "1"]
    assert pd.isna(rows.GDCD[2]) and rows.TinHoc[2] == 7.5             # môn không có ở một nguồn để null
    assert audit["excluded_exam_rounds"] == {"20-2": 1}
    assert audit["subject_scores_out_of_range_set_null"] == {"Toan": 1}
    assert audit["candidates_without_any_subject"] == 1


@pytest.mark.spark
def test_clean_cutoff_scores_rules(spark, tmp_path):
    base = {"school_id": "AAA", "school_name": "Trường A", "school_type": "Đại học", "school_short_name": "",
            "province_id": 1, "province_name": "Hà Nội", "score_code": "7340101", "score_name": "Quản trị\nkinh doanh",
            "score_blocks": "A00, D01", "score_mark": 24.0, "score_year": 2024.0, "score_introtext": "",
            "score_formula": "", "score_is_converted_score": 0.0, "score_admission_name": "Điểm thi THPT"}
    rows = [
        base,                                                               # hợp lệ
        {**base, "score_blocks": "D01;A00"},                                # trùng dòng đầu (cùng tập tổ hợp)
        {**base, "score_year": 0.0},                                        # năm không hợp lệ
        {**base, "score_mark": 0.0, "score_year": 2023.0},                  # điểm 0
        {**base, "score_code": "", "score_year": 2022.0},                   # thiếu mã chương trình
        {**base, "score_code": "9999999", "score_year": 2021.0, "score_introtext": "Môn Toán nhân hệ số 2",
         "score_admission_name": f"Đi{BROKEN * 3}m thi THPT"},              # mã ngoài danh mục, có môn hệ số
        {**base, "score_year": 2026.0, "score_mark": 25.5},                 # năm 2026 hợp lệ
        {**base, "score_year": 2020.0, "score_blocks": "A 00; COO, XO1"},  # khoảng trắng trong mã, lỗi gõ O thay 0
    ]
    pd.DataFrame(rows).to_parquet(tmp_path / "cutoffs.parquet")
    pd.DataFrame({"major_group_id": [1], "major_group_name": ["Kinh doanh"], "major_id": [1],
                  "major_name": ["Quản trị kinh doanh"], "major_description": [""],
                  "score_codes": ["7340101; 7340101_CLC"]}).to_parquet(tmp_path / "majors.parquet")
    config = _config(tmp_path)
    majors = clean_majors(spark, config)
    assert majors.first().score_codes == ["7340101", "7340101_CLC"]
    blocks = spark.createDataFrame([("A00", []), ("D01", []), ("C00", [])], "code string, subjects array<string>")
    cutoffs, audit = clean_cutoff_scores(spark, config, majors, blocks)
    out = cutoffs.orderBy("row_id").toPandas()
    assert out.clean_issue.tolist() == [None, "duplicate_row", "invalid_year", "non_positive_mark",
                                        "missing_required_field", None, None, None]
    assert list(out.blocks_listed[7]) == ["A00", "C00", "XO1"]           # XO1 sửa thành X01 không có trong danh mục
    assert out.score_name[0] == "Quản trị kinh doanh" and list(out.blocks_listed[0]) == ["A00", "D01"]
    assert out.major_mapping_method[0] == "unique_code" and out.major_name[0] == "Quản trị kinh doanh"
    assert out.major_mapping_method[5] == "code_not_in_catalog"         # vẫn giữ để gắn nhãn
    assert out.weighted_subject.tolist() == [False, False, False, False, False, True, False, False]
    assert out.score_admission_name[5] == "Điểm thi THPT"
    assert pd.isna(out.major_name[1])                                     # dòng không hợp lệ không mang ngành
    assert list(audit["admission_method_repairs"].values()) == ["Điểm thi THPT"]


@pytest.mark.spark
def test_clean_trends_tables(spark, tmp_path):
    record = {
        "query_id": "q1", "query": "  Đại  học A ", "query_kind": "topic_mid", "mid": "/m/1", "title": "ĐH A",
        "type": "Trường đại học ở Hà Nội", "selection_score": 1.0, "geo": "VN", "date_range": "all",
        "status": "success", "keywords": ["ĐH A"], "keyword_types": ["school"],
        "keyword_metadata": [{"keyword": "Đại học  A", "keyword_type": "school", "selected_mid": "/m/1",
                              "selected_title": "ĐH A", "selected_type": "Trường đại học ở Hà Nội",
                              "relevance_score": 0.9, "selection_reason": "best_relevant_topic", "candidate_count": 3}],
        # max_interest dạng số thực như trends.json thật (100.0); request_terms là lô truy vấn gửi cùng một yêu cầu.
        "interest_over_time": {"nonzero_points": 2, "average_interest": 50.0, "max_interest": 100.0,
                               "request_terms": ["/m/1", "/m/2"],
                               "timeline": [{"date": "2024-01-01T00:00:00", "value": 40},
                                            {"date": "2024-02-01T00:00:00", "value": 100}]},
        "interest_by_region": {"regions": [{"region": "Hà Nội", "value": 100, "rank": 1}]},
        "commonly_searched_queries": {"top_queries": [{"rank": 1, "query": "đh a", "value": 100, "is_breakout": False}],
                                      "rising_queries": []},
    }
    other = {**record, "query_id": "q2", "keyword_metadata": [], "keywords": ["Kế toán"], "keyword_types": ["major"],
             "type": "Chủ đề", "interest_by_region": None, "commonly_searched_queries": None}
    (tmp_path / "trends.json").write_text(json.dumps([record, other], ensure_ascii=False), encoding="utf-8")
    tables = clean_trends(spark, _config(tmp_path))
    keywords = tables["trend_keywords"].orderBy("query_id").toPandas()
    assert keywords.keyword.tolist() == ["Đại học A", "Kế toán"]          # gộp khoảng trắng, dùng keywords khi thiếu metadata
    assert keywords.selection_reason.tolist() == ["best_relevant_topic", "default"]
    assert keywords.topic_is_school.tolist() == [True, False]
    timeline = tables["trend_timeline"].orderBy("query_id", "date").toPandas()
    assert timeline[timeline.query_id == "q1"][["year", "month", "interest"]].values.tolist() == [[2024, 1, 40], [2024, 2, 100]]
    assert tables["trend_regions"].count() == 1 and tables["trend_related_queries"].count() == 1
    first = tables["trend_queries"].orderBy("query_id").first()
    assert first.query == "Đại học A" and first.max_interest == 100.0 and list(first.request_terms) == ["/m/1", "/m/2"]
