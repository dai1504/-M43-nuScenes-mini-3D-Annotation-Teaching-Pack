# Hướng dẫn sử dụng hệ thống M43

## 1. Mục đích

Hệ thống M43 chuyển dữ liệu nuScenes thành bài thực hành gán nhãn cuboid 3D trên CVAT. Một lần chạy tạo riêng dữ liệu cho sinh viên, ground truth cho giảng viên, cấu hình nhãn, phân công công việc và báo cáo kiểm tra.

## 2. Chuẩn bị

### Dịch vụ cần chạy

- Web app M43: `http://localhost:8501`
- CVAT cục bộ: `http://localhost:8080`
- Task mẫu đã kiểm chứng: `http://localhost:8080/tasks/33/jobs/33`

### Cấu trúc dữ liệu

```text
data/nuscenes/
├── samples/
│   ├── LIDAR_TOP/
│   ├── CAM_FRONT/
│   ├── CAM_FRONT_LEFT/
│   ├── CAM_FRONT_RIGHT/
│   ├── CAM_BACK/
│   ├── CAM_BACK_LEFT/
│   └── CAM_BACK_RIGHT/
├── v1.0-mini/
└── v1.0-trainval/
```

Metadata, LiDAR và camera phải nằm chung dưới `data/nuscenes`. Trainval có thể tải từng part; web app chỉ cho chọn các scene đã đủ LiDAR cục bộ.

## 3. Tạo Teaching Pack

1. Mở tab **Converter**.
2. Kiểm tra đường dẫn thư mục nuScenes.
3. Chọn `v1.0-mini` hoặc `v1.0-trainval`.
4. Chọn scene. Để trống nếu muốn lấy mẫu trên toàn bộ dữ liệu sẵn sàng.
5. Chọn cách lấy frame:
   - **Ngẫu nhiên phân tán** để có nhiều tình huống.
   - **Liên tiếp theo thời gian** để dạy theo dõi chuỗi.
6. Nhập số frame, số job và seed. Nhóm 5 người dùng `5 job`; seed `43` giúp tái lập đúng subset.
7. Bấm **Khởi tạo Teaching Pack**.

Khi hoàn tất, kiểm tra bốn chỉ số đầu tiên:

- Frame LiDAR phải đúng số đã chọn.
- GT cuboid phải lớn hơn 0.
- Import success phải đạt 100% trước khi phát hành.
- GT fidelity phải đạt 100% ở kiểm tra schema và hình học.

## 4. Các file đầu ra

| File | Người dùng | Nội dung |
|---|---|---|
| `m43-student-cvat.zip` | Sinh viên và CVAT | PCD XYZI, ảnh camera liên quan và calibration; không chứa GT |
| `m43-teacher-pack.zip` | Giảng viên | Ground truth trong hệ `LIDAR_TOP` |
| `m43-student-cvat-labels.json` | Người tạo task | 11 lớp cuboid |
| `m43-student-cvat-assignments.csv` | Trưởng nhóm | Frame và token giao cho từng job |
| `conversion-report.json` | QA | Cấu hình run, số lượng và kết quả validator |

Không gửi Teacher Pack vào kênh của sinh viên.

## 5. Tạo task trên CVAT

1. Đăng nhập CVAT và chọn **Tasks > Create a new task**.
2. Đặt tên có phiên bản dữ liệu, ví dụ `M43 nuScenes mini PCD 6 Cameras`.
3. Nạp 11 label từ file JSON. Nếu CVAT không nhận JSON trực tiếp, tạo thủ công đúng danh sách lớp và cho phép shape `Cuboid`.
4. Tải lên `m43-student-cvat.zip`.
5. Chờ request hoàn tất rồi mở job đầu tiên.
6. Kiểm tra chế độ 3D có point cloud.
7. Mở bố cục có **Related images**. Mỗi frame có tối đa sáu ảnh camera.

### Khi CVAT chỉ hiện LiDAR

- Bảo đảm task được tạo từ Student ZIP mới nhất, không dùng gói cũ chỉ có point cloud.
- Mở menu bố cục và bật **3D + Related images**.
- Mở ZIP để xác nhận có thư mục `related_images/`.
- Kiểm tra file calibration đi kèm từng camera.
- Dùng task mẫu số 33 để đối chiếu. Gói thử nghiệm đã kiểm chứng có 10 PCD và 60 ảnh camera.

## 6. Gán nhãn cuboid

Sinh viên chọn đúng lớp, đặt tâm tại vật thể, chỉnh kích thước bám cụm điểm và đặt yaw theo trục dọc. Dùng camera để nhận dạng lớp và kiểm tra che khuất; dùng LiDAR làm bằng chứng chính cho hình học 3D.

Trước khi nộp, kiểm tra:

- Không bỏ sót frame được giao.
- Không dùng lớp ngoài danh sách.
- Kích thước cuboid đều dương.
- Không tạo hai cuboid cho cùng một vật thể.
- Tên sample token không bị đổi.

## 7. Chấm bài

1. Xuất bài nộp thành ZIP chứa các file `<sample_token>.json`.
2. Mở tab **Chấm bài**.
3. Chọn đúng thư mục Teacher của run đã giao.
4. Tải ZIP bài nộp lên.
5. Giữ ngưỡng tâm 2 m cho pilot đầu tiên, sau đó điều chỉnh theo rubric.
6. Bấm **Chạy bộ chấm**.

Đọc kết quả theo thứ tự:

1. **Tổng GT yêu cầu**: tổng cuboid chuẩn.
2. **Sinh viên đã vẽ**: tổng cuboid trong bài nộp.
3. **Ghép đúng**: cùng lớp và tâm nằm trong ngưỡng.
4. **Còn thiếu**: GT chưa có cuboid phù hợp.
5. **Dư hoặc sai**: cuboid không ghép được với GT.
6. **Precision và recall**: độ chính xác và độ bao phủ.
7. **Sai số tâm, kích thước, yaw**: chất lượng hình học của các cặp ghép đúng.

## 8. Checklist trước khi trình diễn

- Web app và CVAT đều mở được.
- Converter nhận đúng phiên bản dữ liệu.
- Student ZIP không chứa ground truth.
- Task CVAT hiển thị LiDAR và camera.
- Báo cáo convert hiển thị Import success 100% và GT fidelity 100%.
- Có sẵn một ZIP bài nộp để demo tab Chấm bài.
- Không chạy tải Trainval trong thời gian thuyết trình.

