# Phân tích và kế hoạch triển khai M43

## 1. Diễn giải đề bài

Đề yêu cầu chuẩn bị một subset `student/teacher` cho bài học gán nhãn cuboid 3D,
kèm converter và hướng dẫn. “Tracking & 3D” là miền kiến thức; sản phẩm MVP tập trung
vào annotation 3D trên các keyframe. Tracking theo thời gian được giữ qua
`instance_token`, nhưng chưa yêu cầu nội suy sweep hay huấn luyện model.

### Người dùng và luồng chính

1. Người chuẩn bị học liệu chọn scene/sample và chạy converter.
2. Sinh viên import point cloud, tạo cuboid rồi xuất kết quả.
3. Giảng viên dùng teacher label để hướng dẫn/chấm.
4. CI hoặc người phụ trách dữ liệu chạy validator trước khi phát hành pack.

### Definition of Done

- Lệnh build chạy lặp lại cho cùng config cho ra cùng danh sách sample.
- Student pack không lộ `boxes` hay file label đáp án.
- 100% asset trong manifest import được và khớp SHA-256.
- 100% GT box hợp lệ: đúng schema, số hữu hạn, size dương, quaternion đơn vị.
- Có hướng dẫn setup, bài tập, rubric, đáp án và báo cáo kiểm thử.
- Test hình học và end-to-end đều pass trên CI.

## 2. Kiến trúc

```text
nuScenes-mini JSON + LIDAR_TOP .bin
              │
              ▼
      loader + reverse indexes
              │
              ▼
 global box ── transform ──► LIDAR_TOP box
              │
       ┌──────┴──────┐
       ▼             ▼
 student pack    teacher pack
       └──────┬──────┘
              ▼
   validator + metrics report
```

Quy tắc biến đổi tâm:

```text
p_ego   = R_ego^-1   (p_global - t_ego)
p_lidar = R_lidar^-1 (p_ego    - t_lidar)
```

Hướng hộp được biến đổi bằng tích quaternion tương ứng. Không đổi thứ tự kích thước
nuScenes `[width, length, height]`. Tất cả đơn vị là mét/radian.

## 3. Phân công nhóm 5 thành viên

| Thành viên | Năng lực phù hợp | Trách nhiệm chính | Deliverable | Review chéo |
|---|---|---|---|---|
| TV1 — Vũ Đức Toàn 04068 | Team Leadership, annotation, Python/SQL | chốt scope, chuẩn annotation, pilot, release và demo | roadmap, rubric annotation, pilot report, bản phát hành | TV4 |
| TV2 — Nguyễn Đại 03072 | Cloud/DevOps, frontend, hạ tầng dữ liệu, automation | môi trường chạy, CI/CD, đóng gói, triển khai web và lưu trữ artifact | workflow CI, setup script, deployment guide, web delivery | TV3 |
| TV3 — Nguyễn Thanh Sơn 03318 | Backend, frontend, Computer Vision, communication | web app, camera/LiDAR visual QA, scorer, dashboard và nội dung trình bày | module ứng dụng, scoring view, visual QA, demo script | TV5 |
| TV4 — Hoàng Quang Trường 03347 | Data Quality, backend, Cloud/DevOps, Project Management | loader nuScenes-mini, validator, tự động hóa QA và theo dõi tiến độ | data module, validator, QA report, sprint checklist | TV2 |
| TV5 — Đặng Hoàng Gia 03065 | 3D/LiDAR Annotation, Annotation Tooling, Data Pipeline | lõi geometry, PCD, calibration, CVAT exporter và tích hợp pipeline 3D | geometry, converter, CVAT pack, test fidelity | TV1 |

Phân công dựa trên năng lực đã khai báo của từng thành viên. TV5 giữ vai trò kỹ thuật
lõi 3D; TV4 quản lý dữ liệu và chất lượng; TV2 bảo đảm môi trường và triển khai; TV3
xây ứng dụng và phần Computer Vision; TV1 điều phối, chuẩn hóa annotation và nghiệm
thu. Mỗi hạng mục có một owner và một reviewer; không merge converter nếu chưa có test.
Dữ liệu `.bin`, teacher labels phát hành và tài khoản nuScenes không đưa vào Git công khai.

## 4. Kế hoạch 4 tuần

| Tuần | Mục tiêu | Kết quả nghiệm thu |
|---|---|---|
| 1 | hiểu schema, chốt subset/schema output, dựng fixture | ADR + config + test fixture |
| 2 | hoàn thiện loader, transform, builder | build được pack 10–20 sample |
| 3 | validator, tài liệu lab, thử import công cụ đích | metrics = 1.0; pilot nội bộ |
| 4 | pilot sinh viên, sửa lỗi, đóng gói release | pack 80 sample + guide + QA report |

Nhịp làm việc: planning 30 phút đầu tuần; cập nhật ngắn hằng ngày; freeze tính năng vào
giữa tuần 4; dành phần còn lại cho sửa lỗi và tái lập kết quả.

### Backlog ưu tiên

**P0:** tải/kiểm tra mini, reverse index, transform, tách student/teacher, validator,
fixture và hướng dẫn chạy.  
**P1:** chọn subset cân bằng lớp/cảnh, adapter import cho công cụ annotation đã chọn,
visual sanity check 20 frame, rubric bán tự động.  
**P2:** camera overlay, sequence/tracking exercise, dashboard thống kê.

## 5. KPI và cách đo

- `Import success = asset hợp lệ / tổng sample`; mục tiêu pilot ≥ 0.98, release = 1.0.
- `GT fidelity = box hợp lệ / tổng box`; mục tiêu release = 1.0 ở kiểm tra cấu trúc,
  cộng kiểm tra trực quan ít nhất 20 frame.
- Reproducibility: cùng config/seed → cùng sample token và checksum.
- Learning: ≥ 80% người pilot hoàn thành import và một cuboid không cần hỗ trợ trực tiếp.
- Documentation: một thành viên không viết converter có thể setup trong ≤ 30 phút.

Validator hiện đo fidelity cấu trúc/toán học, không tự chứng minh chất lượng ngữ nghĩa.
Vì vậy QA trực quan là cổng phát hành bắt buộc, không được bỏ qua.

## 6. Rủi ro và giảm thiểu

| Rủi ro | Tác động | Giảm thiểu |
|---|---|---|
| nhầm global/ego/LiDAR frame | hộp lệch hoàn toàn | fixture biết trước + overlay 20 frame |
| đảo `w,l,h` hoặc quaternion | sai hướng/kích thước | schema cố định + unit test |
| rò rỉ teacher label | mất giá trị bài tập | phát hành student riêng, kiểm tra artifact |
| dữ liệu lớn/đường dẫn hỏng | import thất bại | symlink khi dev, copy khi release, SHA-256 |
| điều khoản dữ liệu | không thể phân phối công khai | chỉ phát code/config; người dùng tự tải dữ liệu |
| subset lệch lớp | bài học nghèo tình huống | thống kê class và duyệt scene trước pilot |

## 7. Quy trình Git/QA

- Nhánh ngắn: `data/*`, `geometry/*`, `docs/*`, `qa/*`; PR nhỏ, review bắt buộc.
- CI: `ruff check src tests` và `pytest` trên Python 3.9/3.12.
- Tag `v0.1-pilot` sau 20 sample; `v1.0-teaching` sau pilot và QA.
- Báo cáo release ghi config, commit SHA, sample/box count, class distribution và metrics.

