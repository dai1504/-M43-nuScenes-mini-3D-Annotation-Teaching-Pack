import fs from "node:fs/promises";
import path from "node:path";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const ROOT = "/Users/dainguyen/AI_lab/du-an";
const BUILD = path.join(ROOT, ".codex-build", "slides");
const DRAFT = path.join(BUILD, "M43_Presentation_Draft.pptx");
const FONT = "Arial";
const W = 1280;
const H = 720;
const C = {
  navy: "#071018", ink: "#0F172A", muted: "#5B6B7A", pale: "#EEF4F8",
  blue: "#2563EB", cyan: "#0891B2", violet: "#7C3AED", green: "#059669",
  amber: "#D97706", white: "#FFFFFF", line: "#D7E0E7", soft: "#E8F4FA"
};

const images = {
  front: path.join(ROOT, "data/nuscenes/samples/CAM_FRONT/n008-2018-09-18-14-35-12-0400__CAM_FRONT__1537295958162404.jpg"),
  frontLeft: path.join(ROOT, "data/nuscenes/samples/CAM_FRONT_LEFT/n008-2018-08-30-15-52-26-0400__CAM_FRONT_LEFT__1535659305604799.jpg"),
  frontRight: path.join(ROOT, "data/nuscenes/samples/CAM_FRONT_RIGHT/n008-2018-08-30-15-52-26-0400__CAM_FRONT_RIGHT__1535659282120482.jpg"),
  back: path.join(ROOT, "data/nuscenes/samples/CAM_BACK/n008-2018-09-18-14-43-59-0400__CAM_BACK__1537296428937561.jpg"),
  backLeft: path.join(ROOT, "data/nuscenes/samples/CAM_BACK_LEFT/n008-2018-09-18-14-43-59-0400__CAM_BACK_LEFT__1537296388297405.jpg"),
  backRight: path.join(ROOT, "data/nuscenes/samples/CAM_BACK_RIGHT/n008-2018-09-18-13-10-39-0400__CAM_BACK_RIGHT__1537290782378113.jpg"),
  closing: path.join(ROOT, "data/nuscenes/samples/CAM_FRONT/n008-2018-08-30-15-52-26-0400__CAM_FRONT__1535659558912557.jpg"),
};

function textbox(slide, text, x, y, w, h, opts = {}) {
  const s = slide.shapes.add({
    geometry: "textbox",
    position: { left: x, top: y, width: w, height: h },
    text: { text },
    fill: "none",
    line: { fill: "none", width: 0 },
  });
  s.text.style = {
    fontFamily: FONT,
    fontSize: opts.size || "18pt",
    bold: opts.bold || false,
    color: opts.color || C.ink,
    alignment: opts.align || "left",
    verticalAlignment: opts.valign || "middle",
  };
  return s;
}

function box(slide, x, y, w, h, fill, line = fill, radius = "roundRect") {
  return slide.shapes.add({
    geometry: radius,
    position: { left: x, top: y, width: w, height: h },
    fill,
    line: { style: "solid", fill: line, width: 1 },
  });
}

function title(slide, text, subtitle) {
  textbox(slide, text, 64, 42, 1050, 62, { size: "30pt", bold: true, color: C.ink });
  if (subtitle) textbox(slide, subtitle, 66, 104, 1040, 40, { size: "14pt", color: C.muted });
  textbox(slide, "M43", 1142, 48, 74, 30, { size: "13pt", bold: true, color: C.cyan, align: "right" });
}

function footer(slide, n) {
  textbox(slide, String(n).padStart(2, "0"), 1170, 674, 48, 22, { size: "10pt", color: "#7A8B99", align: "right" });
}

function paragraph(slide, text, x, y, w, h, size = "18pt", color = C.ink, bold = false) {
  return textbox(slide, text, x, y, w, h, { size, color, bold, valign: "top" });
}

