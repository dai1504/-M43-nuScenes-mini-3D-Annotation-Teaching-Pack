# Báo cáo phân công công việc nhóm 5 thành viên

## Thông tin chung

- **Tên đề tài:** M43 nuScenes mini sang 3D Annotation Teaching Pack
- **Sản phẩm:** Student Pack, Teacher Pack, converter nuScenes sang CVAT, web app, bộ chấm và tài liệu hướng dẫn
- **Quy mô nhóm:** 5 thành viên
- **Thời gian kế hoạch:** 4 tuần
- **Ngày lập báo cáo:** 02 tháng 12 năm 2026
- **Giảng viên hướng dẫn:** ........................................................
- **Lớp và nhóm:** ........................................................

| Mã | Họ và tên | Mã số sinh viên | Vai trò chính |
|---|---|---:|---|
| TV1 | Vũ Đức Toàn | 04068 | Lead và Annotation Operations |
| TV2 | Nguyễn Đại | 03072 | Cloud DevOps và Web Delivery |
| TV3 | Nguyễn Thanh Sơn | 03318 | Computer Vision và Application |
| TV4 | Hoàng Quang Trường | 03347 | Data Platform, QA và Project Operations |
| TV5 | Đặng Hoàng Gia | 03065 | 3D LiDAR và CVAT Technical Lead |

## 1 Mục đích phân công

Báo cáo chia toàn bộ đề án thành năm gói công việc có đầu ra, tiêu chí nghiệm thu và người review rõ ràng. Mỗi thành viên chịu trách nhiệm chính cho một mảng, đồng thời review chéo một mảng khác. Cách tổ chức này giúp nhóm chứng minh đóng góp cá nhân nhưng vẫn bảo đảm sản phẩm cuối cùng là một pipeline thống nhất.

Kết quả chung cần bàn giao gồm:

1. Converter đọc nuScenes-mini, chọn subset và chuyển LiDAR sang PCD XYZI.
2. Student Pack có point cloud và tối đa sáu camera nhưng không chứa ground truth.
3. Teacher Pack có cuboid chuẩn trong hệ tọa độ `LIDAR_TOP`.
4. Gói CVAT chia dữ liệu thành năm job gần cân bằng theo số cuboid.
5. Validator và scorer báo Import success, GT fidelity, tổng cuboid, đúng, thiếu và dư hoặc sai.
6. Web app, hướng dẫn sử dụng, báo cáo dự án và slide thuyết trình.

## 2 Nguyên tắc làm việc

- Mỗi hạng mục có đúng một người chịu trách nhiệm chính và ít nhất một người review.
- Không đưa dữ liệu nuScenes, Teacher Pack phát hành hoặc thông tin tài khoản lên Git công khai.
- Code converter chỉ được tích hợp khi lint, unit test và end to end test đạt.
- Mọi kết quả đo phải kèm run ID, cấu hình, số frame, tổng cuboid và commit Git.
- Thành viên báo tiến độ ngắn mỗi ngày; vướng mắc quá một ngày phải thông báo trưởng nhóm.
- Pull request phải nhỏ, có mô tả cách kiểm tra và bằng chứng đầu ra.

## 3 Phân công chi tiết

### 3.1 Vũ Đức Toàn 04068 Lead và Annotation Operations

**Năng lực nền:** Team Leadership, Image Annotation, Text Annotation, Video Annotation, Python, SQL và Robotics.

**Mục tiêu:** điều phối nhóm, chuẩn hóa quy trình gán nhãn và chịu trách nhiệm nghiệm thu bản phát hành.

**Công việc chính:**

- Chốt phạm vi, Definition of Done, backlog và lịch nghiệm thu.
- Xây quy tắc annotation, rubric, checklist pilot và tiêu chí review cuboid.
- Điều phối pull request, xử lý xung đột và xác nhận các module đã tích hợp.
- Tổ chức pilot năm job, tổng hợp phản hồi và phê duyệt release.
- Điều phối demo cuối và trả lời phần quy trình, giá trị giảng dạy.

