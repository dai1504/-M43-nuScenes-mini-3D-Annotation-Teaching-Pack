# Báo cáo dự án M43 nuScenes sang CVAT 3D

## Tóm tắt

Dự án M43 xây dựng một hệ thống chuẩn bị học liệu gán nhãn cuboid 3D từ nuScenes. Hệ thống chuyển point cloud LiDAR sang PCD XYZI, ghép tối đa sáu ảnh camera có calibration, tạo riêng Student Pack và Teacher Pack, chia dữ liệu thành năm job và chấm bài bằng ground truth. Kết quả thử nghiệm gần nhất trên 10 keyframe tạo 123 cuboid chuẩn, 60 ảnh camera, Import success 100% và GT fidelity 100%.

## 1. Bài toán và yêu cầu

Đề án yêu cầu bốn nhóm đầu ra:

1. Folder dành cho sinh viên.
2. Folder dành cho giảng viên.
3. Converter từ nuScenes sang định dạng phù hợp công cụ gán nhãn.
4. Hướng dẫn sử dụng và triển khai bài thực hành.

Hai chỉ số bắt buộc là Import success và GT fidelity. Nhóm bổ sung scorer để báo tổng cuboid, số đã nộp, số ghép đúng, số thiếu, số dư hoặc sai, precision, recall và sai số hình học.

## 2. Phạm vi

Phạm vi chấm của đề án sử dụng metadata `v1.0-mini`, keyframe `LIDAR_TOP`, sáu camera và ground truth tương ứng. Mọi số liệu trong báo cáo đều lấy từ subset nuScenes-mini đã kiểm chứng.

MVP tập trung vào keyframe `LIDAR_TOP` và cuboid 3D. Tracking được giữ qua `instance_token`, nhưng chưa triển khai nội suy sweep hoặc huấn luyện mô hình.

## 3. Kiến trúc hệ thống

```text
nuScenes metadata + LiDAR + 6 camera
                    |
                    v
          Loader và reverse index
                    |
                    v
      Global -> Ego -> LIDAR_TOP
                    |
          +---------+----------+
          |                    |
          v                    v
  Student CVAT ZIP      Teacher Ground Truth
          |                    |
          +---------+----------+
                    v
          Validator và Scorer
```

Tâm cuboid được biến đổi theo hai bước:

```text
p_ego   = R_ego^-1   (p_global - t_ego)
p_lidar = R_lidar^-1 (p_ego - t_lidar)
```

Hướng hộp dùng tích quaternion tương ứng. Kích thước giữ thứ tự nuScenes `[width, length, height]`, đơn vị mét và góc yaw dùng radian.

## 4. Các thành phần đã triển khai

### Converter

- Đọc bảng metadata và tạo reverse index.
- Chọn subset theo scene, số frame, seed và chế độ ngẫu nhiên hoặc liên tiếp.
- Chuyển LiDAR năm trường của nuScenes thành PCD binary XYZI cho CVAT.
- Tạo related images cho sáu camera và file calibration.
- Biến đổi ground truth sang hệ `LIDAR_TOP`.

### Student và Teacher Pack

Student ZIP chứa PCD, camera và metadata cần để import, không chứa ground truth. Teacher Pack chứa nhãn chuẩn để giảng viên hướng dẫn và chấm.

### Web app

Web app có sáu khu vực: Converter, 3D QA Studio, Chấm bài, Hướng dẫn, Báo cáo dự án và Thuyết trình. 3D QA Studio hiển thị point cloud cùng wireframe cuboid, tính lại số điểm trong hộp và đánh dấu trạng thái Đạt, Cần xem hoặc Lỗi. Tab Chấm bài giải thích rõ tổng GT, số đã vẽ, số ghép đúng, thiếu và dư hoặc sai.

### CVAT

Task mẫu số 33 đã import thành công PCD và related images. Mỗi trong 10 frame có sáu camera, tổng 60 ảnh. Người dùng cần chọn bố cục 3D có Related images để xem camera bên cạnh point cloud.

