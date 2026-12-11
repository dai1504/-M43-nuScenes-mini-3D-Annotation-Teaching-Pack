# M43 — nuScenes-mini 3D Annotation Teaching Pack

Dự án tạo một bộ bài thực hành gán nhãn **3D cuboid** từ `nuScenes-mini`:

- `student/`: point cloud LiDAR, sáu camera context và manifest không chứa ground truth;
- `teacher/`: nhãn chuẩn trong hệ tọa độ `LIDAR_TOP` để chấm và hướng dẫn;
- CLI chuyển đổi dữ liệu và kiểm tra hai chỉ số của đề: **Import success** và **GT fidelity**.

## Phạm vi MVP

Mỗi mẫu dùng keyframe của `LIDAR_TOP`. Mỗi cuboid gồm tâm `x,y,z` (m), kích thước
`width,length,height` (m), quaternion `w,x,y,z`, yaw (rad), lớp, instance token và số
điểm LiDAR. Dữ liệu gốc không được commit vào Git.

> nuScenes chỉ cho phép sử dụng miễn phí trong phạm vi phi thương mại. Mỗi thành viên
> phải tự tạo tài khoản, đồng ý điều khoản và tải dữ liệu từ trang chính thức.

## Chạy nhanh

Yêu cầu Python 3.9+ (devkit chính thức hiện kiểm thử Python 3.9 và 3.12).

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Giải nén dữ liệu để có cấu trúc:

```text
data/nuscenes/
├── samples/
├── sweeps/
├── maps/
└── v1.0-mini/
```

Sau đó:

```bash
m43-pack build --config config/example.json
m43-pack validate --pack-dir pack
m43-pack export-cvat --pack-dir pack --output artifacts/m43-student-cvat.zip --job-count 5
m43-pack score --teacher-dir pack/teacher --submission-dir submission
m43-pack simulate --teacher-dir pack/teacher \
  --assignments artifacts/m43-student-cvat-assignments.csv \
  --output-dir artifacts/simulation
python -m unittest discover -s tests -v
```

## Web app converter và chấm bài

Giao diện Streamlit gọi trực tiếp `builder`, `export-cvat`, `validator` và `scorer` của
dự án. Mỗi lần convert tạo một run độc lập trong `artifacts/web_runs/`, gồm Student
CVAT ZIP, Teacher Pack, danh sách nhãn, phân công job và báo cáo kiểm tra.

Web app tự quét các thư mục metadata `v1.0-*`, hiển thị số scene, keyframe và
annotation, đồng thời cho phép chọn một hoặc nhiều scene. Có hai cách lấy frame:
ngẫu nhiên phân tán theo seed hoặc liên tiếp theo thời gian. Phiên bản không có
ground truth sẽ được nhận diện và khóa thao tác tạo Teacher Pack.

> **Tệp lớn:** Converter không đặt trần riêng cho archive nuScenes và không giới hạn
> kích thước sau giải nén. Streamlit vẫn yêu cầu `server.maxUploadSize` dạng số,
> cấu hình repo là 65536 MB mỗi tệp. VPS cần đủ RAM và ổ đĩa vì Streamlit giữ file
> upload trong bộ nhớ. Có thể đặt mức phù hợp bằng cờ `--server.maxUploadSize`.

```bash
python3 -m pip install -e '.[app]'
python3 -m streamlit run streamlit_app.py
```

Sau đó mở `http://localhost:8501`. Web app có sáu công cụ: **Converter**, **3D QA
Studio**, **Tracking Lab**, **GT Compare**, **Chấm bài** và **CVAT Sync**. Converter
nhận trực tiếp file nuScenes `.tgz`, `.tar.gz`, `.tar` hoặc `.zip`, tự giải nén và
tìm metadata `v1.0-*`; các công cụ còn lại nhận Teaching Pack/Student ZIP bằng upload
thay vì yêu cầu nhập đường dẫn thư mục. 3D QA
Studio hiển thị point cloud cùng wireframe, tính lại số điểm trong cuboid và đánh dấu
Đạt, Cần xem hoặc Lỗi trước khi phát hành Teacher Pack. Tab Chấm bài nhận ZIP chứa
các file `<sample_token>.json` và trả về tổng GT, số đã vẽ, ghép đúng, còn thiếu, dư
hoặc sai, precision, recall và các sai số hình học.

