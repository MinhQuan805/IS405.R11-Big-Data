"""Modeler: Silver -> Gold (Spark) và huấn luyện, hiệu chỉnh, đánh giá, phát hành (LightGBM trên driver).

Modeler trả lời "dòng dữ liệu này có thuộc bài toán không" (áp phạm vi), dựng phổ điểm, nhãn cutoff_rank, tín hiệu
Trends và đặc trưng, rồi huấn luyện mô hình phân phối. Định nghĩa theo docs/problem-specification.md mục 5 và 6;
bản tham chiếu pandas/duckdb ở scripts-processing/notebooks/prototype.py.
"""