## 5. Kết quả kiểm chứng

| Chỉ số | Kết quả |
|---|---:|
| Keyframe | 10 |
| Điểm LiDAR | 346.976 |
| Ảnh camera | 60 |
| Kênh camera | 6 |
| Cuboid ground truth | 123 |
| Nhãn cuboid | 11 |
| Số job | 5 |
| Phân bố cuboid theo job | 25, 25, 25, 24, 24 |
| Import success | 100% |
| GT fidelity | 100% |

Import success 100% cho biết toàn bộ asset được tham chiếu tồn tại và khớp checksum trong pack. GT fidelity 100% cho biết toàn bộ cuboid vượt qua kiểm tra schema, số hữu hạn, kích thước dương và quaternion hợp lệ. Hai chỉ số này chưa thay thế việc duyệt trực quan trong CVAT.

## 6. Phân công nhóm 5 thành viên

| Thành viên | Vai trò theo năng lực | Deliverable chính | Review chéo |
|---|---|---|---|
| TV1 — Vũ Đức Toàn 04068 | Lead và Annotation Operations | Scope, rubric, pilot, release, demo | TV4 |
| TV2 — Nguyễn Đại 03072 | Cloud DevOps và Web Delivery | CI/CD, môi trường, đóng gói, triển khai web | TV3 |
| TV3 — Nguyễn Thanh Sơn 03318 | Computer Vision và Application | Web app, visual QA, scorer, dashboard, trình bày | TV5 |
| TV4 — Hoàng Quang Trường 03347 | Data Platform, QA và Project Operations | Loader mini, validator, QA automation | TV2 |
| TV5 — Đặng Hoàng Gia 03065 | 3D LiDAR và CVAT Technical Lead | Geometry, PCD, calibration, CVAT exporter, fidelity test | TV1 |

Vai trò được chọn theo năng lực trong hồ sơ đội ngũ. Mỗi hạng mục có một owner và một reviewer; converter không được phát hành nếu test hình học hoặc end-to-end chưa đạt.

## 7. Kế hoạch triển khai

| Giai đoạn | Công việc | Tiêu chí hoàn tất |
|---|---|---|
| Chuẩn bị | Dữ liệu, schema, fixture và config | App nhận diện phiên bản dữ liệu |
| Converter | Loader, transform, PCD, camera | Tạo đủ Student và Teacher Pack |
| Tích hợp | CVAT task, labels, assignments | LiDAR và related images hiển thị đúng |
| Đánh giá | Validator, scorer, pilot | Có Import success, GT fidelity và báo cáo cuboid |
| Bàn giao | Hướng dẫn, báo cáo, slide | Thành viên khác có thể chạy lại quy trình |

## 8. Rủi ro và giới hạn

| Rủi ro | Tác động | Cách giảm thiểu |
|---|---|---|
| Nhầm hệ tọa độ | Cuboid lệch khỏi point cloud | Unit test và duyệt trực quan trong CVAT |
| Đảo kích thước hoặc quaternion | Sai hình học | Schema cố định và validator |
| Lộ Teacher Pack | Mất giá trị bài tập | Tách artifact và kênh chia sẻ |
| Asset mini thiếu hoặc sai checksum | Frame không import được | Validator asset và cổng phát hành 100% |
| CVAT không hiện camera | Khó nhận dạng lớp | Related images, calibration và hướng dẫn layout |
| Chỉ số cấu trúc đạt nhưng nhãn sai nghĩa | Đánh giá quá lạc quan | Duyệt trực quan và pilot người dùng |

## 9. Kết luận

Dự án đáp ứng yêu cầu về folder Student và Teacher, converter và hướng dẫn trên nuScenes-mini. Hệ thống bổ sung 3D QA Studio, tích hợp PCD cùng sáu camera trong CVAT, chia năm job theo khối lượng ground truth và tạo báo cáo chấm rõ số cuboid đúng, thiếu và dư. Bước tiếp theo là pilot với người dùng độc lập và đo thời gian hoàn thành bài thực hành.