**Đầu ra chịu trách nhiệm:** roadmap, rubric annotation, pilot report, release checklist, bản phát hành và demo end to end.

**Tiêu chí nghiệm thu:** phạm vi không trôi; 5/5 thành viên làm đúng chuẩn annotation; checklist release hoàn tất; demo chạy đúng kịch bản.

**Người review:** TV4 — Hoàng Quang Trường.

### 3.2 Nguyễn Đại 03072 Cloud DevOps và Web Delivery

**Năng lực nền:** Cloud DevOps, Frontend, hạ tầng dữ liệu, quản lý chất lượng dữ liệu, Computer Vision và tự động hóa quy trình.

**Mục tiêu:** bảo đảm dự án cài đặt, kiểm thử, đóng gói và triển khai ổn định trên môi trường mới.

**Công việc chính:**

- Duy trì GitHub Actions, môi trường Python và quy trình kiểm thử tự động.
- Viết setup script, kiểm tra dependency và đóng gói cấu hình chạy web app.
- Thiết kế lưu trữ artifact, đường dẫn dữ liệu và cơ chế không commit dữ liệu lớn.
- Phối hợp TV3 hoàn thiện frontend, cấu hình Streamlit và trải nghiệm tải file.
- Chuẩn bị hướng dẫn triển khai local, CVAT local và phương án triển khai demo.

**Đầu ra chịu trách nhiệm:** `.github/workflows/ci.yml`, `pyproject.toml`, cấu hình Streamlit, setup/deployment guide và quy tắc lưu trữ artifact.

**Tiêu chí nghiệm thu:** CI đạt trên Python 3.9 và 3.12; máy mới setup theo hướng dẫn; web app khởi động được; dữ liệu lớn và secret không vào Git.

**Người review:** TV3 — Nguyễn Thanh Sơn.

### 3.3 Nguyễn Thanh Sơn 03318 Computer Vision và Application

**Năng lực nền:** Backend, Frontend, Computer Vision, Communication, Image Annotation, Python, SQL và quản lý chất lượng dữ liệu.

**Mục tiêu:** biến pipeline kỹ thuật thành ứng dụng trực quan, bộ chấm dễ hiểu và phần demo có khả năng truyền đạt tốt.

**Công việc chính:**

- Phát triển backend và frontend cho Converter, Chấm bài và dashboard.
- Xây dựng scorer view, biểu đồ lớp và cách giải thích cuboid đúng, thiếu, dư hoặc sai.
- Phát triển camera/LiDAR visual QA và kiểm tra lớp bằng ngữ cảnh hình ảnh.
- Phối hợp TV5 kiểm tra calibration, related images và độ đúng hiển thị.
- Chuẩn bị kịch bản thuyết trình, nội dung demo và trả lời phần Computer Vision.

**Đầu ra chịu trách nhiệm:** `streamlit_app.py`, `src/m43_pack/web.py`, `scorer.py`, dashboard, visual QA và kịch bản trình bày.

**Tiêu chí nghiệm thu:** giao diện báo lỗi rõ; báo cáo chấm đủ số lượng và sai số; camera context đúng frame; demo hoàn thành trong thời lượng quy định.

**Người review:** TV5 — Đặng Hoàng Gia.

### 3.4 Hoàng Quang Trường 03347 Data Platform QA và Project Operations

**Năng lực nền:** Backend, Cloud DevOps, Data Quality, Frontend, Project Management, Python, SQL, hạ tầng dữ liệu và tự động hóa.

**Mục tiêu:** quản lý luồng dữ liệu nuScenes, tự động hóa kiểm tra chất lượng và hỗ trợ Lead theo dõi tiến độ.

**Công việc chính:**

- Phát triển loader, reverse index, lựa chọn subset mini và kiểm tra tính toàn vẹn dữ liệu.
- Kiểm tra asset, checksum, manifest và tính tái lập theo seed.
- Xây validator, báo cáo QA, E2E test và automation cho dữ liệu.
- Theo dõi sprint, issue, rủi ro dữ liệu và trạng thái nghiệm thu.
- Phối hợp TV2 về hạ tầng, lưu trữ và kiểm tra môi trường triển khai.

