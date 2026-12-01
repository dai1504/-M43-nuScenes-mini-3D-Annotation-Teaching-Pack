# Hướng dẫn bài thực hành 3D cuboid

## Mục tiêu học tập

Sau bài này, sinh viên có thể giải thích hệ tọa độ LiDAR, tạo cuboid vừa khít vật thể,
chọn đúng lớp và kiểm tra annotation bằng nhiều góc nhìn.

## Phiên bản cho sinh viên (60–90 phút)

1. Đọc `student/manifest.json`, kiểm tra một file bằng SHA-256.
2. Import point cloud `.bin` dưới dạng float32 `[x, y, z, intensity, ring]` theo định
   dạng nuScenes (nếu công cụ chỉ dùng 4 trường, bỏ trường `ring` trong adapter import).
3. Với mỗi frame được giao, gán ít nhất: 3 xe, 1 người đi bộ và 1 đối tượng khác nếu có.
4. Cuboid phải bao sát point cluster; yaw theo trục dọc vật thể; không suy đoán hộp khi
   không đủ bằng chứng.
5. Xuất nhãn về cùng schema teacher và nộp file cùng ảnh chụp top/front view.

Checklist trước khi nộp: đúng frame `LIDAR_TOP`; đơn vị mét; yaw radian; size dương;
không đổi `width,length,height`; class hợp lệ; không trùng hộp.

## Phiên bản cho giảng viên

Chỉ chia sẻ thư mục `student/`. Giữ `teacher/` ngoài kênh sinh viên. Trước buổi học chạy:

```bash
m43-pack validate --pack-dir pack
```

Mở 2 frame dễ và 1 frame khó để demo. Không đưa token đáp án lên slide công khai. Sau
khi chấm, có thể công bố một phần teacher label để thảo luận sai khác.

### Tạo task CVAT 3D

Chuẩn bị file upload:

```bash
m43-pack export-cvat --pack-dir pack --output artifacts/m43-student-cvat.zip --job-count 5
```

Trong CVAT, tạo task mới, dán nội dung `artifacts/m43-student-cvat-labels.json` vào
phần Labels → Raw, rồi upload ZIP làm dữ liệu task. Xác nhận giao diện mở ở chế độ 3D,
frame đầu có point cloud và công cụ Cuboid xuất hiện. Chia 80 frame thành năm job, mỗi
thành viên phụ trách 16 frame; giảng viên giữ riêng `pack/teacher`.

Nếu phiên bản CVAT không nhận trường `type` trong Labels → Raw, tạo thủ công 11 label
theo danh sách trong file và giới hạn Label shape thành Cuboid.

## Rubric 100 điểm

| Tiêu chí | Điểm |
|---|---:|
| import đúng và đủ frame | 15 |
| tâm/kích thước cuboid | 30 |
| hướng yaw | 20 |
| class và instance consistency | 15 |
| xử lý che khuất/điểm thưa | 10 |
| định dạng xuất, bằng chứng và giải thích | 10 |

Gợi ý chấm định lượng sau MVP: ghép box cùng lớp bằng center distance/3D IoU, sau đó
báo precision/recall, lỗi tâm, lỗi kích thước và lỗi yaw. Không dùng riêng IoU để đánh
giá vật thể nhỏ/điểm thưa.

## Pilot

Chọn 2 người chưa tham gia viết converter. Ghi lại thời gian setup, lỗi import, câu hỏi
về coordinate frame và thời gian hoàn thành 5 box. Mọi lỗi khiến cả hai người cùng mắc
phải được sửa trong tài liệu hoặc tooling trước release.