Bốn nội dung quản trị nhóm, hướng dẫn, báo cáo và thuyết trình không đặt trong giao
diện công cụ. Bản hướng dẫn đầy đủ nằm trong [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md). Nội dung
báo cáo nằm trong [`docs/PROJECT_REPORT.md`](docs/PROJECT_REPORT.md), bản Word ở
`deliverables/M43_Project_Report.docx`. Bản thuyết trình chính là slide HTML động
[`deliverables/M43_Presentation.html`](deliverables/M43_Presentation.html), chạy độc
lập không cần CDN; bản PowerPoint được giữ làm phương án dự phòng tại
`deliverables/M43_Presentation.pptx`. Lời nói theo từng slide nằm trong
[`docs/PRESENTATION_SCRIPT.md`](docs/PRESENTATION_SCRIPT.md).

Trong slide HTML: dùng `←/→` hoặc Space để chuyển slide, `F` để toàn màn hình, `N`
để bật ghi chú người nói và `O` để xem tổng quan 12 slide.

Đổi `asset_mode` thành `copy` nếu cần đóng gói độc lập; `symlink` tiết kiệm dung lượng
trong lúc phát triển. Có thể điền `scene_names`, hoặc để rỗng và lấy mẫu xác định bằng
`seed`.

## Cấu trúc đầu ra

```text
pack/
├── metadata.json
├── student/
│   ├── manifest.json
│   ├── lidar/*.bin
│   └── cameras/<CAM_CHANNEL>/*.jpg
└── teacher/
    ├── manifest.json
    └── labels/<sample_token>.json
```

`validate` kiểm tra sự tồn tại và SHA-256 của point cloud, quan hệ 1–1 giữa hai
manifest, schema box, kích thước dương và quaternion đơn vị. Kết quả thành công cần:

```json
{"ok": true, "import_success": 1.0, "gt_fidelity": 1.0}
```

Lệnh `export-cvat` chuyển mỗi điểm nuScenes từ năm float
`[x,y,z,intensity,ring]` sang PCD binary XYZI và tạo ZIP theo cấu trúc
`pointcloud/ + related_images/` của CVAT. Mỗi frame có tối đa sáu ảnh camera kèm
intrinsic và phép biến đổi LiDAR → camera; Student ZIP vẫn không chứa ground truth.
File `*-labels.json` đi kèm chứa 11 nhãn cuboid dùng cho bài học.
Các frame được cân bằng theo số ground-truth box giữa năm job; file
`*-assignments.csv` ghi frame và sample token được giao cho từng thành viên nhưng không
làm lộ nhãn.

## CVAT cục bộ

CVAT Community `v2.82.0` được đặt tại `infrastructure/cvat` và phục vụ ở
<http://localhost:8080>. Trên Apple Silicon, chạy image amd64 bằng:

```bash
cd infrastructure/cvat
DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose up -d
docker compose ps
```

Nếu database đã có migration `0111_relatedfile_calibration_matrices` nhưng container
server vẫn là `v2.82.0`, cần đồng bộ phiên bản. Bản cài hiện tại dùng default chuỗi rỗng
cho hai cột calibration để giữ tương thích với model 2.82; không được xóa hai cột hoặc
volume database.

Dừng dịch vụ nhưng giữ nguyên tài khoản/task:

```bash
cd infrastructure/cvat
docker compose stop
```

Không chạy `docker compose down -v`, vì tùy chọn `-v` sẽ xóa các volume chứa database
và annotation.

Phân tích đề, kiến trúc, rủi ro và kế hoạch nhóm 5 người nằm trong
[`docs/PROJECT_PLAN.md`](docs/PROJECT_PLAN.md). Quy trình lab cho sinh viên và giảng
viên nằm trong [`docs/TEACHING_GUIDE.md`](docs/TEACHING_GUIDE.md).
Checklist chạy thử và phân việc cân bằng nằm trong
[`docs/PILOT_CHECKLIST.md`](docs/PILOT_CHECKLIST.md).
Phân công chi tiết theo năng lực, RACI, KPI cá nhân và cơ chế review chéo nằm trong
[`docs/TEAM_WORK_ASSIGNMENT_REPORT.md`](docs/TEAM_WORK_ASSIGNMENT_REPORT.md); bản Word
được xuất tại `deliverables/M43_Team_Work_Assignment_Report.docx`.
Quy trình pilot 10 frame chi tiết nằm trong
[`docs/PILOT_RUNBOOK.md`](docs/PILOT_RUNBOOK.md).
Định dạng bài nộp và cách chấm nằm trong
[`docs/SCORING_GUIDE.md`](docs/SCORING_GUIDE.md).
Quy trình tạo dữ liệu giả lập năm job nằm trong
[`docs/SIMULATION_GUIDE.md`](docs/SIMULATION_GUIDE.md).