**Đầu ra chịu trách nhiệm:** `nuscenes.py`, phần data trong `builder.py` và `web.py`, `validator.py`, data card, QA report và sprint checklist.

**Tiêu chí nghiệm thu:** cùng seed tạo cùng subset; asset và checksum hợp lệ; validator báo Import success 100%; backlog và rủi ro được cập nhật.

**Người review:** TV2 — Nguyễn Đại.

### 3.5 Đặng Hoàng Gia 03065 3D LiDAR và CVAT Technical Lead

**Năng lực nền:** 3D/LiDAR Annotation, Annotation Tooling, Data Pipeline, Python, SQL, hạ tầng dữ liệu, automation, Data Quality, Robotics và Computer Vision.

**Mục tiêu:** chịu trách nhiệm lõi kỹ thuật 3D từ cuboid nuScenes đến gói CVAT có point cloud, camera và calibration.

**Công việc chính:**

- Cài đặt phép biến đổi Global sang Ego sang `LIDAR_TOP`, quaternion và yaw.
- Chuyển LiDAR năm trường sang PCD binary XYZI.
- Đóng gói point cloud, sáu related images, intrinsic và extrinsic camera.
- Xây CVAT exporter, danh sách nhãn, assignments và Teacher Pack.
- Viết unit test geometry, fidelity test và kiểm tra trực quan cuboid trong CVAT.
- Hỗ trợ TV1 xây quy tắc annotation và xử lý lỗi công cụ gán nhãn.

**Đầu ra chịu trách nhiệm:** `geometry.py`, `cvat.py`, phần box trong `builder.py`, Teacher Pack, CVAT ZIP, calibration và test hình học.

**Tiêu chí nghiệm thu:** cuboid đúng hệ tọa độ; quaternion hợp lệ; PCD và camera import đúng; GT fidelity cấu trúc đạt 100%; duyệt trực quan không phát hiện lệch frame.

**Người review:** TV1 — Vũ Đức Toàn.

## 4 Ma trận trách nhiệm RACI

Quy ước: **A** chịu trách nhiệm cuối, **R** trực tiếp thực hiện, **C** tham vấn hoặc review, **I** được thông báo.

| Hạng mục | TV1 | TV2 | TV3 | TV4 | TV5 |
|---|:---:|:---:|:---:|:---:|:---:|
| Phạm vi, annotation và release | A/R | I | C | C | C |
| CI, môi trường và triển khai web | C | A/R | C | C | I |
| Web app, scorer và visual QA | C | C | A/R | C | C |
| Loader mini và validator | C | C | I | A/R | C |
| Geometry, PCD và CVAT ZIP | C | I | C | C | A/R |
| Hướng dẫn và báo cáo | A | C | R | C | C |
| Pilot và nghiệm thu cuối | A/R | C | C | R | R |

## 5 Kế hoạch thực hiện bốn tuần

| Tuần | TV1 | TV2 | TV3 | TV4 | TV5 | Mốc nghiệm thu |
|---|---|---|---|---|---|---|
| 1 | Scope, rubric, pilot plan | CI, môi trường, storage | Wireframe app, scorer design | Schema và loader mini | Geometry, PCD, CVAT spec | Kiến trúc và owner được duyệt |
| 2 | Điều phối tích hợp | Packaging và web delivery | Converter UI, scoring view | Subset, validator, data card | Transform, Teacher Pack, exporter | Build được 10 đến 20 frame |
| 3 | Pilot annotation | Automation và deploy thử | Visual QA, dashboard, demo | E2E, QA report, sprint tracking | Task CVAT, calibration, fidelity | Import và fidelity đạt mục tiêu |
| 4 | Release và demo cuối | Chốt CI và deployment guide | Báo cáo, slide, trình bày | Data QA và checklist nghiệm thu | Chốt converter và test 3D | CI xanh và bàn giao đầy đủ |

