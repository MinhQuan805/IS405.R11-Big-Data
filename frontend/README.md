# Giao diện web (Next.js 16)

Giao diện cho API `admission_core`. Mọi số liệu (danh mục chương trình, xác suất, phổ điểm, Trends, chỉ số kiểm định)
đều lấy từ API. Giao diện không có dữ liệu tĩnh hay dữ liệu dự phòng: khi API lỗi, lỗi được hiển thị nguyên trạng.

## Chạy

```powershell
# ở thư mục gốc dự án: python -m admission_core serve --port 8000
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000/api/v1"   # mặc định đã là giá trị này
npm run dev
```

Kiểm tra: `npx tsc --noEmit`, `npx eslint src`, `npx next build`.

## Bốn module

| Module | Endpoint | Nội dung |
| --- | --- | --- |
| Thí sinh | `/schools`, `/programs`, `/predict`, `/cdf` | Chọn chương trình, tổ hợp và điểm. Hiển thị phân vị, trung vị và khoảng 80% của R*, xác suất, tầng, cảnh báo khi dùng phổ điểm thay thế. Thanh trượt điểm gọi lại API. Danh sách nguyện vọng đếm theo tầng |
| Giáo viên | `/predict/batch` | Dán danh sách "Họ tên, điểm" để dự báo cả lớp vào một chương trình |
| Google Trends | `/trends/keywords`, `/trends`, `/evaluation` | Tổng tháng 1–6 và log tăng trưởng, kèm đóng góp thực nghiệm của nhóm Trends trong bước chọn đặc trưng |
| Kiểm định | `/evaluation`, `/predict` (mode=backtest) | RMSE theo năm so với mốc lag-1, cổng chất lượng, độ tin cậy xác suất, kiểm toán dữ liệu, tra cứu backtest ngoài mẫu |

Phân tầng chỉ dựa trên xác suất: An toàn ≥ 80%, Cạnh tranh 50–80%, Rủi ro cao < 50%, đúng theo
[docs/problem-specification.md](../docs/problem-specification.md).

Mã nguồn: `src/lib/api.ts` (client có kiểu), `src/components/ui.tsx` (thành phần dùng chung), `src/components/modules/*`.
