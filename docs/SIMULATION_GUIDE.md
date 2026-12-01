# Giả lập năm job annotation

Lệnh giả lập tạo bài nộp cho đủ 80 frame mà không thay đổi task CVAT sinh viên:

```bash
m43-pack simulate \
  --teacher-dir pack/teacher \
  --assignments artifacts/m43-student-cvat-assignments.csv \
  --output-dir artifacts/simulation \
  --seed 43
```

Mỗi TV có profile lỗi khác nhau gồm tỷ lệ bỏ sót, sai lớp và độ lệch tâm, kích thước,
yaw. Seed cố định giúp báo cáo tái lập được. Đây là dữ liệu giả lập để demo scorer, không
được trình bày như kết quả annotation thật của thành viên.

Đầu ra:

- `submission/*.json`: 80 file nhãn giả lập;
- `simulation-report.json`: kết quả đầy đủ theo frame và thành viên;
- `member-summary.csv`: bảng ngắn dùng cho báo cáo/slide.

