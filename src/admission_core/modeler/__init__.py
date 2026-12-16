"""Modeler: Silver -> Gold (Spark) và huấn luyện, hiệu chỉnh, đánh giá, phát hành (LightGBM trên driver).

Modeler trả lời "dòng dữ liệu này có thuộc bài toán không" (áp phạm vi), dựng phổ điểm, nhãn cutoff_rank, tín hiệu
Trends và đặc trưng, rồi huấn luyện mô hình phân phối. Định nghĩa theo docs/draft/problem-specification.md mục 5 và 6.
Đây là cài đặt duy nhất; notebook trong scripts-processing/notebooks/ chỉ đọc lakehouse và gọi hàm của gói này.
"""
