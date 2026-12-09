# Chạy M43 trên Google Cloud Free Tier

## Phạm vi

Một VM Compute Engine `e2-micro` (1 GB RAM) đủ để trình diễn bộ dữ liệu mô phỏng
trong `demo_data/`: 3D QA, Tracking Lab, GT Compare và chấm bài nhỏ. Chế độ
`M43_FREE_TIER=1` ẩn uploader archive nuScenes ở tab Converter. Service giới hạn
upload còn **32 MB/tệp** và Teaching Pack giải nén tối đa **256 MB**. Giới hạn
upload áp dụng cho mọi uploader của app.

VM này không thích hợp để upload/giải nén nuScenes-mini 3,88 GB hoặc Trainval qua
Streamlit. Có thể truyền gói mini bằng `rsync`/SCP, giải nén vào `data/nuscenes`,
rồi convert thử vài frame. Giá trị `maxUploadSize = 65536` trong cấu hình repo dành
cho máy mạnh hơn; service Free Tier ghi đè bằng cờ `--server.maxUploadSize=32`.

## 1. Tạo VM

Trong Google Cloud Console → Compute Engine → VM instances → Create instance:

| Mục | Giá trị |
|---|---|
| Region | `us-central1`, `us-east1` hoặc `us-west1` |
| Machine type | `e2-micro` |
| OS | Ubuntu 24.04 LTS |
| Boot disk | `pd-standard`, tối đa 30 GB |
| Firewall | Cho phép HTTP (TCP 80) nếu muốn demo công khai |

Đặt budget alert trong Billing trước khi tạo. Free Tier chỉ miễn một số tài nguyên;
IPv4 công khai, dữ liệu truyền ra vượt quota và cấu hình ngoài bảng trên có thể bị
tính phí. Gói dùng thử có credit không đồng nghĩa với miễn phí vĩnh viễn.

## 2. Cài app qua SSH

Clone repo M43 riêng (hoặc repo nhóm rồi `cd` vào thư mục M43), sau đó:

```bash
git clone https://github.com/dai1504/-M43-nuScenes-mini-3D-Annotation-Teaching-Pack.git ~/m43-demo
cd ~/m43-demo
bash deploy/gcp-free/install.sh
```

Script cài Python, Nginx, tạo 2 GB swap trên ổ đĩa, cài dependency vào `.venv`,
và tạo service `m43-demo`. Có thể chạy lại script sau `git pull` để cập nhật app.
Không đặt dữ liệu nuScenes thật trong thư mục Git.

## 3. Kiểm tra

```bash
sudo systemctl status m43-demo --no-pager
curl -fsS http://127.0.0.1:8501/_stcore/health
sudo journalctl -u m43-demo -n 100 --no-pager
```

Nếu health endpoint trả `ok`, mở `http://<EXTERNAL_IP>` sau khi bật firewall HTTP.
Nginx chuyển tiếp đến Streamlit chỉ lắng nghe ở `127.0.0.1:8501`.

## 4. Giới hạn và bảo mật

- HTTP công khai chỉ dành cho demo không nhập mật khẩu hoặc CVAT token. Nếu dùng
  **CVAT Sync**, cấu hình domain và HTTPS trước khi nhập token.
- File upload, kết quả và swap nằm trên ổ VM. `artifacts/` không được Git theo dõi;
  hãy xóa bản thử cũ khi đầy ổ.
- Muốn convert nuScenes thật trên VM này, đưa dataset lên qua `rsync`/SCP rồi chọn
  **Dataset mặc định trên máy** và giới hạn số frame. Với cả bộ hoặc Trainval,
  dùng máy có RAM/ổ đĩa lớn hơn. Chế độ Free Tier vẫn hỗ trợ demo tích hợp khi
  chưa có dataset trên VM.

Tham khảo: [Google Cloud Free Tier](https://docs.cloud.google.com/free/docs/free-cloud-features),
[giá external IP](https://cloud.google.com/vpc/pricing),
[cách Streamlit lưu upload trong RAM](https://docs.streamlit.io/knowledge-base/using-streamlit/where-file-uploader-store-when-deleted).
