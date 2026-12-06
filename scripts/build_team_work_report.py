from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "deliverables" / "M43_Team_Work_Assignment_Report.docx"

NAVY = "17365D"
PALE_BLUE = "EAF2F8"
GRID = "D9D9D9"
BLACK = RGBColor(0, 0, 0)
BODY = RGBColor(42, 51, 60)
MUTED = RGBColor(92, 103, 112)


def set_run_font(run, size=None, bold=None, color=BODY, name="Arial"):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    for key in ("ascii", "hAnsi", "eastAsia"):
        rpr.rFonts.set(qn(f"w:{key}"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def set_cell_fill(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), color)


def set_cell_margins(cell, top=110, start=120, bottom=110, end=120):
    tc_pr = cell._tc.get_or_add_tcPr()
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
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "6")
        node.set(qn("w:color"), GRID)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    lead = paragraph.add_run("Trang ")
    set_run_font(lead, size=9, color=MUTED)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)


def remove_paragraph_borders(paragraph_or_style):
    element = paragraph_or_style._element
    p_pr = element.get_or_add_pPr()
    border = p_pr.find(qn("w:pBdr"))
    if border is not None:
        p_pr.remove(border)


def add_heading(doc, text, level=1):
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run(text)
    return paragraph


def add_body(doc, text, lead=None):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(7)
    paragraph.paragraph_format.line_spacing = 1.14
    if lead and text.startswith(lead):
        run = paragraph.add_run(lead)
        set_run_font(run, size=10.6, bold=True)
        run = paragraph.add_run(text[len(lead) :])
        set_run_font(run, size=10.6)
    else:
        run = paragraph.add_run(text)
        set_run_font(run, size=10.6)
    return paragraph


def add_bullets(doc, items):
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.line_spacing = 1.08
        run = paragraph.add_run(item)
        set_run_font(run, size=10.2)


def add_table(doc, headers, rows, widths, center_cols=None, font_size=8.9):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    repeat_header(table.rows[0])
    for col_index, text in enumerate(headers):
        cell = table.rows[0].cells[col_index]
        cell.text = ""
        set_cell_fill(cell, NAVY)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(str(text))
        set_run_font(run, size=9.1, bold=True, color=RGBColor(255, 255, 255))
    for row_index, values in enumerate(rows):
        row = table.add_row()
        for col_index, value in enumerate(values):
            cell = row.cells[col_index]
            cell.text = ""
            set_cell_fill(cell, PALE_BLUE if row_index % 2 else "FFFFFF")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            if center_cols and col_index in center_cols:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(str(value))
            set_run_font(run, size=font_size)
    for row in table.rows:
        for col_index, width in enumerate(widths):
            row.cells[col_index].width = Inches(width)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(1)
    return table


def page_break(doc):
    doc.add_page_break()


