# Báo cáo dự án M43 — nuScenes-mini → 3D Annotation Teaching Pack

## Thông tin đề tài

| Trường | Nội dung |
|---|---|
| Mã đề tài | M43 |
| Chủ đề | Tracking và 3D Annotation |
| Dữ liệu | nuScenes-mini, metadata `v1.0-mini` |
| Công cụ đích | CVAT 3D |
| Nhóm thực hiện | 5 thành viên |
| Ngày hoàn thiện | 07/12/2026 |

## Tóm tắt điều hành

Dự án xây dựng một quy trình tái lập để biến dữ liệu nuScenes-mini thành học liệu gán
nhãn cuboid 3D trên CVAT. Hệ thống nhận archive nuScenes `.tgz`, `.tar.gz`, `.tar`
hoặc `.zip`; tự nhận diện dataroot; chuyển LiDAR sang PCD XYZI; ghép sáu camera cùng
calibration; tách Student Pack và Teacher Pack; chia năm job; kiểm định ground truth;
và chấm bài định lượng.

Run kiểm chứng gồm 10 keyframe, 346.976 điểm LiDAR, 60 ảnh camera và 123 cuboid
ground truth. Import success và GT fidelity đều đạt 100%. Ngoài yêu cầu gốc, sản phẩm
có 3D Quality Assurance Studio, Tracking Lab dùng `instance_token`, Smart Frame
Curriculum, Student–Teacher GT Compare và đồng bộ CVAT bằng API.

## 1. Bài toán và yêu cầu đầu ra

NuScenes phân tán dữ liệu giữa nhiều bảng metadata và nhiều hệ tọa độ. CVAT cần point
cloud, related images và cấu hình nhãn được đóng gói đúng. Đề án vì vậy phải giải
quyết đồng thời ba vấn đề: chuyển đổi đúng hình học, không làm lộ đáp án cho sinh
viên và cung cấp bằng chứng định lượng để giảng viên kiểm tra kết quả.

Đầu ra bắt buộc:

1. Folder hoặc gói Student để import vào CVAT, không chứa ground truth.
2. Folder hoặc gói Teacher chứa ground truth tương ứng.
3. Converter nuScenes sang định dạng sử dụng được trong CVAT 3D.
4. Instructions để thiết lập, giao bài, gán nhãn, nộp bài và chấm bài.

Hai chỉ số bắt buộc là **Import success** và **GT fidelity**. Nhóm bổ sung tổng số
cuboid, số ghép đúng, số thiếu, số dư hoặc sai, precision, recall và sai số hình học.

## 2. Mục tiêu, phạm vi và giới hạn

### 2.1 Mục tiêu

- Tạo pipeline có seed và báo cáo run để kết quả có thể tái lập.
- Giữ đúng hình học khi chuyển cuboid từ Global sang `LIDAR_TOP`.
- Tách Student và Teacher thành hai artifact độc lập.
- Hiển thị point cloud cùng sáu camera trong CVAT.
- Chia tải gần cân bằng cho nhóm năm thành viên.
- Cung cấp QA trực quan và bộ chấm có giải thích.

### 2.2 Phạm vi chấm

Phạm vi chính dùng nuScenes-mini, keyframe `LIDAR_TOP`, sáu camera và ground truth
tương ứng. Trainval không được dùng trong số liệu kết quả của báo cáo. Tracking nối
các observation đã có bằng `instance_token`; dự án không nội suy sweep, không fusion
radar và không huấn luyện mô hình nhận diện.

## 3. Phương pháp và kiến trúc

```text
nuScenes TGZ/ZIP
      │
      ▼
Archive loader → tự tìm v1.0-*/scene.json → chọn scene/frame
      │
      ├── LiDAR .bin → PCD XYZI ───────────┐
      ├── 6 camera + calibration ──────────┤→ Student CVAT ZIP
      └── GT Global → Ego → LIDAR_TOP ─────┘
                         │
                         └───────────────→ Teacher Pack
                                               │
                         Validator → 3D QA → Scorer → CVAT API round-trip
```

Tâm cuboid được biến đổi theo hai bước:

```text
p_ego   = R_ego⁻¹   (p_global − t_ego)
p_lidar = R_lidar⁻¹ (p_ego − t_lidar)
```

