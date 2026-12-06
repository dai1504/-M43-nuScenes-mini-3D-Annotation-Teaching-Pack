# M43 pilot runbook — 10 frame

## Mục tiêu

Xác nhận năm thành viên có thể đăng nhập, mở point cloud, tạo cuboid theo cùng một quy
tắc và review chéo trước khi gán nhãn toàn bộ 80 frame.

## Phạm vi

Mỗi thành viên chỉ làm hai frame đầu trong job của mình. Danh sách cụ thể nằm trong
`artifacts/m43-pilot-plan.csv`. Không chuyển trạng thái toàn bộ job sang completed trong
giai đoạn pilot.

## Quy tắc annotation

1. Bắt đầu với đối tượng có point cluster rõ; không đoán vật thể không quan sát được.
2. Tâm cuboid nằm tại tâm hình học của đối tượng, không đặt tại tâm cụm điểm nhìn thấy.
3. Trục dài của cuboid theo hướng vật thể; kiểm tra yaw trong cửa sổ Top.
4. Kiểm tra chiều dài/rộng/cao lần lượt trong Top, Side và Front.
5. Dùng một trong 11 lớp đã cấu hình; dùng `other` khi không thuộc 10 lớp chính.
6. Không tạo hai cuboid cho cùng một đối tượng trong một frame.
7. Lưu sau mỗi frame.

## Definition of Done cho một frame

- Mọi đối tượng có đủ bằng chứng LiDAR đã được gán nhãn.
- Không có cuboid kích thước 0 hoặc nằm rõ ràng ngoài point cluster.
- Hướng cuboid đúng theo trục dọc đối tượng.
- Class được chọn nhất quán.
- Người review đã kiểm tra và ghi nhận lỗi nếu có.

## Review chéo

| Người làm | Vai trò pilot | Người review |
|---|---|---|
| TV1 — Vũ Đức Toàn | chuẩn annotation và điều phối | TV4 — Hoàng Quang Trường |
| TV2 — Nguyễn Đại | môi trường, quyền truy cập và upload | TV3 — Nguyễn Thanh Sơn |
| TV3 — Nguyễn Thanh Sơn | camera context, lớp và trải nghiệm app | TV5 — Đặng Hoàng Gia |
| TV4 — Hoàng Quang Trường | dữ liệu, checklist và chất lượng | TV2 — Nguyễn Đại |
| TV5 — Đặng Hoàng Gia | cuboid 3D, LiDAR và thao tác CVAT | TV1 — Vũ Đức Toàn |

Reviewer ghi tối đa ba lỗi quan trọng nhất theo các loại: `center`, `size`, `yaw`,
`class`, `missing`, `duplicate`, `tool/import`. Sau review, annotator sửa lỗi và bấm
Save; reviewer xác nhận lại.

## Biểu mẫu ghi lỗi

```text
Ngày:
Job / frame:
Annotator:
Reviewer:
Loại lỗi:
Mô tả:
Cách sửa:
Đã xác nhận lại: Có / Không
```

## Cổng chuyển sang full annotation

Chỉ bắt đầu 70 frame còn lại khi:

- 5/5 tài khoản đăng nhập được;
- 10/10 frame pilot đã lưu;
- mỗi thành viên đã được review ít nhất một frame;
- nhóm thống nhất cách đặt tâm, kích thước và yaw;
- không còn lỗi import hoặc lỗi hiển thị point cloud.