function arrow(slide, x1, y1, x2, y2, color = C.blue) {
  slide.shapes.add({
    geometry: "line",
    position: { left: x1, top: y1, width: x2 - x1, height: y2 - y1 },
    line: { style: "solid", fill: color, width: 3, tail: "triangle" },
  });
}

async function main() {
  await fs.mkdir(BUILD, { recursive: true });
  const p = Presentation.create({ slideSize: { width: W, height: H } });
  const imageBlobs = {};
  for (const [key, imagePath] of Object.entries(images)) {
    const bytes = await fs.readFile(imagePath);
    imageBlobs[key] = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  }
  const addPhoto = (slide, key, position, fit = "cover") => slide.images.add({
    blob: imageBlobs[key], contentType: "image/jpeg", alt: `nuScenes ${key} camera`, fit, position
  });

  // 1 Cover
  {
    const s = p.slides.add();
    s.background.fill = C.navy;
    addPhoto(s, "front", { left: 650, top: 0, width: 630, height: 720 });
    s.shapes.add({ geometry: "rect", position: { left: 570, top: 0, width: 180, height: 720 }, fill: C.navy, line: { fill: C.navy, width: 0 } });
    textbox(s, "M43  |  ĐỀ ÁN NHÓM 5", 72, 72, 300, 36, { size: "13pt", bold: true, color: "#67E8F9" });
    textbox(s, "nuScenes sang\nCVAT 3D", 72, 180, 530, 205, { size: "44pt", bold: true, color: C.white, valign: "top" });
    paragraph(s, "Teaching pack gồm Student, Teacher, converter và bộ chấm cuboid.", 72, 422, 505, 112, "20pt", "#CBD5E1");
    textbox(s, "07.12.2026  ·  CVAT local  ·  nuScenes Mini", 72, 632, 500, 28, { size: "12pt", color: "#94A3B8" });
  }

  // 2 Problem
  {
    const s = p.slides.add(); s.background.fill = C.white; title(s, "Bài toán và tiêu chí chấm", "Đề án yêu cầu dữ liệu học, đáp án, công cụ chuyển đổi và hướng dẫn sử dụng");
    addPhoto(s, "frontLeft", { left: 64, top: 170, width: 500, height: 440 });
    textbox(s, "DỮ LIỆU GỐC", 612, 170, 200, 28, { size: "11pt", bold: true, color: C.cyan });
    paragraph(s, "nuScenes lưu LiDAR, camera và cuboid trong nhiều bảng metadata và nhiều hệ tọa độ.", 612, 210, 540, 90, "20pt", C.ink, true);
    textbox(s, "Bốn đầu ra", 612, 330, 190, 30, { size: "15pt", bold: true, color: C.ink });
    paragraph(s, "Student Pack\nTeacher Pack\nConverter\nInstructions", 612, 370, 220, 150, "18pt", C.muted);
    textbox(s, "Hai KPI bắt buộc", 870, 330, 230, 30, { size: "15pt", bold: true, color: C.ink });
    paragraph(s, "Import success\nGT fidelity", 870, 370, 250, 90, "18pt", C.muted);
    textbox(s, "Mục tiêu", 612, 548, 110, 26, { size: "12pt", bold: true, color: C.violet });
    paragraph(s, "Tạo bài thực hành có thể tái lập, không lộ đáp án và có báo cáo định lượng.", 730, 536, 420, 72, "16pt", C.ink);
    footer(s, 2);
  }

  // 3 Architecture
  {
    const s = p.slides.add(); s.background.fill = "#F7FAFC"; title(s, "Kiến trúc chuyển đổi", "Cuboid đi qua Global, Ego và LIDAR_TOP trước khi tách Student và Teacher");
    const labels = [
      ["nuScenes", "metadata + assets", C.cyan], ["Loader", "reverse index", C.blue],
      ["Geometry", "Global > Ego > LiDAR", C.violet], ["Packager", "PCD + 6 camera", C.amber],
      ["QA", "validator + scorer", C.green],
    ];
    const xs = [60, 310, 560, 810, 1060];
    for (let i = 0; i < labels.length; i++) {
      box(s, xs[i], 250, 160, 150, C.white, labels[i][2]);
      textbox(s, labels[i][0], xs[i] + 10, 274, 140, 38, { size: "16pt", bold: true, color: labels[i][2], align: "center" });
      textbox(s, labels[i][1], xs[i] + 12, 326, 136, 45, { size: "12pt", color: C.muted, align: "center" });
      if (i < labels.length - 1) arrow(s, xs[i] + 170, 325, xs[i + 1] - 10, 325, "#7793A6");
    }
    textbox(s, "Student", 355, 490, 190, 52, { size: "21pt", bold: true, color: C.blue, align: "center" });
    textbox(s, "không có ground truth", 350, 538, 200, 30, { size: "12pt", color: C.muted, align: "center" });
    textbox(s, "Teacher", 735, 490, 190, 52, { size: "21pt", bold: true, color: C.violet, align: "center" });
    textbox(s, "nhãn LIDAR_TOP", 730, 538, 200, 30, { size: "12pt", color: C.muted, align: "center" });
    textbox(s, "Tách artifact", 565, 432, 155, 28, { size: "12pt", bold: true, color: C.muted, align: "center" });
    s.shapes.add({ geometry: "line", position: { left: 470, top: 470, width: 360, height: 0 }, line: { style: "solid", fill: "#94A3B8", width: 2 } });
    footer(s, 3);
  }

  // 4 Outputs
  {
    const s = p.slides.add(); s.background.fill = C.white; title(s, "Các gói đầu ra", "Mỗi artifact có một người dùng và một mục đích riêng");
    textbox(s, "STUDENT", 80, 174, 180, 30, { size: "12pt", bold: true, color: C.blue });
    textbox(s, "PCD XYZI\n6 camera + calibration\nmanifest và checksum", 80, 220, 450, 180, { size: "25pt", bold: true, color: C.ink, valign: "top" });
    paragraph(s, "Dùng để tạo task và giao cho sinh viên. Gói này không chứa boxes hoặc đáp án.", 80, 430, 450, 100, "17pt", C.muted);
    s.shapes.add({ geometry: "line", position: { left: 620, top: 170, width: 0, height: 390 }, line: { style: "solid", fill: C.line, width: 2 } });
    textbox(s, "TEACHER", 700, 174, 180, 30, { size: "12pt", bold: true, color: C.violet });
    textbox(s, "Cuboid LIDAR_TOP\n11 lớp annotation\nscoring reference", 700, 220, 450, 180, { size: "25pt", bold: true, color: C.ink, valign: "top" });
    paragraph(s, "Giảng viên giữ riêng để hướng dẫn và chấm. Mỗi run có đúng teacher tương ứng.", 700, 430, 450, 100, "17pt", C.muted);
    textbox(s, "Kèm theo: labels.json  |  assignments.csv  |  conversion-report.json", 80, 620, 1070, 30, { size: "14pt", color: C.cyan, align: "center" });
    footer(s, 4);
  }

  // 5 Web app
  {
    const s = p.slides.add(); s.background.fill = C.navy;
    textbox(s, "Web app điều khiển toàn bộ quy trình", 64, 42, 1000, 62, { size: "30pt", bold: true, color: C.white });
    textbox(s, "nuScenes-mini đi từ dữ liệu thô đến cổng kiểm định 3D", 66, 104, 840, 40, { size: "14pt", color: "#94A3B8" });
    textbox(s, "M43", 1142, 48, 74, 30, { size: "13pt", bold: true, color: C.cyan, align: "right" });
    addPhoto(s, "frontRight", { left: 760, top: 135, width: 520, height: 585 });
    const steps = [
      ["01", "Upload dữ liệu", "TGZ / ZIP, version, scene, frame"],
      ["02", "Tạo Teaching Pack", "PCD, camera, teacher GT"],
      ["03", "3D QA & Tracking", "point support, trajectory, ID switch"],
      ["04", "CVAT Sync & Chấm", "task, 5 job, round-trip scoring"],
    ];
    steps.forEach((d, i) => {
      const y = 170 + i * 112;
      textbox(s, d[0], 72, y, 54, 32, { size: "13pt", bold: true, color: "#67E8F9" });
      textbox(s, d[1], 140, y - 6, 380, 42, { size: "21pt", bold: true, color: C.white });
      textbox(s, d[2], 140, y + 35, 470, 30, { size: "13pt", color: "#94A3B8" });
    });
    textbox(s, "6 khu vực", 72, 630, 120, 28, { size: "12pt", bold: true, color: "#A78BFA" });
    textbox(s, "Converter  ·  3D QA  ·  Tracking  ·  GT Compare  ·  Chấm bài  ·  CVAT Sync", 196, 624, 550, 34, { size: "11pt", color: "#CBD5E1" });
    footer(s, 5);
  }

  // 6 CVAT cameras
  {
    const s = p.slides.add(); s.background.fill = C.white; title(s, "CVAT hiển thị LiDAR cùng camera", "Task mẫu số 33 có 10 point cloud và 60 related images");
    const pics = [[images.back, "CAM_BACK"], [images.backLeft, "CAM_BACK_LEFT"], [images.backRight, "CAM_BACK_RIGHT"]];
    pics.forEach((d, i) => {
      const x = 55 + i * 408;
      const key = ["back", "backLeft", "backRight"][i];
      addPhoto(s, key, { left: x, top: 175, width: 385, height: 300 });
      textbox(s, d[1], x, 485, 385, 28, { size: "12pt", bold: true, color: C.muted, align: "center" });
    });
    textbox(s, "LiDAR quyết định hình học", 90, 565, 320, 36, { size: "19pt", bold: true, color: C.blue, align: "center" });
    textbox(s, "Camera hỗ trợ nhận dạng lớp và che khuất", 465, 565, 390, 36, { size: "19pt", bold: true, color: C.violet, align: "center" });
    textbox(s, "Calibration liên kết đúng frame", 905, 565, 300, 36, { size: "19pt", bold: true, color: C.green, align: "center" });
    paragraph(s, "Nếu CVAT chỉ hiện point cloud, chọn bố cục 3D có Related images và dùng Student ZIP mới nhất.", 210, 625, 860, 44, "14pt", C.ink, true);
    footer(s, 6);
  }

  // 7 Results
  {
    const s = p.slides.add(); s.background.fill = "#F7FAFC"; title(s, "Kết quả đã kiểm chứng", "Run 20261130-142140-7b6f90 trên nuScenes Mini");
    textbox(s, "10", 72, 165, 160, 75, { size: "42pt", bold: true, color: C.blue });
    textbox(s, "keyframe", 76, 238, 150, 28, { size: "13pt", color: C.muted });
    textbox(s, "60", 260, 165, 160, 75, { size: "42pt", bold: true, color: C.cyan });
    textbox(s, "ảnh camera", 264, 238, 150, 28, { size: "13pt", color: C.muted });
    textbox(s, "123", 448, 165, 160, 75, { size: "42pt", bold: true, color: C.violet });
    textbox(s, "cuboid GT", 452, 238, 150, 28, { size: "13pt", color: C.muted });
    textbox(s, "100%", 636, 165, 180, 75, { size: "42pt", bold: true, color: C.green });
    textbox(s, "Import success", 640, 238, 180, 28, { size: "13pt", color: C.muted });
    textbox(s, "100%", 850, 165, 180, 75, { size: "42pt", bold: true, color: C.amber });
    textbox(s, "GT fidelity", 854, 238, 180, 28, { size: "13pt", color: C.muted });
    const chart = s.charts.add("bar", {
      position: { left: 100, top: 330, width: 760, height: 290 },
      categories: ["car", "traffic cone", "bus", "construction", "truck"],
      series: [{ name: "Cuboid", values: [59, 34, 10, 10, 10], fill: C.violet }],
      hasLegend: false,
      dataLabels: { showValue: true, position: "outEnd", textStyle: { typeface: FONT, fontSize: 12 } },
      xAxis: { textStyle: { typeface: FONT, fontSize: 12 }, majorGridlines: { style: "solid", fill: C.line, width: 1 } },
      yAxis: { textStyle: { typeface: FONT, fontSize: 12 } },
    });
    chart.titleText = "Phân bố lớp trong Teacher Pack";
    textbox(s, "5 job", 930, 370, 210, 48, { size: "28pt", bold: true, color: C.ink, align: "center" });
    textbox(s, "25  ·  25  ·  25\n24  ·  24", 930, 435, 210, 98, { size: "23pt", bold: true, color: C.blue, align: "center" });
    textbox(s, "cuboid gần cân bằng", 930, 544, 210, 30, { size: "12pt", color: C.muted, align: "center" });
    footer(s, 7);
  }

  // 8 Scoring
  {
    const s = p.slides.add(); s.background.fill = C.white; title(s, "Bộ chấm giải thích rõ cuboid thiếu và sai", "Ghép cùng lớp theo khoảng cách tâm, sau đó đo sai số hình học");
    box(s, 90, 215, 245, 150, "#EEF6FF", "#93C5FD");
    textbox(s, "Teacher GT", 110, 240, 205, 40, { size: "22pt", bold: true, color: C.blue, align: "center" });
    textbox(s, "tổng cuboid chuẩn", 110, 292, 205, 30, { size: "13pt", color: C.muted, align: "center" });
    box(s, 90, 435, 245, 150, "#F5F3FF", "#C4B5FD");
    textbox(s, "Bài nộp", 110, 460, 205, 40, { size: "22pt", bold: true, color: C.violet, align: "center" });
    textbox(s, "cuboid sinh viên", 110, 512, 205, 30, { size: "13pt", color: C.muted, align: "center" });
    arrow(s, 350, 290, 520, 355, C.blue);
    s.shapes.add({ geometry: "line", position: { left: 350, top: 415, width: 170, height: 95 }, line: { style: "solid", fill: C.violet, width: 3 } });
    box(s, 520, 300, 240, 150, "#F8FAFC", "#94A3B8");
    textbox(s, "Matcher", 545, 330, 190, 40, { size: "23pt", bold: true, color: C.ink, align: "center" });
    textbox(s, "cùng lớp + ngưỡng tâm", 545, 382, 190, 30, { size: "12pt", color: C.muted, align: "center" });
    arrow(s, 780, 375, 900, 375, C.green);
    textbox(s, "Báo cáo", 920, 200, 240, 45, { size: "23pt", bold: true, color: C.green });
    paragraph(s, "Tổng GT\nĐã vẽ\nGhép đúng\nCòn thiếu\nDư hoặc sai", 920, 255, 250, 210, "20pt", C.ink, true);
    paragraph(s, "Precision, recall\nSai số tâm, kích thước, yaw", 920, 495, 270, 90, "15pt", C.muted);
    textbox(s, "Giáo viên đọc số lượng trước, sau đó dùng các sai số để giải thích chất lượng.", 390, 610, 600, 42, { size: "15pt", bold: true, color: C.cyan, align: "center" });
    footer(s, 8);
  }

  // 9 Team
  {
    const s = p.slides.add(); s.background.fill = "#F7FAFC"; title(s, "Phân công nhóm 5 thành viên", "Chia theo năng lực đã khai báo; mỗi deliverable có một reviewer chéo");
    const rows = [
      ["Vũ Đức Toàn\n04068", "Lead & Annotation Ops", "scope, rubric, pilot, release", "TV4"],
      ["Nguyễn Đại\n03072", "Cloud DevOps & Web", "CI, env, packaging, deployment", "TV3"],
      ["Nguyễn Thanh Sơn\n03318", "CV & Application", "web, scorer, visual QA, demo", "TV5"],
      ["Hoàng Quang Trường\n03347", "Data Platform & QA", "loader mini, validator, automation", "TV2"],
      ["Đặng Hoàng Gia\n03065", "3D LiDAR & CVAT", "geometry, PCD, calibration, exporter", "TV1"],
    ];
    textbox(s, "THÀNH VIÊN", 70, 170, 220, 28, { size: "11pt", bold: true, color: C.muted });
    textbox(s, "VAI TRÒ", 310, 170, 290, 28, { size: "11pt", bold: true, color: C.muted });
    textbox(s, "DELIVERABLE", 625, 170, 420, 28, { size: "11pt", bold: true, color: C.muted });
    textbox(s, "REVIEW", 1070, 170, 100, 28, { size: "11pt", bold: true, color: C.muted, align: "center" });
    rows.forEach((r, i) => {
      const y = 210 + i * 86;
      s.shapes.add({ geometry: "line", position: { left: 70, top: y + 72, width: 1100, height: 0 }, line: { style: "solid", fill: C.line, width: 1 } });
      textbox(s, r[0], 70, y, 220, 60, { size: "15pt", bold: true, color: [C.blue,C.cyan,C.violet,C.green,C.amber][i] });
      textbox(s, r[1], 310, y, 290, 60, { size: "16pt", bold: true, color: C.ink });
      textbox(s, r[2], 625, y, 420, 60, { size: "14pt", color: C.muted });
      textbox(s, r[3], 1070, y, 100, 60, { size: "17pt", bold: true, color: C.ink, align: "center" });
    });
    footer(s, 9);
  }

  // 10 Conclusion
  {
    const s = p.slides.add(); s.background.fill = C.navy;
    addPhoto(s, "closing", { left: 790, top: 0, width: 490, height: 720 });
    s.shapes.add({ geometry: "rect", position: { left: 700, top: 0, width: 150, height: 720 }, fill: C.navy, line: { fill: C.navy, width: 0 } });
    textbox(s, "Kết luận", 72, 70, 500, 60, { size: "34pt", bold: true, color: C.white });
    textbox(s, "01", 90, 205, 64, 45, { size: "15pt", bold: true, color: "#67E8F9" });
    paragraph(s, "Pipeline tái lập được subset và bảo toàn ground truth.", 165, 190, 560, 70, "23pt", C.white, true);
    textbox(s, "02", 90, 330, 64, 45, { size: "15pt", bold: true, color: "#A78BFA" });
    paragraph(s, "Student và Teacher tách riêng, năm job gần cân bằng.", 165, 315, 560, 70, "23pt", C.white, true);
    textbox(s, "03", 90, 455, 64, 45, { size: "15pt", bold: true, color: "#6EE7B7" });
    paragraph(s, "Import success và GT fidelity đạt 100% trên run kiểm chứng.", 165, 440, 560, 90, "23pt", C.white, true);
    paragraph(s, "3D QA Studio hỗ trợ phát hiện; người phụ trách vẫn xác nhận trước khi phát hành.", 165, 585, 545, 48, "15pt", "#CBD5E1");
    textbox(s, "Cảm ơn thầy cô", 1010, 632, 200, 28, { size: "13pt", bold: true, color: "#67E8F9", align: "right" });
  }

  for (let i = 0; i < p.slides.items.length; i++) {
    const png = await p.export({ slide: p.slides.getItem(i), format: "png", scale: 1 });
    await fs.writeFile(path.join(BUILD, `slide-${String(i + 1).padStart(2, "0")}.png`), new Uint8Array(await png.arrayBuffer()));
  }
  const pptx = await PresentationFile.exportPptx(p);
  await pptx.save(DRAFT);
  console.log(DRAFT);
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