## Public cloud demo

Video thao tác trực tiếp trên bản web app chạy với nuScenes-mini đã nạp trên VM:

- [Xem demo sản phẩm (2 phút 16 giây, thuyết minh tiếng Việt giọng Gia Huy)](deliverables/M43_Product_Demo_GiaHuy.mp4)
- [Phụ đề tiếng Việt](deliverables/M43_Product_Demo.srt)

Video minh họa chuyển đổi hai frame thành Teaching Pack, kiểm tra 3D QA,
tracking, chọn frame theo độ khó và đối chiếu Student–Teacher. Màn hình CVAT
Sync chỉ giới thiệu quy trình; video không tạo task CVAT thật.

Muốn chạy demo trên VM Google Cloud `e2-micro`, xem
[`docs/GCP_FREE_TIER.md`](docs/GCP_FREE_TIER.md). Installer tại
[`deploy/gcp-free/install.sh`](deploy/gcp-free/install.sh) bật chế độ demo,
giới hạn upload 32 MB và chạy Streamlit qua Nginx.

Ứng dụng đã được chuẩn bị cho Streamlit Community Cloud. Bản online dùng point cloud
mô phỏng nhỏ trong `demo_data/` để khách truy cập thử 3D QA mà không phát hành lại dữ
liệu nuScenes. Chức năng convert toàn bộ vẫn chạy cục bộ với bộ nuScenes-mini có bản quyền.

Thiết lập triển khai:

- Repository: `AI20K-Build-Phase-Cohort-5/A-056`
- Branch: `main`
- Entrypoint: `M43 — nuScenes-mini → 3D Annotation Teaching Pack/streamlit_app.py`
- Python: 3.12 hoặc mới hơn

Tính năng demo nổi bật:

- Upload Teaching Pack ZIP và kiểm tra cấu trúc an toàn trước khi giải nén.
- 3D QA Studio có point-support, bộ lọc cuboid và sáu camera đồng bộ.
- Viewer 3D duy nhất là **CVAT Style 3D**, có preset Perspective/Top/Front/Left, tô màu theo độ cao/cường độ, chỉnh cỡ điểm, nhãn cuboid và tooltip QA; 2D footprint được giữ riêng để kiểm tra kỹ thuật.
- QA Release Gate yêu cầu health score đạt chuẩn và xác nhận thủ công trước khi phát hành.
- Pack-wide Release Gate quét toàn bộ frame và phát hành chứng nhận tổng hợp.
- Difficulty Radar chấm độ khó cuboid theo khoảng cách, point support, kích thước và metadata drift.
- Smart Review Queue xếp P0–P3, giải thích lý do và đề xuất hành động cho reviewer.
- Tracking Lab nối cùng đối tượng bằng `instance_token`, vẽ quỹ đạo và phát hiện ID switch trong submission.
- Smart Frame Curriculum tạo bộ bài Dễ/Trung bình/Khó từ độ đa dạng lớp, che khuất và mật độ LiDAR.
- CVAT API Sync tạo project, 11 label cuboid, task, năm job và round-trip annotation về bộ chấm.
- Student–Teacher 3D Comparison chồng hai lớp cuboid, đánh dấu ghép đúng, thiếu và dư/sai.
- Tải Teaching Pack demo cùng submission template để thử ngay trên cloud.

## Nguồn chính thức

- [nuScenes tutorial](https://www.nuscenes.org/tutorials/nuscenes_tutorial.html)
- [nuScenes schema](https://www.nuscenes.org/nuscenes?sceneId=scene-0001&frame=0)
- [nuScenes devkit](https://github.com/nutonomy/nuscenes-devkit)

