# Hướng dẫn cho agent làm việc trên dự án

Dự án: framework ước lượng xác suất trúng tuyển đại học tại Việt Nam trên thang phân vị (Fetcher → Cleaner (Spark) →
Modeler (Spark + LightGBM) → bản phát hành → BE `/api/v1` → FE Next.js). Tài liệu gốc của mọi quy tắc là
[docs/draft/problem-specification.md](docs/draft/problem-specification.md) (gọi tắt là *đặc tả*).

## 1. Quy tắc bắt buộc: mọi thay đổi phải đi kèm thay đổi tài liệu

Một thay đổi chỉ được coi là xong khi **mọi tài liệu mô tả phần bị đổi đã được cập nhật trong cùng lượt làm việc**. Không để
tài liệu "sửa sau". Trước khi kết thúc, rà bảng ở mục 2 và báo cho người dùng danh sách tài liệu đã sửa (hoặc lý do không cần
sửa).

1. **Xác định phạm vi ảnh hưởng.** Với mỗi tệp mã, cấu hình, dữ liệu hay kết quả bị đổi, tìm mọi nơi trong `docs/`, `README.md`
   và báo cáo, slide có nhắc tới nó (tên hàm, tên cột, khóa cấu hình, con số, đường dẫn). Dùng tìm kiếm toàn văn, không đoán.
2. **Cập nhật theo bảng ở mục 2.** Sửa nội dung, con số, bảng, sơ đồ và đường dẫn cho khớp với trạng thái mới.
3. **Ghi lại quyết định.** Thay đổi về phương pháp (đặc trưng, siêu tham số, phạm vi, phân phối, đánh giá, ngưỡng) phải có
   một dòng `D<n>` ở mục 9.1 của đặc tả, kèm căn cứ dữ liệu. Vấn đề phát hiện mà chưa xử lý thì ghi thành điểm nghi vấn `#<n>`
   ở mục 9.2. Mỗi thay đổi đáng kể có một dòng ở mục 10 (*Thay đổi*) của đặc tả, ghi rõ bản (ví dụ 5.3) và so với bản trước.
4. **Đồng bộ ba bản trình bày.** Đặc tả (tiếng Việt, đầy đủ), báo cáo `docs/report/main-report/main.tex` (tiếng Anh, dạng bài
   báo) và slide `docs/report/slide/main.tex` (tiếng Việt) phải nói cùng một điều với cùng con số. Đổi một bản thì đổi cả hai
   bản còn lại.
5. **Đường dẫn phải còn sống.** Khi di chuyển hay đổi tên tệp, sửa mọi liên kết tương đối trỏ tới nó (đặc tả nằm ở
   `docs/draft/`, nên liên kết tới gốc repo bắt đầu bằng `../../`).

## 2. Thay đổi nào → tài liệu nào

| Loại thay đổi | Tài liệu phải cập nhật |
| --- | --- |
| Định nghĩa bài toán, phạm vi, nhãn `cutoff_rank`, công thức xác suất | Đặc tả mục 1, 5.0, 5.2, 5.6; báo cáo mục Problem Definition, Distribution Model; slide phần "Giới thiệu" (Phạm vi), "Phát biểu bài toán", "Xây dựng mô hình" (Mô hình phân phối và xác suất); `docs/draft/statistics-cheatsheet.md` nếu đổi ký hiệu, công thức |
| Fetcher (`scripts-fetching/`), dữ liệu thô `data-raw/` | Đặc tả mục 3; `docs/draft/data-contract.md` mục 1; `docs/draft/side-problem-plan.md` mục 5 nếu liên quan Trends |
| Cleaner (`src/admission_core/cleaner/`), bảng `lakehouse/silver/` | Đặc tả mục 4; `docs/draft/data-contract.md` mục 2; `docs/draft/big-data-pipeline-specification.md` mục 3; số làm sạch trong báo cáo (Cleaning) và slide "Kiến trúc hệ thống" (khung Cleaner) |
| Modeler dữ liệu (`modeler/`, Gold, đặc trưng) | Đặc tả mục 5; `docs/draft/data-contract.md` mục 2; `docs/draft/big-data-pipeline-specification.md` mục 4; báo cáo mục Feature Analysis and Testing (và Phụ lục); slide "Phân tích đặc trưng" |
| Huấn luyện, hiệu chỉnh, đánh giá, bản phát hành | Đặc tả mục 6, 8, 9; `docs/draft/big-data-pipeline-specification.md` mục 5; `docs/draft/data-contract.md` mục 3, 4; báo cáo mục Experiments, Deployed System, Limitations; slide "Xây dựng mô hình" (Kết quả thực nghiệm) |
| BE (`api.py`, `inference.py`, `probability.py`), FE (`frontend/`) | Đặc tả mục 7; `docs/draft/data-contract.md` mục 5 (API); `docs/draft/huong-dan-van-hanh.md` mục 5; báo cáo mục Deployed System |
| Cấu hình `config/pipeline.yaml` | Mọi mục của đặc tả nhắc khóa đó; `docs/draft/huong-dan-van-hanh.md` |
| Lệnh chạy, cài đặt, phụ thuộc (`requirements.txt`, `pyproject.toml`) | `docs/draft/huong-dan-van-hanh.md`; `README.md` mục "Chạy nhanh" và "Hướng dẫn vận hành" (bản chép của tài liệu trên) |
| Thêm, xóa, đổi tên tệp hay thư mục | `docs/draft/cau-truc-du-an.md`; `README.md` mục "Cấu trúc dự án" (bản chép của tài liệu trên) và bảng tài liệu; mọi liên kết tới tệp đó |
| Hạn chế mới, điểm nghi vấn mới | Đặc tả mục 8, 9.2; báo cáo mục Limitations; slide "Kết luận" (Hạn chế); `docs/draft/side-problem-plan.md` nếu có đề xuất xử lý |

