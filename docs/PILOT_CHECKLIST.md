# Checklist vận hành pilot M43

## Trước buổi gán nhãn

- [ ] Trưởng nhóm chạy `m43-pack validate --pack-dir pack`; kết quả phải `ok: true`.
- [ ] Tạo CVAT task bằng `artifacts/m43-student-cvat.zip`.
- [ ] Thêm 11 nhãn từ `artifacts/m43-student-cvat-labels.json`.
- [ ] Đặt segment size bằng 16 để tạo đúng 5 job.
- [ ] Đối chiếu job/member bằng `artifacts/m43-student-cvat-assignments.csv`.
- [ ] Mở thử frame đầu, tạo rồi xóa một cuboid để xác nhận quyền ghi.
- [ ] Không chia sẻ `pack/teacher` cho người gán nhãn.

## Phân công

| Thành viên | Vai trò chính | Job | Frame trong CVAT | Khối lượng GT ước tính* |
|---|---|---:|---:|---:|
| TV1 — Vũ Đức Toàn | Lead và Annotation Operations | 1 | 0–15 | 726 box |
| TV2 — Nguyễn Đại | Cloud DevOps và Web Delivery | 2 | 16–31 | 726 box |
| TV3 — Nguyễn Thanh Sơn | Computer Vision và Application | 3 | 32–47 | 724 box |
| TV4 — Hoàng Quang Trường | Data Platform và QA | 4 | 48–63 | 721 box |
| TV5 — Đặng Hoàng Gia | 3D LiDAR và CVAT | 5 | 64–79 | 722 box |

\* Chỉ trưởng nhóm dùng số lượng này để cân bằng công việc; không dùng làm gợi ý số
box bắt buộc cho annotator.

## Trong buổi gán nhãn

- [ ] Mỗi người hoàn thành hai frame đầu và yêu cầu reviewer duyệt trước khi tiếp tục.
- [ ] Ghi lỗi theo ba nhóm: dữ liệu/import, hướng dẫn, thao tác CVAT.
- [ ] Dùng đúng lớp `other` nếu đối tượng không thuộc 10 lớp detection còn lại.
- [ ] Lưu tiến độ sau mỗi frame; không sửa job của thành viên khác.
- [ ] Reviewer kiểm tra tâm, kích thước, yaw và class trên ít nhất 20% frame.

## Cổng nghiệm thu

- [ ] Cả 80 frame ở trạng thái hoàn thành.
- [ ] Không có cuboid kích thước bằng 0, class rỗng hoặc nằm ngoài point cluster rõ rệt.
- [ ] Mỗi job được một người khác review chéo.
- [ ] Export annotation từ CVAT và lưu tên có ngày/commit dự án.
- [ ] Trưởng nhóm giữ bản export, teacher pack và báo cáo QA ở nơi hạn chế quyền truy cập.
- [ ] Tổng hợp thời gian/frame, lỗi thường gặp và thay đổi cần làm trước release.

## Quy tắc review chéo

TV1 → TV4 → TV2 → TV3 → TV5 → TV1. Mũi tên chỉ người review công việc của thành viên đứng trước; người review không tự duyệt job mình làm.