Hướng hộp dùng tích quaternion tương ứng. Kích thước giữ thứ tự nuScenes
`[width, length, height]`, đơn vị mét; yaw dùng radian. Viewer trình bày hệ trục
`+X Right`, `+Y Front`, `+Z Up` nhưng không thay đổi dữ liệu gốc.

## 4. Các thành phần đã triển khai

### 4.1 Converter và đóng gói

- Upload trực tiếp `.tgz`, `.tar.gz`, `.tar` hoặc `.zip`; kiểm tra path traversal,
  số lượng file và dung lượng giải nén trước khi ghi.
- Tự tìm metadata `v1.0-*`, thống kê scene, keyframe và annotation.
- Chọn frame ngẫu nhiên, liên tiếp hoặc theo Smart Curriculum Dễ/Trung bình/Khó.
- Xuất PCD binary XYZI, sáu camera, intrinsic, extrinsic và checksum.
- Tạo Student ZIP, Teacher Pack, labels JSON, assignments CSV và conversion report.

### 4.2 Web app sáu công cụ

1. **Converter** — tạo teaching pack từ archive nuScenes.
2. **3D QA Studio** — point support, Difficulty Radar, Smart Review Queue và Release Gate.
3. **Tracking Lab** — nối `instance_token`, vẽ quỹ đạo và phát hiện ID switch.
4. **GT Compare** — chồng Student và Teacher cuboid để tìm đúng, thiếu và dư.
5. **Chấm bài** — báo số lượng và sai số hình học theo từng frame.
6. **CVAT Sync** — tạo project/task, 11 label, chia job và lấy annotation về bằng API.

Team Dashboard, hướng dẫn, báo cáo và thuyết trình được tách khỏi web app; chúng nằm
trong hồ sơ bàn giao để giao diện chỉ tập trung vào thao tác dữ liệu.

### 4.3 3D Quality Assurance

Viewer Canvas 3D mô phỏng workspace CVAT mà không phụ thuộc WebGL. Reviewer có thể
xoay, zoom, đổi preset góc nhìn, đổi màu point cloud và xem tooltip từng cuboid.
Release Gate chỉ cho phát hành khi pack qua kiểm tra tự động và người phụ trách xác
nhận thủ công.

### 4.4 Tracking và chọn frame thông minh

Tracking Lab nhóm các observation theo `instance_token`, tính quãng đường và vận tốc
trung bình, sau đó ghép submission với GT để phát hiện thay đổi `track_id`. Smart
Frame Curriculum chấm điểm theo số vật thể, số lớp, che khuất, khoảng cách và point
support để tạo bài Dễ, Trung bình hoặc Khó.

### 4.5 CVAT API và scorer

CVAT Sync dùng SDK chính thức để tạo project, task 3D, 11 label, `segment_size` gần
năm job và upload Student ZIP. Sau annotation, hệ thống lấy cuboid CVAT về, ánh xạ
frame với `sample_token`, chuyển sang schema M43 và chạy scorer. Token không được ghi
vào file hoặc session state.

## 5. Cấu trúc đầu ra

```text
run/
├── pack/
│   ├── metadata.json
│   ├── student/
│   │   ├── manifest.json
│   │   ├── lidar/*.bin
│   │   └── cameras/<CAM_CHANNEL>/*.jpg
│   └── teacher/
│       ├── manifest.json
│       └── labels/<sample_token>.json
├── m43-student-cvat.zip
├── m43-student-cvat-labels.json
├── m43-student-cvat-assignments.csv
└── conversion-report.json
```

## 6. Kết quả kiểm chứng

| Chỉ số | Kết quả | Ý nghĩa |
|---|---:|---|
| Keyframe | 10 | Point cloud trong subset |
| Điểm LiDAR | 346.976 | Tổng điểm sau chuyển đổi |
| Ảnh camera | 60 | 6 camera mỗi frame |
| Cuboid ground truth | 123 | Nhãn chuẩn Teacher Pack |
| Lớp cuboid | 11 | Label dùng trong CVAT |
| Số job | 5 | Phân công nhóm |
| Cuboid theo job | 25, 25, 25, 24, 24 | Khối lượng gần cân bằng |
| Import success | 100% | Asset tồn tại và khớp checksum |
| GT fidelity | 100% | Cuboid qua schema và kiểm tra hình học |
| Unit test | 12/12 | Geometry, pack, QA, tracking, curriculum |