## 3. Quy tắc về số liệu

- **Mọi con số lấy từ kết quả chạy thật**: `reports/*.json`, output của notebook trong `scripts-processing/notebooks/`,
  `models/releases/<bản>/metadata.json`, bảng Silver, Gold. Không gõ tay, không ước lượng, không chép từ tài liệu cũ mà không
  kiểm lại.
- Mỗi đoạn có số liệu trong đặc tả có dòng `*Minh chứng:*` kèm liên kết tới tệp kết quả. Số không có trong `reports/` thì tính
  bằng `scripts-processing/verify_spec_numbers.py` (`.venv\Scripts\python.exe scripts-processing\verify_spec_numbers.py
  --with-model`) → `reports/spec_verification.json`; thêm phép tính mới vào script này thay vì tính rời.
- Khi chạy lại pipeline hay notebook làm đổi kết quả, rà lại **mọi** con số trong đặc tả, báo cáo và slide. Số của bản cũ thì
  ghi rõ là *lịch sử*, không xóa im lặng.
- Ví dụ không lấy từ dữ liệu phải ghi rõ là *minh họa* (báo cáo: *illustration*).
- Mọi quyết định phương pháp phải có căn cứ kiểm định ngoài mẫu theo thời gian (năm phát triển 2019–2023). Năm holdout
  2024–2025 chỉ dùng để báo cáo.

## 4. Quy ước cho báo cáo và slide

- **Báo cáo** (`docs/report/main-report/main.tex`): mẫu IEEEtran journal theo `docs/report/sample-report/`; tiếng Anh mức B1–B2
  (câu ngắn, từ thông dụng); dài 6–8 trang (không tính phụ lục; thứ tự cuối bài: Conclusion → Appendix → Acknowledgments → References); tài liệu tham khảo nằm trong `docs/report/main-report/references.bib`, giống hệt `docs/report/slide/references.bib` (chủ dự án chọn nguồn; không tự thêm; sửa một bản thì chép sang bản kia, `test/test_docs_sync.py` kiểm tra). Biên dịch:
  `latexmk -xelatex main.tex` (cần XeLaTeX cho tên tiếng Việt). Kiểm tra số trang và cảnh báo `Overfull` sau mỗi lần sửa.
- **Slide** (`docs/report/slide/main.tex`): Beamer, tiếng Việt, biên dịch bằng XeLaTeX. 7 phần: Giới thiệu, Phát biểu bài toán,
  Kiến trúc hệ thống, Phân tích đặc trưng, Xây dựng mô hình, Kết luận, Tài liệu tham khảo. Slide không
  `\cite` trong nội dung; phần cuối liệt kê toàn bộ `docs/report/slide/references.bib` (`\nocite{*}`), giống hệt tệp của báo cáo.
- Nút Build của LaTeX Workshop dùng recipe `latexmk (xelatex)` khai báo trong `.vscode/settings.json`; không đổi về
  pdflatex vì `fontspec` cần XeLaTeX.
- Tệp trung gian khi biên dịch (`*.aux`, `*.log`, `*.xdv`…) không phải tài liệu; để chúng ở thư mục tạm, còn PDF nằm cạnh
  `main.tex`: `latexmk -xelatex -outdir=. -auxdir=<repo>/.latex-build/<thư mục tương đối>` (nút Build làm đúng như vậy).

## 5. Quy tắc làm việc khác

- **Không commit, không push** trừ khi người dùng yêu cầu rõ.
- Chủ dự án muốn agent tự chọn phương pháp và ghi quyết định vào đặc tả (mục 9.1) để rà soát sau; không dừng lại hỏi về lựa
  chọn phương pháp.
- Chỉ có một cài đặt xử lý dữ liệu trên Spark; không thêm backend thay thế hay lớp chuyển đổi.
- Không sửa tệp kết quả trong `reports/`, `lakehouse/`, `models/releases/` bằng tay; chỉ sinh lại bằng pipeline hay notebook.
