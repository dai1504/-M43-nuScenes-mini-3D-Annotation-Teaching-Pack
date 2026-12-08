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

Metadata, LiDAR và camera phải nằm chung một dataroot. Có thể upload trực tiếp file
`.tgz`, `.tar.gz`, `.tar` hoặc `.zip` tải từ nuScenes; web app tự giải nén, tìm
`v1.0-*/scene.json` và nhận diện dataroot. Tùy chọn `data/nuscenes` chỉ dùng khi chạy
cục bộ. Trainval có thể tải từng part; web app chỉ cho chọn các scene đã đủ LiDAR.

Uploader dùng `server.maxUploadSize` của Streamlit, mặc định repo là **2048 MB mỗi tệp**.
RAM và dung lượng đĩa của máy chủ có thể thấp hơn mức này. Giới hạn giải nén và
kiểm tra an toàn của archive vẫn áp dụng. Với Mini hoặc Trainval đầy đủ, dùng
dataset đã giải nén trên máy. Lỗi console `/api/v2/user/details 404` của lớp host
Streamlit không phải lỗi đọc archive.

## 3. Tạo Teaching Pack

1. Mở tab **Converter**.
2. Chọn **Upload nuScenes TGZ / ZIP** và chờ thông báo đã nhận diện dataset.
   Với bộ nuScenes đầy đủ, chạy app local, giải nén vào `data/nuscenes` và chọn
   **Dataset mặc định trên máy** để không phải upload.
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

## 5. Duyệt Teacher Pack bằng Smart QA

1. Mở tab **3D QA Studio** và chọn nguồn Teacher Pack.
2. Kiểm tra point cloud, sáu camera và wireframe cuboid của từng frame.
3. Bấm **Quét toàn bộ Teaching Pack** để tạo Difficulty Radar và Smart Review Queue.
4. Xử lý theo thứ tự: **P0** sửa geometry, **P1** review ngay, **P2** đối chiếu LiDAR với camera, **P3** có thể duyệt theo sampling.
5. Đọc cột **Vì sao** và **Hành động** thay vì chỉ dựa vào điểm số.
6. Chỉ xác nhận Release Gate sau khi không còn cuboid Cần xem hoặc Lỗi.

Điểm độ khó 0–100 kết hợp khoảng cách tới ego, point support, thể tích cuboid, độ lệch metadata và lỗi hình học. Đây là tín hiệu ưu tiên review, không thay thế quyết định của người phụ trách QA.

Chọn **CVAT Style 3D** để dùng giao diện gần workspace 3D của CVAT: có các góc nhìn
Perspective/Top/Front/Left, màu point cloud theo độ cao hoặc cường độ, chỉnh kích thước
điểm, nhãn cuboid và tooltip QA. Đây là viewer 3D duy nhất của ứng dụng, dựng cảnh
bằng Canvas nên không cần WebGL hoặc hardware acceleration. **2D mặt phẳng** được
giữ riêng để kiểm tra footprint.

Viewer dùng trực tiếp tọa độ PCD theo hướng hiển thị CVAT: **+X là Right**, **+Y là
Front** và **+Z là Up**. Không thực hiện phép hoán đổi X/Y trong renderer; dữ liệu
Teacher GT vẫn giữ nguyên tọa độ LIDAR_TOP.

### Tracking và chọn frame thông minh

1. Mở tab **Tracking Lab**, chọn Teaching Pack vừa tạo, demo tích hợp hoặc upload
   Teaching Pack ZIP. App tự tìm `teacher/manifest.json`.
2. App nhóm cuboid bằng `instance_token`, hiển thị đường đi, số frame, quãng đường và vận tốc trung bình.
3. Upload submission ZIP để ghép từng cuboid với GT và phát hiện khi cùng một instance bị đổi `track_id`.
4. Trong **Chọn frame thông minh**, chọn Dễ, Trung bình hoặc Khó và số frame cần tạo.
5. Tải JSON kết quả; mỗi frame có điểm khó và lý do như đa dạng lớp, che khuất, vật thể xa hoặc LiDAR thưa.

## 6. Tạo task trên CVAT

### Cách tự động bằng API

1. Tạo Teaching Pack trong tab **Converter**, hoặc chuẩn bị sẵn Student CVAT ZIP.
2. Mở **CVAT Sync**, nhập URL CVAT và Personal Access Token từ **Profile → Security**.
3. Chọn Student ZIP vừa tạo hoặc upload Student CVAT ZIP, rồi bấm **Tạo project + task
   + upload + chia job**. App tạo project với 11 label cuboid, task 3D và gần năm job
   theo `segment_size`.
4. Sau khi nhóm hoàn thành annotation, nhập Task ID và bấm **Tải annotation và chấm tự động**.
5. App chuyển điểm cuboid CVAT `[position, rotation, scale]` về schema M43, giữ track ID rồi chạy scorer.

Token chỉ được dùng trong lần gọi API và không được ghi vào file hoặc session state. CVAT khuyến nghị SDK và server có cùng phiên bản major/minor.

### Cách thủ công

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

## 7. Gán nhãn cuboid

Sinh viên chọn đúng lớp, đặt tâm tại vật thể, chỉnh kích thước bám cụm điểm và đặt yaw theo trục dọc. Dùng camera để nhận dạng lớp và kiểm tra che khuất; dùng LiDAR làm bằng chứng chính cho hình học 3D.

Trước khi nộp, kiểm tra:

- Không bỏ sót frame được giao.
- Không dùng lớp ngoài danh sách.
- Kích thước cuboid đều dương.
- Không tạo hai cuboid cho cùng một vật thể.
- Tên sample token không bị đổi.

## 8. Chấm bài

1. Xuất bài nộp thành ZIP chứa các file `<sample_token>.json`.
2. Mở tab **Chấm bài**.
3. Chọn Teaching Pack vừa tạo, demo tích hợp hoặc upload Teacher Pack ZIP. App tự
   nhận diện Ground Truth, không cần nhập đường dẫn thư mục.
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

## 9. Checklist trước khi trình diễn

- Web app và CVAT đều mở được.
- Converter nhận đúng phiên bản dữ liệu.
- Student ZIP không chứa ground truth.
- Task CVAT hiển thị LiDAR và camera.
- Báo cáo convert hiển thị Import success 100% và GT fidelity 100%.
- Có sẵn một ZIP bài nộp để demo tab Chấm bài.
- Không chạy tải Trainval trong thời gian thuyết trình.