def add_member_section(doc, number, role, objective, tasks, outputs, criteria, reviewer, plain=False):
    add_heading(doc, f"{number} {role}", 2)
    if plain:
        add_body(doc, f"Mục tiêu — {objective}")
        for task in tasks:
            add_body(doc, f"• {task}")
        add_body(doc, f"Đầu ra — {outputs}")
        add_body(doc, f"Nghiệm thu — {criteria}")
        add_body(doc, f"Review chéo — {reviewer}")
        return
    add_body(doc, f"Mục tiêu. {objective}", lead="Mục tiêu.")
    add_bullets(doc, tasks)
    add_body(doc, f"Đầu ra. {outputs}", lead="Đầu ra.")
    add_body(doc, f"Nghiệm thu. {criteria}", lead="Nghiệm thu.")
    add_body(doc, f"Review chéo. {reviewer}", lead="Review chéo.")


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    normal.font.size = Pt(10.6)
    normal.font.color.rgb = BODY
    for level, size in ((1, 17), (2, 13), (3, 11.2)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(11 if level == 1 else 8)
        style.paragraph_format.space_after = Pt(5)
    title = doc.styles["Title"]
    title.font.name = "Arial"
    title._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    title._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    title.font.size = Pt(27)
    title.font.bold = True
    title.font.color.rgb = BLACK
    remove_paragraph_borders(title)


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.68)
    section.bottom_margin = Inches(0.68)
    section.left_margin = Inches(0.74)
    section.right_margin = Inches(0.74)
    configure_styles(doc)
    add_page_number(section.footer.paragraphs[0])

    # Cover page
    doc.add_paragraph().paragraph_format.space_after = Pt(52)
    project = doc.add_paragraph()
    project.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = project.add_run("M43")
    set_run_font(run, size=16, bold=True, color=BLACK)
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("Báo cáo phân công công việc nhóm 5 thành viên")
    remove_paragraph_borders(title)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_before = Pt(10)
    subtitle.paragraph_format.space_after = Pt(44)
    run = subtitle.add_run("Dự án nuScenes sang CVAT 3D Annotation Teaching Pack")
    set_run_font(run, size=14, color=BLACK)
    for label, value in (
        ("Giảng viên hướng dẫn", "........................................................"),
        ("Lớp và nhóm", "........................................................"),
        ("Thời gian thực hiện", "4 tuần"),
        ("Ngày lập báo cáo", "02 tháng 12 năm 2026"),
    ):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(8)
        lead = paragraph.add_run(f"{label}: ")
        set_run_font(lead, size=11, bold=True)
        value_run = paragraph.add_run(value)
        set_run_font(value_run, size=11)

    page_break(doc)
    add_heading(doc, "Tóm tắt phân công", 1)
    add_body(
        doc,
        "Báo cáo chia đề án thành năm gói công việc theo năng lực đã khai báo, có owner, reviewer, đầu ra và tiêu chí nghiệm thu rõ ràng. TV1 phụ trách lead và vận hành annotation; TV2 phụ trách Cloud DevOps và triển khai; TV3 phụ trách ứng dụng và Computer Vision; TV4 phụ trách nền tảng dữ liệu, QA và tiến độ; TV5 phụ trách lõi 3D LiDAR và CVAT.",
    )
    add_body(
        doc,
        "Kết luận chính. Mỗi thành viên có phạm vi độc lập để chứng minh đóng góp, nhưng mọi hạng mục đều được review chéo. Sản phẩm chỉ hoàn tất khi pipeline chạy end to end, CI đạt, chỉ số được báo cáo và người khác có thể tái lập theo hướng dẫn.",
        lead="Kết luận chính.",
    )
    add_heading(doc, "Thông tin thành viên", 2)
    add_table(
        doc,
        ["Mã", "Họ và tên", "MSSV", "Vai trò chính", "Review"],
        [
            ("TV1", "Vũ Đức Toàn", "04068", "Lead và Annotation Operations", "TV4"),
            ("TV2", "Nguyễn Đại", "03072", "Cloud DevOps và Web Delivery", "TV3"),
            ("TV3", "Nguyễn Thanh Sơn", "03318", "Computer Vision và Application", "TV5"),
            ("TV4", "Hoàng Quang Trường", "03347", "Data Platform, QA và Project Operations", "TV2"),
            ("TV5", "Đặng Hoàng Gia", "03065", "3D LiDAR và CVAT Technical Lead", "TV1"),
        ],
        [0.45, 1.45, 0.7, 3.45, 0.65],
        {0, 2, 4},
        8.5,
    )
    add_heading(doc, "Đầu ra chung", 2)
    add_bullets(
        doc,
        [
            "Student Pack có point cloud và camera nhưng không chứa ground truth.",
            "Teacher Pack có cuboid chuẩn trong hệ tọa độ LIDAR_TOP.",
            "Converter nuScenes sang PCD XYZI và gói import CVAT chia năm job.",
            "Validator và scorer báo Import success, GT fidelity, đúng, thiếu và dư hoặc sai.",
            "Web app, hướng dẫn, báo cáo dự án và slide thuyết trình.",
        ],
    )
    add_heading(doc, "Nguyên tắc phối hợp", 2)
    add_bullets(
        doc,
        [
            "Mỗi hạng mục có một owner và ít nhất một reviewer.",
            "Không tích hợp converter nếu lint, unit test hoặc end to end test chưa đạt.",
            "Không đưa dữ liệu nuScenes, Teacher Pack phát hành hoặc tài khoản lên Git công khai.",
            "Mọi kết quả đo phải kèm cấu hình, run ID, số frame, tổng cuboid và commit Git.",
        ],
    )

    page_break(doc)
    add_heading(doc, "1 Phân công chi tiết", 1)
    add_member_section(
        doc,
        "1.1",
        "Vũ Đức Toàn 04068 Lead và Annotation Operations",
        "Tận dụng năng lực Team Leadership, annotation, Python và SQL để điều phối nhóm, chuẩn hóa quy trình gán nhãn và chịu trách nhiệm nghiệm thu bản phát hành.",
        [
            "Chốt phạm vi, Definition of Done, backlog và lịch nghiệm thu.",
            "Xây quy tắc annotation, rubric, checklist pilot và tiêu chí review cuboid.",
            "Điều phối pull request, xử lý xung đột và xác nhận các module đã tích hợp.",
            "Tổ chức pilot năm job, phê duyệt release và điều phối demo cuối.",
        ],
        "Roadmap, rubric annotation, pilot report, release checklist, bản phát hành và demo end to end.",
        "Phạm vi không trôi; năm thành viên làm đúng chuẩn annotation; checklist release hoàn tất; demo chạy đúng kịch bản.",
        "TV4 Hoàng Quang Trường kiểm tra kế hoạch, bằng chứng QA và trạng thái nghiệm thu.",
    )
    add_member_section(
        doc,
        "1.2",
        "Nguyễn Đại 03072 Cloud DevOps và Web Delivery",
        "Tận dụng năng lực Cloud DevOps, frontend, hạ tầng dữ liệu và automation để dự án cài đặt, kiểm thử, đóng gói và triển khai ổn định.",
        [
            "Duy trì GitHub Actions, môi trường Python và quy trình kiểm thử tự động.",
            "Viết setup script, kiểm tra dependency và đóng gói cấu hình web app.",
            "Thiết kế lưu trữ artifact, đường dẫn dữ liệu và cơ chế không commit dữ liệu lớn.",
            "Phối hợp TV3 hoàn thiện frontend, cấu hình Streamlit và hướng dẫn triển khai.",
        ],
        "Workflow CI, pyproject, cấu hình Streamlit, setup và deployment guide, quy tắc lưu trữ artifact.",
        "CI đạt Python 3.9 và 3.12; máy mới setup được; web app khởi động được; secret và dữ liệu lớn không vào Git.",
        "TV3 Nguyễn Thanh Sơn kiểm tra khả năng chạy ứng dụng và trải nghiệm triển khai.",
    )

    page_break(doc)
    add_heading(doc, "2 Phân công kỹ thuật", 1)
    add_member_section(
        doc,
        "2.1",
        "Nguyễn Thanh Sơn 03318 Computer Vision và Application",
        "Tận dụng năng lực backend, frontend, Computer Vision và communication để biến pipeline thành ứng dụng trực quan và bộ chấm dễ hiểu.",
        [
            "Phát triển backend và frontend cho Converter, Chấm bài và dashboard.",
            "Xây scoring view giải thích cuboid đúng, thiếu, dư hoặc sai và sai số hình học.",
            "Phát triển camera LiDAR visual QA và kiểm tra lớp bằng ngữ cảnh hình ảnh.",
            "Phối hợp TV5 kiểm tra calibration; chuẩn bị kịch bản thuyết trình và demo.",
        ],
        "streamlit app, web.py, scorer, dashboard, visual QA và kịch bản trình bày.",
        "Giao diện báo lỗi rõ; báo cáo chấm đủ số lượng và sai số; camera đúng frame; demo đúng thời lượng.",
        "TV5 Đặng Hoàng Gia kiểm tra tích hợp 3D, calibration và tính đúng kỹ thuật.",
    )
    add_member_section(
        doc,
        "2.2",
        "Hoàng Quang Trường 03347 Data Platform QA và Project Operations",
        "Tận dụng năng lực Data Quality, backend, Cloud DevOps, Project Management và automation để quản lý luồng dữ liệu và tiến độ.",
        [
            "Phát triển loader, reverse index, lựa chọn subset mini và kiểm tra tính toàn vẹn dữ liệu.",
            "Kiểm tra asset, checksum, manifest và tính tái lập theo seed.",
            "Xây validator, báo cáo QA, end to end test và automation cho dữ liệu.",
            "Theo dõi sprint, issue, rủi ro dữ liệu và trạng thái nghiệm thu.",
        ],
        "nuscenes.py, phần data trong builder và web, validator.py, data card, QA report và sprint checklist.",
        "Cùng seed tạo cùng subset; checksum hợp lệ; Import success đạt 100 phần trăm; backlog và rủi ro được cập nhật.",
        "TV2 Nguyễn Đại kiểm tra hạ tầng, lưu trữ và khả năng tự động hóa.",
    )

    page_break(doc)
    add_heading(doc, "3 Lõi 3D và ma trận trách nhiệm", 1)
    add_member_section(
        doc,
        "3.1",
        "Đặng Hoàng Gia 03065 3D LiDAR và CVAT Technical Lead",
        "Tận dụng năng lực 3D LiDAR Annotation, Annotation Tooling, Data Pipeline và Computer Vision để chịu trách nhiệm lõi kỹ thuật 3D.",
        [
            "Cài đặt biến đổi Global sang Ego sang LIDAR TOP, quaternion và yaw.",
            "Chuyển LiDAR năm trường sang PCD binary XYZI.",
            "Đóng gói point cloud, sáu related images, intrinsic và extrinsic camera.",
            "Xây CVAT exporter, labels, assignments, Teacher Pack và fidelity test.",
        ],
        "geometry.py, cvat.py, phần box trong builder, Teacher Pack, CVAT ZIP, calibration và test hình học.",
        "Cuboid đúng hệ tọa độ; PCD và camera import đúng; GT fidelity cấu trúc đạt 100 phần trăm; không lệch frame khi duyệt trực quan.",
        "TV1 Vũ Đức Toàn kiểm tra chuẩn annotation, mức sẵn sàng pilot và release.",
        plain=True,
    )
    add_heading(doc, "3.2 Ma trận trách nhiệm RACI", 2)
    add_body(doc, "A là người chịu trách nhiệm cuối, R trực tiếp thực hiện, C tham vấn hoặc review và I được thông báo.")
    add_table(
        doc,
        ["Hạng mục", "TV1", "TV2", "TV3", "TV4", "TV5"],
        [
            ("Phạm vi annotation release", "A R", "I", "C", "C", "C"),
            ("CI môi trường triển khai", "C", "A R", "C", "C", "I"),
            ("Web scorer visual QA", "C", "C", "A R", "C", "C"),
            ("Loader mini validator", "C", "C", "I", "A R", "C"),
            ("Geometry PCD CVAT", "C", "I", "C", "C", "A R"),
            ("Hướng dẫn và báo cáo", "A", "C", "R", "C", "C"),
            ("Pilot và nghiệm thu", "A R", "C", "C", "R", "R"),
        ],
        [3.05, 0.72, 0.72, 0.72, 0.72, 0.72],
        {1, 2, 3, 4, 5},
        8.6,
    )

    page_break(doc)
    add_heading(doc, "4 Kế hoạch thực hiện", 1)
    add_heading(doc, "4.1 Tiến độ bốn tuần", 2)
    add_table(
        doc,
        ["Tuần", "TV1", "TV2", "TV3", "TV4", "TV5", "Mốc"],
        [
            ("1", "Scope rubric pilot", "CI env storage", "App scorer design", "Schema loader mini", "Geometry PCD CVAT", "Duyệt kiến trúc"),
            ("2", "Điều phối tích hợp", "Packaging web delivery", "Converter UI scoring", "Subset validator data card", "Transform teacher export", "Build 10 đến 20 frame"),
            ("3", "Pilot annotation", "Automation deploy", "Visual QA dashboard demo", "E2E QA sprint", "Task calibration fidelity", "Đạt chỉ số"),
            ("4", "Release demo cuối", "Chốt CI deployment guide", "Báo cáo slide trình bày", "Data QA checklist", "Chốt converter test 3D", "Bàn giao"),
        ],
        [0.45, 1.0, 1.0, 1.0, 1.0, 1.0, 1.15],
        {0},
        8.0,
    )
    add_body(doc, "Khối lượng dự kiến là 32 giờ cho mỗi thành viên trong bốn tuần. Nhóm cập nhật lại theo bằng chứng công việc thực tế.")
    add_heading(doc, "4.2 Quy trình review chéo", 2)
    add_table(
        doc,
        ["Sản phẩm", "Người làm", "Reviewer", "Bằng chứng"],
        [
            ("Lead rubric release", "TV1", "TV4", "Backlog, pilot report, release checklist"),
            ("CI và triển khai web", "TV2", "TV3", "Workflow xanh, setup máy mới"),
            ("Web scorer visual QA", "TV3", "TV5", "Demo, scoring report, camera context"),
            ("Loader mini validator", "TV4", "TV2", "Config, checksum, QA report"),
            ("Geometry CVAT ZIP GT", "TV5", "TV1", "Unit test, task import, duyệt cuboid"),
        ],
        [2.15, 0.9, 0.9, 3.0],
        {1, 2},
    )
    add_heading(doc, "4.3 Nhịp làm việc", 2)
    add_bullets(
        doc,
        [
            "Planning 30 phút vào đầu tuần để chốt đầu ra và người review.",
            "Cập nhật ngắn hằng ngày; vướng mắc quá một ngày phải báo TV1.",
            "Demo nội bộ cuối tuần; reviewer phải chạy lại thao tác hoặc lệnh kiểm tra.",
            "Pull request phải có mô tả thay đổi, cách kiểm tra và ảnh hoặc file kết quả khi cần.",
        ],
    )

    page_break(doc)
    add_heading(doc, "5 Đánh giá và nghiệm thu", 1)
    add_heading(doc, "5.1 Chỉ số theo thành viên", 2)
    add_table(
        doc,
        ["Thành viên", "Chỉ số", "Mục tiêu"],
        [
            ("TV1", "Điều phối và annotation", "Pilot hoàn tất, rubric thống nhất, release checklist đạt"),
            ("TV2", "CI và triển khai", "Workflow xanh, máy mới setup được, không lộ secret"),
            ("TV3", "Ứng dụng và visual QA", "Báo cáo chấm rõ, camera đúng frame, demo dưới 10 phút"),
            ("TV4", "Dữ liệu và chất lượng", "Checksum hợp lệ, Import success 100 phần trăm, E2E đạt"),
            ("TV5", "Lõi 3D và CVAT", "Box hợp lệ, GT fidelity 100 phần trăm, CVAT hiển thị đúng"),
        ],
        [0.75, 2.1, 4.05],
        {0},
    )
    add_heading(doc, "5.2 Cách ghi nhận đóng góp", 2)
    add_body(doc, "Mỗi thành viên lưu commit hoặc pull request, issue đã xử lý, file đầu ra, kết quả test và nội dung review cho người khác. Nhóm đánh giá theo bằng chứng thay vì chỉ dựa trên số commit.")
    add_table(
        doc,
        ["Tiêu chí", "Trọng số"],
        [
            ("Hoàn thành đúng deliverable", "30 phần trăm"),
            ("Chất lượng kỹ thuật và kiểm thử", "25 phần trăm"),
            ("Tiến độ và tính chủ động", "15 phần trăm"),
            ("Review chéo và phối hợp", "15 phần trăm"),
            ("Tài liệu và trình bày", "15 phần trăm"),
        ],
        [5.45, 1.35],
        {1},
    )
    add_heading(doc, "5.3 Checklist nghiệm thu cuối", 2)
    add_bullets(
        doc,
        [
            "Student Pack không có ground truth; Teacher Pack đủ nhãn theo sample token.",
            "PCD và camera import, hiển thị đúng; năm job bao phủ toàn bộ frame.",
            "Import success và GT fidelity được ghi trong báo cáo run.",
            "Bộ chấm báo tổng cuboid, đúng, thiếu và dư hoặc sai.",
            "Unit test, end to end test và CI đạt trên Python 3.9 và 3.12.",
            "Hướng dẫn đã được người khác chạy thử; báo cáo và slide thống nhất số liệu.",
            "Repository không chứa dữ liệu nuScenes hoặc thông tin nhạy cảm.",
        ],
    )
    add_heading(doc, "Kết luận", 1)
    add_body(doc, "Phương án phân công bám vào năng lực thực tế của đội ngũ. TV1 điều phối và chuẩn hóa annotation; TV2 phụ trách Cloud DevOps và triển khai; TV3 phát triển ứng dụng, Computer Vision và phần trình bày; TV4 quản lý nền tảng dữ liệu, QA và tiến độ; TV5 chịu trách nhiệm lõi 3D LiDAR và CVAT. Mỗi đầu ra đều có tiêu chí đo được, bằng chứng kiểm tra và reviewer chéo.")

    doc.core_properties.title = "Báo cáo phân công công việc nhóm 5 thành viên"
    doc.core_properties.subject = "M43 nuScenes sang CVAT 3D Annotation Teaching Pack"
    doc.core_properties.author = "Nhóm M43"
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
