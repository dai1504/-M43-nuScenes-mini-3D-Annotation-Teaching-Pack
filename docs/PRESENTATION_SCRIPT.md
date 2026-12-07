# Kịch bản thuyết trình M43 — 10 phút

Deck chính: `deliverables/M43_Presentation.html`

Điều khiển: `←/→` hoặc Space để chuyển slide, `F` toàn màn hình, `N` ghi chú, `O` tổng quan.

## Slide 1 — Một bộ dữ liệu, hai vai trò, một vòng kiểm định (40 giây)

Nhóm em thực hiện M43: chuyển nuScenes-mini thành bộ học liệu cuboid 3D trên CVAT.
Điểm chính là tách rõ Student Pack và Teacher Pack, sau đó đưa kết quả qua QA và bộ
chấm trước khi phát hành.

## Slide 2 — Bài toán không chỉ là đổi định dạng (45 giây)

NuScenes lưu LiDAR, camera, pose và annotation trong nhiều bảng và nhiều hệ tọa độ.
Nếu chỉ copy file, cuboid sẽ lệch, camera không liên kết đúng và đáp án có thể bị lộ.
Vì vậy nhóm phải xử lý đồng thời hình học, đóng gói và bảo vệ ground truth.

## Slide 3 — Bốn đầu ra bắt buộc (35 giây)

Đề án yêu cầu Student, Teacher, converter và instructions. Nhóm bổ sung labels,
assignments và conversion report để toàn bộ quy trình có thể kiểm tra và tái lập.

## Slide 4 — Pipeline từ TGZ tới CVAT (55 giây)

Web app nhận trực tiếp TGZ hoặc ZIP, tự tìm metadata, chọn frame, đổi LiDAR sang PCD
XYZI và ghép sáu camera. Ground truth được chuyển Global → Ego → LIDAR_TOP rồi tách
khỏi gói Student.

## Slide 5 — Sáu công cụ trong web app (45 giây)

Giao diện chỉ giữ sáu công cụ thao tác: Converter, 3D QA, Tracking, GT Compare, Chấm
bài và CVAT Sync. Hướng dẫn, báo cáo và slide được chuyển sang hồ sơ bàn giao để web
app tập trung vào dữ liệu.

## Slide 6 — QA 3D trước khi phát hành (55 giây)

Viewer 3D cho phép xoay, zoom, đổi góc nhìn và kiểm tra point support. Difficulty
Radar và Smart Review Queue xếp cuboid P0–P3. Release Gate kết hợp kiểm tra tự động
với xác nhận của reviewer; KPI 100% không thay thế duyệt trực quan.

## Slide 7 — Tracking và chọn frame thông minh (50 giây)

Tracking Lab dùng instance_token để nối cùng một vật thể qua các frame, vẽ quỹ đạo và
phát hiện ID switch trong bài nộp. Smart Curriculum chọn frame Dễ, Trung bình hoặc
Khó dựa trên số vật thể, số lớp, che khuất và mật độ LiDAR.

## Slide 8 — CVAT API khép kín vòng đời (45 giây)

Một nút tạo project, task 3D, 11 label và gần năm job, rồi upload Student ZIP. Khi
annotation hoàn tất, app tải cuboid về, ánh xạ sample token và chấm tự động. Access
token chỉ tồn tại trong lần gọi hiện tại.

## Slide 9 — Kết quả có thể kiểm chứng (50 giây)

Run chính có 10 keyframe, 60 ảnh camera, 346.976 điểm LiDAR và 123 cuboid. Import
success và GT fidelity đều 100%; 12 trên 12 unit test đạt. Năm job có 25, 25, 25, 24
và 24 cuboid, cho thấy tải gần cân bằng.

## Slide 10 — Bộ chấm trả lời “thiếu bao nhiêu?” (45 giây)

Bộ chấm bắt đầu bằng tổng GT, số đã vẽ, ghép đúng, thiếu và dư hoặc sai. Sau đó mới
đưa precision, recall, sai số tâm, kích thước và yaw. Cách trình bày này giúp giáo viên
giải thích kết quả trực tiếp thay vì chỉ đưa một điểm tổng hợp.

## Slide 11 — Nhóm năm thành viên (40 giây)

Vũ Đức Toàn lead và vận hành annotation; Nguyễn Đại phụ trách DevOps và web delivery;
Nguyễn Thanh Sơn phụ trách computer vision, ứng dụng và trình bày; Hoàng Quang Trường
phụ trách data platform và QA; Đặng Hoàng Gia phụ trách 3D LiDAR và CVAT. Mỗi phần có
reviewer chéo.

## Slide 12 — Kết luận và demo (40 giây)

Dự án đã tạo vòng đời khép kín từ archive nuScenes đến CVAT và báo cáo chấm. Khi demo,
nhóm thực hiện bốn thao tác: upload archive, mở một frame QA 3D, xem tracking, rồi mở
báo cáo chấm. Giới hạn hiện tại là chưa nội suy sweep và chưa pilot trên lớp học thật.

## Checklist trước khi trình bày

- Mở sẵn slide HTML ở chế độ fullscreen và web app ở tab Converter.
- Chuẩn bị Teaching Pack demo, submission demo và CVAT task mẫu.
- Không upload Trainval trong lúc thuyết trình.
- Nếu mạng yếu, slide HTML vẫn chạy vì không phụ thuộc CDN.
- Phân công một người nói, một người điều khiển demo và một người dự phòng xử lý CVAT.

