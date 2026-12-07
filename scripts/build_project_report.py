from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "deliverables" / "M43_Project_Report.docx"
CAMERA = ROOT / "data" / "nuscenes" / "samples" / "CAM_FRONT" / "n008-2018-09-18-14-35-12-0400__CAM_FRONT__1537295958162404.jpg"

NAVY = "183153"
PALE_BLUE = "EAF2F8"
PALE_GRAY = "F5F7F9"
GRID = "D9D9D9"
BLACK = RGBColor(0, 0, 0)
BODY = RGBColor(45, 55, 66)
MUTED = RGBColor(92, 105, 117)


def set_cell_fill(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), color)


def set_cell_margins(cell, top=110, start=120, bottom=110, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = qn(f"w:{edge}")
        node = borders.find(tag)
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "6")
        node.set(qn("w:color"), GRID)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_run_font(run, name="Arial", size=None, bold=None, color=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Trang ")
    set_run_font(run, size=9, color=MUTED)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    paragraph._p.append(fld)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    p.add_run(text)
    return p


def add_body(doc, text, bold_lead=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.line_spacing = 1.15
    if bold_lead and text.startswith(bold_lead):
        lead = p.add_run(bold_lead)
        set_run_font(lead, size=10.8, bold=True, color=BODY)
        rest = p.add_run(text[len(bold_lead):])
        set_run_font(rest, size=10.8, color=BODY)
    else:
        run = p.add_run(text)
        set_run_font(run, size=10.8, color=BODY)
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.1
        run = p.add_run(item)
        set_run_font(run, size=10.5, color=BODY)


def add_table(doc, headers, rows, widths=None, center_cols=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    header = table.rows[0]
    set_repeat_table_header(header)
    for idx, text in enumerate(headers):
        cell = header.cells[idx]
        cell.text = ""
        set_cell_fill(cell, NAVY)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(text))
        set_run_font(r, size=9.5, bold=True, color=RGBColor(255, 255, 255))
    for row_index, values in enumerate(rows):
        row = table.add_row()
        for col_index, value in enumerate(values):
            cell = row.cells[col_index]
            cell.text = ""
            set_cell_fill(cell, PALE_BLUE if row_index % 2 else "FFFFFF")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center_cols and col_index in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(value))
            set_run_font(r, size=9.2, color=BODY)
    if widths:
        for row in table.rows:
            for idx, width in enumerate(widths):
                row.cells[idx].width = Inches(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def page_break(doc):
    doc.add_page_break()


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.78)
    section.right_margin = Inches(0.78)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10.8)
    normal.font.color.rgb = BODY
    for level, size in ((1, 17), (2, 13), (3, 11.5)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        style.paragraph_format.space_after = Pt(5)

    title_style = doc.styles["Title"]
    title_style.font.name = "Arial"
    title_style._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    title_style._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    title_style.font.size = Pt(28)
    title_style.font.bold = True
    title_style.font.color.rgb = BLACK

    footer = section.footer
    add_page_number(footer.paragraphs[0])

    # Cover
    doc.add_paragraph().paragraph_format.space_after = Pt(42)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("M43")
    set_run_font(r, size=15, bold=True, color=RGBColor(37, 99, 235))
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("Báo cáo dự án nuScenes sang CVAT 3D")
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_before = Pt(8)
    subtitle.paragraph_format.space_after = Pt(30)
    r = subtitle.add_run("3D Annotation Teaching Pack cho nhóm 5 thành viên")
    set_run_font(r, size=14, color=MUTED)
    if CAMERA.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(CAMERA), width=Inches(6.7))
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cap.add_run("Ảnh CAM_FRONT trong bộ nuScenes dùng làm ngữ cảnh khi gán nhãn 3D")
        set_run_font(r, size=9, color=MUTED)
    doc.add_paragraph().paragraph_format.space_after = Pt(18)
    for line in ("Dữ liệu: nuScenes Mini (v1.0-mini)", "Công cụ gán nhãn: CVAT 3D", "Ngày hoàn thiện: 07 tháng 12 năm 2026"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line)
        set_run_font(r, size=10.5, color=BODY)

    page_break(doc)
    add_heading(doc, "Tóm tắt dự án", 1)
    add_body(doc, "Dự án M43 xây dựng một hệ thống chuẩn bị học liệu gán nhãn cuboid 3D từ nuScenes. Hệ thống chuyển point cloud LiDAR sang PCD XYZI, ghép tối đa sáu ảnh camera có calibration, tạo riêng Student Pack và Teacher Pack, chia dữ liệu thành năm job và chấm bài bằng ground truth.")
    add_body(doc, "Kết quả chính. Lần chạy đã kiểm chứng trên 10 keyframe tạo 123 cuboid chuẩn, 60 ảnh camera và 346.976 điểm LiDAR. Import success đạt 100% và GT fidelity đạt 100%. Task mẫu số 33 trên CVAT hiển thị point cloud cùng related images.", bold_lead="Kết quả chính.")
    add_heading(doc, "Các đầu ra", 2)
    add_bullets(doc, [
        "Student CVAT ZIP chứa PCD XYZI và camera, không chứa ground truth.",
        "Teacher Pack chứa nhãn chuẩn trong hệ tọa độ LIDAR_TOP.",
        "Converter, 3D QA Studio, Tracking Lab, CVAT Sync và scorer dùng chung một pipeline.",
        "Hướng dẫn, báo cáo Word và bộ slide HTML động chạy độc lập trên trình duyệt.",
    ])
    add_heading(doc, "Mục lục", 2)
    toc_rows = [
        ("1", "Bài toán và phạm vi", "3"), ("2", "Kiến trúc và dữ liệu", "4"),
        ("3", "Các thành phần đã triển khai", "5"), ("4", "Kết quả kiểm chứng", "6"),
        ("5", "Phân công và kế hoạch", "7"), ("6", "Hướng dẫn vận hành", "8"),
        ("7", "Đánh giá, rủi ro và kết luận", "9"),
    ]
    add_table(doc, ["Mục", "Nội dung", "Trang"], toc_rows, [0.65, 5.25, 0.65], {0, 2})

    page_break(doc)
    add_heading(doc, "1 Bài toán và phạm vi", 1)
    add_heading(doc, "1.1 Yêu cầu đầu ra", 2)
    add_body(doc, "Đề án yêu cầu folder cho sinh viên, folder cho giảng viên, converter và instructions. Hai chỉ số bắt buộc là Import success và GT fidelity. Nhóm bổ sung scorer để giáo viên biết tổng cuboid, số đã nộp, số ghép đúng, số thiếu, số dư hoặc sai và các sai số hình học.")
    add_table(doc, ["Đầu ra", "Mục đích", "Cơ chế bảo vệ"], [
        ("Student Pack", "Dữ liệu import vào CVAT", "Không chứa GT"),
        ("Teacher Pack", "Đáp án hướng dẫn và chấm", "Chỉ giảng viên giữ"),
        ("Converter", "Chuyển nuScenes sang PCD cùng camera", "Seed và báo cáo run"),
        ("Instructions", "Thiết lập, gán nhãn, nộp và chấm", "Checklist trước phát hành"),
    ], [1.25, 3.4, 1.9], {0})
    add_heading(doc, "1.2 Phạm vi dữ liệu", 2)
    add_body(doc, "Phạm vi chấm của đề án sử dụng metadata v1.0-mini, keyframe LIDAR_TOP, sáu camera và ground truth tương ứng. Mọi số liệu trong báo cáo lấy từ subset nuScenes-mini đã kiểm chứng.")
    add_body(doc, "MVP tập trung vào keyframe LIDAR_TOP và cuboid 3D. Tracking nối observation bằng instance_token và phát hiện ID switch; dự án chưa nội suy sweep, chưa fusion radar và không huấn luyện mô hình.")
    add_heading(doc, "1.3 Người dùng", 2)
    add_bullets(doc, [
        "Người chuẩn bị học liệu chọn subset và tạo teaching pack.",
        "Sinh viên import Student ZIP, gán cuboid và xuất bài nộp.",
        "Giảng viên giữ Teacher Pack, theo dõi tiến độ và chạy bộ chấm.",
        "Người phụ trách QA xác nhận asset, checksum, schema và hiển thị trong CVAT.",
    ])

    page_break(doc)
    add_heading(doc, "2 Kiến trúc và dữ liệu", 1)
    add_heading(doc, "2.1 Luồng xử lý", 2)
    add_table(doc, ["Bước", "Đầu vào", "Xử lý", "Đầu ra"], [
        ("1", "Metadata", "Reverse index và chọn subset", "Danh sách sample xác định"),
        ("2", "LIDAR_TOP .bin", "Đổi năm trường sang PCD XYZI", "Point cloud cho CVAT"),
        ("3", "6 camera", "Ghép related images và calibration", "Ngữ cảnh hình ảnh"),
        ("4", "Annotation global", "Global sang Ego sang LiDAR", "Teacher ground truth"),
        ("5", "Pack", "Validate và chia job", "Báo cáo và assignments"),
    ], [0.55, 1.35, 2.9, 1.8], {0})
    add_heading(doc, "2.2 Biến đổi tọa độ", 2)
    add_body(doc, "Tâm cuboid được đưa từ hệ global sang ego, sau đó từ ego sang LIDAR_TOP. Phép quay dùng nghịch đảo quaternion của ego pose và calibrated sensor. Kích thước giữ thứ tự width, length, height; đơn vị mét và yaw dùng radian.")
    eq = doc.add_paragraph()
    eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    eq.paragraph_format.space_before = Pt(7)
    eq.paragraph_format.space_after = Pt(7)
    r = eq.add_run("p_ego = R_ego^-1 (p_global - t_ego)\np_lidar = R_lidar^-1 (p_ego - t_lidar)")
    set_run_font(r, name="Courier New", size=10.5, color=BLACK)
    add_heading(doc, "2.3 Tách Student và Teacher", 2)
    add_body(doc, "Student ZIP chứa PCD, camera và metadata import. Teacher Pack chứa các file nhãn theo sample token. Việc tách hai artifact ngăn sinh viên truy cập đáp án và cho phép giảng viên dùng đúng ground truth của từng run.")

    page_break(doc)
    add_heading(doc, "3 Các thành phần đã triển khai", 1)
    add_heading(doc, "3.1 Converter", 2)
    add_bullets(doc, [
        "Nhận trực tiếp archive .tgz, .tar.gz, .tar hoặc .zip và tự nhận diện metadata v1.0-*.",
        "Chọn scene, số frame, seed; hỗ trợ ngẫu nhiên, liên tiếp và Smart Curriculum.",
        "Tạo PCD binary XYZI phù hợp CVAT 3D.",
        "Xuất tối đa sáu camera cho mỗi frame cùng intrinsic và extrinsic.",
        "Cân bằng năm job theo số ground-truth cuboid thay vì chỉ chia đều số frame.",
    ])
    add_heading(doc, "3.2 Web app", 2)
    add_body(doc, "Web app chỉ giữ sáu công cụ thao tác: Converter, 3D QA Studio, Tracking Lab, GT Compare, Chấm bài và CVAT Sync. Nội dung nhóm, hướng dẫn, báo cáo và thuyết trình nằm trong hồ sơ bàn giao. Studio hiển thị point cloud cùng wireframe cuboid, tính point support, xếp hàng đợi P0–P3 và dùng Release Gate trước khi phát hành.")
    add_heading(doc, "3.3 Tích hợp CVAT", 2)
    add_body(doc, "Task mẫu số 33 đã import PCD và related images. CVAT Sync dùng SDK chính thức để tạo project, task, 11 label, segment_size gần năm job, upload Student ZIP và lấy annotation về chấm tự động. Gói thử nghiệm có 10 frame và 60 ảnh camera.")
    add_heading(doc, "3.4 Validator và scorer", 2)
    add_body(doc, "Validator kiểm tra file, checksum, quan hệ manifest, kích thước cuboid và quaternion. Scorer ghép cuboid cùng lớp theo khoảng cách tâm rồi báo precision, recall, sai số tâm, kích thước và yaw. Tracking Lab dùng instance_token để vẽ quỹ đạo và phát hiện ID switch.")

    page_break(doc)
    add_heading(doc, "4 Kết quả kiểm chứng", 1)
    add_body(doc, "Bảng dưới đây dùng dữ liệu từ run 20261130-142140-7b6f90. Đây là kết quả chạy thật của pipeline, không phải số mục tiêu.")
    add_table(doc, ["Chỉ số", "Kết quả", "Ý nghĩa"], [
        ("Keyframe", "10", "Point cloud được chọn"),
        ("Điểm LiDAR", "346.976", "Tổng điểm sau chuyển đổi"),
        ("Ảnh camera", "60", "Sáu kênh cho mỗi frame"),
        ("Cuboid GT", "123", "Nhãn chuẩn trong Teacher Pack"),
        ("Số lớp", "11", "Danh sách label cho CVAT"),
        ("Job", "5", "Phân công nhóm"),
        ("Cuboid theo job", "25, 25, 25, 24, 24", "Khối lượng gần cân bằng"),
        ("Import success", "100%", "Asset tồn tại và khớp checksum"),
        ("GT fidelity", "100%", "Cuboid qua kiểm tra schema và hình học"),
        ("Unit test", "12/12", "Geometry, pack, QA, tracking và curriculum"),
    ], [1.65, 1.5, 3.5], {1})
    add_heading(doc, "4.1 Phân bố lớp", 2)
    add_table(doc, ["Lớp", "Cuboid"], [
        ("car", "59"), ("traffic_cone", "34"), ("bus", "10"),
        ("construction_vehicle", "10"), ("truck", "10"),
    ], [4.8, 1.2], {1})
    add_heading(doc, "4.2 Cách diễn giải", 2)
    add_body(doc, "Import success 100% cho biết pack đầy đủ ở mức file và checksum. GT fidelity 100% cho biết cuboid hợp lệ về schema và hình học. Hai chỉ số này không tự chứng minh nhãn đúng về ngữ nghĩa hoặc bám chính xác cụm điểm, vì vậy duyệt trực quan trong CVAT vẫn là cổng phát hành bắt buộc.")

    add_heading(doc, "5 Phân công và kế hoạch", 1)
    add_heading(doc, "5.1 Nhóm 5 thành viên", 2)
    add_table(doc, ["Thành viên", "Vai trò", "Deliverable", "Review"], [
        ("Vũ Đức Toàn\n04068", "Lead và Annotation Ops", "Scope, rubric, pilot, release", "TV4"),
        ("Nguyễn Đại\n03072", "Cloud DevOps và Web", "CI, môi trường, đóng gói, triển khai", "TV3"),
        ("Nguyễn Thanh Sơn\n03318", "CV và Application", "Web, scorer, visual QA, demo", "TV5"),
        ("Hoàng Quang Trường\n03347", "Data Platform và QA", "Loader mini, validator, automation", "TV2"),
        ("Đặng Hoàng Gia\n03065", "3D LiDAR và CVAT", "Geometry, PCD, calibration, exporter", "TV1"),
    ], [1.55, 1.65, 2.85, 0.65], {3})
    add_heading(doc, "5.2 Kế hoạch triển khai", 2)
    add_table(doc, ["Giai đoạn", "Công việc", "Tiêu chí hoàn tất"], [
        ("Chuẩn bị", "Dữ liệu, schema, fixture, config", "App nhận diện dataset"),
        ("Converter", "Loader, transform, PCD, camera", "Tạo đủ hai pack"),
        ("Tích hợp", "Task CVAT, labels, assignments", "LiDAR và camera hiển thị"),
        ("Đánh giá", "Validator, scorer, pilot", "Có báo cáo định lượng"),
        ("Bàn giao", "Guide, report, slides", "Người khác chạy lại được"),
    ], [1.1, 3.0, 2.55], {0})
    add_body(doc, "Mỗi hạng mục có một owner và một reviewer. Converter không được phát hành nếu test hình học hoặc end-to-end chưa đạt.")

    add_heading(doc, "6 Hướng dẫn vận hành", 1)
    add_heading(doc, "6.1 Tạo Teaching Pack", 2)
    add_bullets(doc, [
        "Mở web app tại localhost:8501, chọn Converter và upload archive nuScenes TGZ hoặc ZIP.",
        "Chọn v1.0-mini, scene, số frame, năm job và seed 43.",
        "Bấm Khởi tạo Teaching Pack và đợi validator hoàn tất.",
        "Mở 3D QA Studio để xử lý cuboid Cần xem hoặc Lỗi; chỉ phát hành khi hai KPI đạt 100%.",
        "Tải riêng Student ZIP, Teacher Pack, labels, assignments và report.",
    ])
    add_heading(doc, "6.2 Tạo task CVAT", 2)
    add_bullets(doc, [
        "Trong CVAT Sync, chọn Student ZIP vừa tạo hoặc upload một Student CVAT ZIP.",
        "Nhập URL và token để app tạo project, task, 11 label rồi chia gần năm job.",
        "Mở job đầu tiên, kiểm tra point cloud và bật layout Related images.",
        "Đối chiếu camera với task mẫu số 33 nếu giao diện chỉ hiện LiDAR.",
        "Giao năm job theo assignments CSV và giữ riêng Teacher Pack.",
    ])
    add_heading(doc, "6.3 Chấm bài", 2)
    add_body(doc, "Bài nộp là ZIP chứa các file sample token JSON. Bộ chấm báo tổng GT, số đã vẽ, ghép đúng, thiếu và dư hoặc sai. Giáo viên đọc số lượng trước, sau đó dùng precision, recall và sai số hình học để giải thích chất lượng.")
    page_break(doc)
    add_heading(doc, "6.4 Kịch bản demo 10 phút", 2)
    add_table(doc, ["Thời gian", "Nội dung"], [
        ("0–1 phút", "Bài toán và bốn đầu ra bắt buộc"),
        ("1–3 phút", "Pipeline TGZ, chuyển hệ tọa độ và sáu công cụ"),
        ("3–6 phút", "3D QA, Tracking Lab và CVAT Sync"),
        ("6–8 phút", "Kết quả kiểm chứng và bộ chấm cuboid"),
        ("8–9 phút", "Phân công nhóm năm người"),
        ("9–10 phút", "Demo bốn thao tác, giới hạn và kết luận"),
    ], [1.25, 5.35], {0})

    page_break(doc)
    add_heading(doc, "7 Đánh giá, rủi ro và kết luận", 1)
    add_heading(doc, "7.1 Rủi ro", 2)
    add_table(doc, ["Rủi ro", "Tác động", "Giảm thiểu"], [
        ("Nhầm hệ tọa độ", "Cuboid lệch point cloud", "Unit test và duyệt CVAT"),
        ("Đảo kích thước", "Hộp sai hình học", "Schema cố định và validator"),
        ("Lộ Teacher Pack", "Mất giá trị bài tập", "Tách artifact và quyền truy cập"),
        ("Asset mini sai hoặc thiếu", "Frame không import", "Checksum và cổng phát hành 100%"),
        ("CVAT không hiện camera", "Khó nhận dạng lớp", "Related images và calibration"),
        ("GT hợp lệ nhưng sai nghĩa", "Đánh giá quá lạc quan", "QA trực quan và pilot"),
    ], [1.7, 2.1, 2.65], {0})
    add_heading(doc, "7.2 Hướng phát triển", 2)
    add_bullets(doc, [
        "Pilot với người không tham gia viết converter và đo thời gian setup.",
        "Duyệt trực quan nhiều scene và đa dạng điều kiện hơn.",
        "Bổ sung 3D IoU, kiểm tra lớp và báo cáo thời gian theo từng job.",
        "Mở rộng tracking sang nhiều chuỗi keyframe và điều kiện cảnh hơn.",
    ])
    add_heading(doc, "7.3 Kết luận", 2)
    add_body(doc, "Dự án đáp ứng yêu cầu về Student, Teacher, converter và instructions trên nuScenes-mini. Bản hoàn thiện tạo vòng đời khép kín từ upload archive, QA 3D, tracking, đồng bộ CVAT đến chấm bài; đồng thời chia năm job gần cân bằng và báo rõ cuboid đúng, thiếu, dư. Bước tiếp theo là pilot độc lập trong lớp học.")

    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