Import success chứng minh pack đầy đủ ở mức asset. GT fidelity chứng minh cuboid hợp
lệ về schema, số hữu hạn, kích thước và quaternion. Hai chỉ số không tự chứng minh
nhãn đúng ngữ nghĩa hoặc ôm sát cụm điểm; vì vậy QA trực quan vẫn là cổng phát hành.

## 7. Phân công nhóm

| Thành viên | Mã số | Vai trò theo năng lực | Deliverable chính | Review chéo |
|---|---:|---|---|---|
| Vũ Đức Toàn | 04068 | Lead, Annotation Operations | Scope, rubric, pilot, release, demo | Hoàng Quang Trường |
| Nguyễn Đại | 03072 | Cloud DevOps, Web Delivery | CI/CD, môi trường, đóng gói, triển khai | Nguyễn Thanh Sơn |
| Nguyễn Thanh Sơn | 03318 | Computer Vision, Application | Web app, visual QA, scorer, trình bày | Đặng Hoàng Gia |
| Hoàng Quang Trường | 03347 | Data Platform, QA | Loader, validator, QA automation | Nguyễn Đại |
| Đặng Hoàng Gia | 03065 | 3D LiDAR, CVAT Technical | Geometry, PCD, calibration, CVAT adapter | Vũ Đức Toàn |

Mỗi deliverable có một owner và một reviewer. Chi tiết RACI và minh chứng công việc
nằm trong `docs/TEAM_WORK_ASSIGNMENT_REPORT.md`.

## 8. Quy trình vận hành và demo

1. Upload archive nuScenes trong Converter và chọn `v1.0-mini`.
2. Chọn scene/frame, năm job và seed; tạo Teaching Pack.
3. Mở 3D QA Studio, quét toàn pack và xử lý hàng đợi P0–P3.
4. Chọn Student ZIP vừa tạo trong CVAT Sync để tạo project/task.
5. Sau annotation, lấy kết quả về và chạy bộ chấm.
6. Trình bày các chỉ số cuboid, Import success và GT fidelity.

Kịch bản thuyết trình 10 phút dùng `deliverables/M43_Presentation.html`. Phím mũi tên
hoặc Space chuyển slide; `F` bật toàn màn hình; `N` bật ghi chú; `O` mở tổng quan.

## 9. Kiểm thử và tiêu chí nghiệm thu

- Ruff không có lỗi trên `streamlit_app.py`, `src` và `tests`.
- 12/12 unit test đạt.
- Streamlit AppTest hiển thị đúng sáu tab và không có exception.
- Archive `.tgz` được giải nén thử thành công.
- Student ZIP không chứa Teacher Ground Truth.
- Report và slide không đưa Trainval vào số liệu chấm.

## 10. Rủi ro và biện pháp giảm thiểu

| Rủi ro | Tác động | Biện pháp |
|---|---|---|
| Nhầm hệ tọa độ | Cuboid lệch point cloud | Unit test và QA trực quan |
| Đảo kích thước/quaternion | Hình học sai | Schema cố định và validator |
| Lộ Teacher Pack | Mất giá trị bài tập | Tách artifact và phân quyền |
| Archive độc hại | Ghi file ngoài workspace | Chặn path traversal, link và file đặc biệt |
| CVAT không hiện camera | Khó xác định lớp | Related images, calibration và checklist layout |
| KPI cấu trúc đạt nhưng nhãn sai nghĩa | Đánh giá quá lạc quan | Review thủ công và pilot độc lập |

## 11. Kết luận và hướng phát triển

Dự án đáp ứng đủ Student, Teacher, converter và instructions cho nuScenes-mini. Bản
hoàn thiện không chỉ chuyển dữ liệu mà còn tạo một chu trình giảng dạy khép kín:
chuẩn bị → QA → giao việc → tracking → chấm → báo cáo. Các hướng tiếp theo là pilot
với lớp học thật, bổ sung 3D IoU, theo dõi thời gian thao tác theo job và mở rộng
tracking trên nhiều chuỗi keyframe hơn.

## Tài liệu tham khảo

1. nuScenes dataset và schema: <https://www.nuscenes.org/nuscenes>
2. nuScenes devkit: <https://github.com/nutonomy/nuscenes-devkit>
3. CVAT 3D annotation: <https://docs.cvat.ai/docs/manual/advanced/3d-object-annotation/>

