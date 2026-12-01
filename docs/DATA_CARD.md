# Data card — M43 teaching subset

## Nguồn và giấy phép

Pack được sinh từ **nuScenes v1.0-mini**. Repository không chứa hoặc phân phối lại
sensor data. Người dùng phải tải từ trang nuScenes, đồng ý Terms of Use và chỉ dùng
theo giấy phép phù hợp; trang chính thức mô tả dữ liệu miễn phí cho mục đích phi thương
mại.

## Cách tạo subset

- Nguồn: các annotated keyframe có `LIDAR_TOP`.
- Mặc định: chọn tối đa 80 sample bằng seed 43; có thể giới hạn theo `scene_names`.
- Dữ liệu học: point cloud gốc và token/timestamp/checksum.
- Ground truth: cuboid nuScenes được đổi từ global sang hệ LiDAR.
- `metadata.json` ghi số sample, số box và phân bố lớp thực tế của lần build.

## Mục đích phù hợp

Giảng dạy coordinate frame, thao tác point cloud và annotation cuboid 3D. Pack không
được thiết kế để benchmark model, suy luận an toàn xe tự hành hoặc đại diện cho toàn bộ
phân bố nuScenes.

## Hạn chế

Mini split nhỏ, không cân bằng lớp và chỉ bao phủ một số cảnh Boston/Singapore. Point
cloud thưa làm box của vật thể xa khó quan sát. Ground truth kế thừa sai số/qui ước của
nuScenes; validator cấu trúc không thay thế kiểm tra trực quan.

## Kiểm tra trước khi phát hành

Ghi lại commit/config, chạy unit + E2E test, build với `asset_mode=copy`, chạy validator,
kiểm tra trực quan ít nhất 20 frame và xác nhận artifact student không chứa teacher
labels.

