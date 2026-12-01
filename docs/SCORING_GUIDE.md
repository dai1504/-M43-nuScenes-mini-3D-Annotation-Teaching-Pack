# Chấm bài cuboid 3D

## Định dạng bài nộp

Mỗi frame là một JSON có tên `<sample_token>.json` trong thư mục `submission/`. File
dùng cùng schema với teacher label nhưng sinh viên chỉ cần các trường:

```json
{
  "sample_token": "...",
  "boxes": [
    {
      "teaching_class": "car",
      "center_xyz_m": [10.0, 2.0, 0.8],
      "size_wlh_m": [1.8, 4.2, 1.6],
      "yaw_rad": 0.15
    }
  ]
}
```

## Chạy scorer

```bash
m43-pack score \
  --teacher-dir pack/teacher \
  --submission-dir submission \
  --center-threshold-m 2.0 > scoring-report.json
```

Scorer ghép tham lam các hộp cùng lớp theo khoảng cách tâm, với mỗi GT và prediction
chỉ được dùng một lần. Kết quả gồm precision, recall, center MAE, size MAE và yaw MAE.

Đây là baseline phục vụ bài học, không thay thế đánh giá 3D IoU và review trực quan.
Một box sai lớp được tính thành một false positive và một false negative. Frame không có
file bài nộp được tính là thiếu toàn bộ box.

