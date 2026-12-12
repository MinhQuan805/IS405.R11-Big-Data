# Video tự học: Từ phổ điểm đến xác suất trúng tuyển

Video Remotion (React) dài khoảng 22,5 phút, 13 chương, giải thích đồ án dự báo điểm chuẩn bằng phân vị.

## Chạy

Cần Node.js 18 trở lên.

```bash
npm install
npm run dev        # mở Remotion Studio ở http://localhost:3000 để xem và tua
npm run render     # xuất out/video.mp4 (1080p, mất khá lâu)
npm run render:draft   # bản nháp 720p, nhanh hơn
```

Thêm `--concurrency=8` (hoặc bằng số nhân CPU) vào lệnh render để chạy nhanh hơn.

## Cấu trúc

- `src/video/index.tsx`: ghép 13 chương, mỗi chương một file audio.
- `src/video/scenes/`: 46 cảnh, mỗi cảnh hẹn giờ theo từng câu thoại (`cue(i)`).
- `src/video/Frame.tsx`: khung chung (tiêu đề chương, phụ đề, thẻ thuật ngữ).
- `src/video/glossary.ts`: nội dung các thẻ thuật ngữ toán.
- `data/timing.json`: thời điểm bắt đầu và kết thúc của từng câu thoại.
- `data/video-data.json`: số liệu lấy từ báo cáo của đồ án.
- `public/long/2026-12-12/audio/`: giọng đọc TTS (VieNeu, giọng "Hải Đăng").
- `script.json`, `tools/`: lời thoại và script Python đã dùng để tạo giọng đọc và trích số liệu (không cần để xem video).

Hình phân phối điểm được đánh dấu "mô phỏng" là minh họa, không phải dữ liệu thật.
