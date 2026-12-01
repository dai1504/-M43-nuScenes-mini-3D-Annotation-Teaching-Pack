# Lời thuyết trình dự án M43

## Slide 1 - Giới thiệu

Nhóm em thực hiện đề tài chuyển dữ liệu nuScenes thành bộ học liệu gán nhãn cuboid 3D trên CVAT. Sản phẩm gồm dữ liệu Student, dữ liệu Teacher, converter, hướng dẫn sử dụng và bộ chấm.

## Slide 2 - Bài toán

NuScenes lưu LiDAR, camera và annotation theo nhiều bảng metadata và nhiều hệ tọa độ. CVAT cần point cloud theo định dạng có thể import và ảnh camera phải được liên kết đúng frame. Nhóm cần giải quyết chuyển đổi dữ liệu, bảo toàn ground truth và không làm lộ đáp án cho sinh viên.

## Slide 3 - Kiến trúc

Pipeline đọc metadata, chọn subset theo seed, chuyển cuboid từ Global qua Ego sang LIDAR_TOP, đổi LiDAR thành PCD XYZI và đóng gói sáu camera có calibration. Sau đó pipeline tách Student Pack và Teacher Pack rồi chạy validator.

## Slide 4 - Đầu ra

Student ZIP chứa point cloud và camera nhưng không có ground truth. Teacher Pack chứa nhãn chuẩn. Labels JSON tạo 11 lớp cuboid. Assignments CSV chia frame cho năm job. Conversion report lưu toàn bộ chỉ số của lần chạy.

## Slide 5 - Web app

Web app cho phép chọn Mini hoặc Trainval, scene, số frame, số job và seed. Sau khi chạy, app hiển thị số frame, số cuboid, Import success, GT fidelity, phân bố lớp và khối lượng từng thành viên.

## Slide 6 - CVAT

Nhóm đã tạo task mẫu số 33. Gói thử nghiệm có 10 point cloud và 60 ảnh camera, tương đương sáu camera mỗi frame. Khi chọn bố cục 3D có Related images, người gán nhãn có thể dùng LiDAR để đặt hình học và camera để xác định lớp.

## Slide 7 - Kết quả

Lần chạy đã kiểm chứng tạo 123 cuboid từ 10 keyframe và 346.976 điểm LiDAR. Import success đạt 100% và GT fidelity đạt 100%. Năm job nhận lần lượt 25, 25, 25, 24 và 24 cuboid.

## Slide 8 - Bộ chấm

Bộ chấm báo tổng GT, số sinh viên đã vẽ, số ghép đúng, số thiếu và số dư hoặc sai. Các cặp ghép đúng tiếp tục được đo sai số tâm, kích thước và yaw. Cách báo cáo này giúp giáo viên thấy ngay sinh viên thiếu bao nhiêu cuboid.

## Slide 9 - Nhóm 5 thành viên

TV1 phụ trách tích hợp. TV2 phụ trách dữ liệu. TV3 phụ trách hình học. TV4 phụ trách CVAT và QA. TV5 phụ trách tài liệu, UX và đánh giá. Mỗi deliverable có một người review chéo.

## Slide 10 - Kết luận

Dự án dùng CVAT làm công cụ gán nhãn và bổ sung phần còn thiếu của đề án: pipeline chuyển đổi tái lập, tách ground truth an toàn, chia tải theo dữ liệu và chấm bài định lượng. Giới hạn hiện tại là GT fidelity mới chứng minh tính hợp lệ cấu trúc và hình học, vì vậy nhóm vẫn duyệt trực quan trước khi phát hành.