Khối lượng dự kiến là 32 giờ cho mỗi thành viên trong bốn tuần. Đây là định mức lập kế hoạch; nhóm cập nhật lại theo bằng chứng công việc thực tế.

## 6 Cơ chế phối hợp và review chéo

| Sản phẩm | Người làm | Người review | Bằng chứng bắt buộc |
|---|---|---|---|
| Lead, rubric và release | TV1 | TV4 | Backlog, pilot report và release checklist |
| CI và triển khai web | TV2 | TV3 | Workflow xanh và setup trên máy mới |
| Web app, scorer và visual QA | TV3 | TV5 | Demo, scoring report và camera context |
| Loader mini và validator | TV4 | TV2 | Config, token, checksum và QA report |
| Geometry, CVAT ZIP và GT | TV5 | TV1 | Unit test, task import và duyệt cuboid |

Nhóm họp planning 30 phút đầu tuần, cập nhật ngắn hằng ngày và demo nội bộ cuối tuần. Khi review, người kiểm tra phải chạy lại lệnh hoặc thao tác được mô tả thay vì chỉ đọc code.

## 7 Chỉ số đánh giá theo thành viên

| Thành viên | Chỉ số chính | Mục tiêu |
|---|---|---|
| TV1 | Điều phối và annotation | Pilot hoàn tất; rubric thống nhất; release checklist đạt |
| TV2 | CI và triển khai | Workflow xanh; máy mới setup được; artifact không lộ secret |
| TV3 | Ứng dụng và visual QA | Báo cáo chấm rõ; camera đúng frame; demo trong 10 phút |
| TV4 | Dữ liệu và chất lượng | Asset đúng checksum; Import success 100%; E2E đạt |
| TV5 | Lõi 3D và CVAT | Box hợp lệ; GT fidelity 100%; CVAT import và hiển thị đúng |

## 8 Cách ghi nhận đóng góp cá nhân

Mỗi thành viên lưu bằng chứng theo tuần gồm commit hoặc pull request, issue đã xử lý, file đầu ra, kết quả test và nội dung đã review cho người khác. Cuối dự án, nhóm dùng các bằng chứng này để xác nhận tỷ lệ đóng góp thay vì chỉ dựa trên số commit.

| Tiêu chí | Trọng số |
|---|---:|
| Hoàn thành đúng deliverable | 30% |
| Chất lượng kỹ thuật và kết quả kiểm thử | 25% |
| Tiến độ và tính chủ động | 15% |
| Review chéo và phối hợp nhóm | 15% |
| Tài liệu và khả năng trình bày | 15% |

## 9 Checklist nghiệm thu cuối

- [ ] Student Pack không chứa ground truth.
- [ ] Teacher Pack có đủ nhãn theo sample token.
- [ ] PCD và camera import, hiển thị đúng trong CVAT.
- [ ] Năm job bao phủ toàn bộ frame và có khối lượng gần cân bằng.
- [ ] Import success và GT fidelity được ghi trong báo cáo run.
- [ ] Bộ chấm báo tổng cuboid, đúng, thiếu và dư hoặc sai.
- [ ] Unit test, end to end test và CI đạt trên Python 3.9 và 3.12.
- [ ] Hướng dẫn sinh viên và giảng viên đã được người khác chạy thử.
- [ ] Báo cáo, slide và lời thoại thống nhất số liệu.
- [ ] Repository không chứa dữ liệu nuScenes hoặc thông tin nhạy cảm.

## 10 Kết luận

Phương án phân công bám vào năng lực thực tế của đội ngũ. TV1 điều phối và chuẩn hóa annotation; TV2 phụ trách Cloud DevOps và triển khai; TV3 phát triển ứng dụng, Computer Vision và phần trình bày; TV4 quản lý nền tảng dữ liệu, QA và tiến độ; TV5 chịu trách nhiệm lõi 3D LiDAR và CVAT. Sản phẩm chỉ hoàn tất khi pipeline chạy end to end, các chỉ số đạt mục tiêu, tài liệu đủ để người khác tái lập và mỗi thành viên có bằng chứng đóng góp rõ ràng.
