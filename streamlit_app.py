"""Polished web UI for the nuScenes-mini → CVAT teaching workflow."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from m43_pack.scorer import score_submission
from m43_pack.web import (
    create_teaching_run,
    discover_nuscenes_datasets,
    discover_trainval_parts,
    extract_submission_zip,
)


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DATASET = PROJECT_ROOT / "data" / "nuscenes"
DEFAULT_RUNS = PROJECT_ROOT / "artifacts" / "web_runs"
DELIVERABLES = PROJECT_ROOT / "deliverables"
VERIFIED_RUN = PROJECT_ROOT / "artifacts" / "web_runs" / "20261130-142140-7b6f90"


@st.cache_data(show_spinner=False)
def scan_dataset(path: str):
    return discover_nuscenes_datasets(Path(path))


@st.cache_data(show_spinner=False)
def scan_trainval_parts(path: str):
    return discover_trainval_parts(Path(path))


def readable_size(size: int) -> str:
    if size <= 0:
        return ""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return ""


def download(path: str, label: str, mime: str, key: str) -> None:
    file_path = Path(path)
    st.download_button(
        label,
        data=file_path.read_bytes(),
        file_name=file_path.name,
        mime=mime,
        key=key,
        use_container_width=True,
    )


def section_header(kicker: str, title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="section-heading">
          <span>{kicker}</span><h2>{title}</h2><p>{description}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, note: str, accent: str = "violet") -> None:
    st.markdown(
        f"""
        <div class="metric-card {accent}">
          <div class="metric-label">{label}</div><div class="metric-value">{value}</div>
          <div class="metric-note">{note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


st.set_page_config(
    page_title="M43 Lab · nuScenes → CVAT",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      :root {--ink:#f8fafc;--muted:#94a3b8;--panel:#0d1824;--line:#213247;
        --violet:#8b5cf6;--cyan:#22d3ee;--green:#34d399;--amber:#fbbf24;}
      .stApp {background:radial-gradient(circle at 80% 0%,rgba(76,29,149,.22),transparent 30rem),
        radial-gradient(circle at 20% 45%,rgba(8,145,178,.10),transparent 34rem),#071018;}
      .block-container {max-width:1220px;padding-top:2rem;padding-bottom:5rem;}
      [data-testid="stSidebar"] {background:linear-gradient(180deg,#091521 0%,#08111b 100%);
        border-right:1px solid #1d2b3c;}
      [data-testid="stSidebar"] .block-container {padding:1.5rem 1.25rem;}
      [data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"] {border-color:#24364b!important;
        border-radius:18px!important;background:rgba(13,24,36,.74);box-shadow:0 16px 48px rgba(0,0,0,.16);}
      [data-testid="stFileUploaderDropzone"] {background:#0b1622;border-color:#30445c;}
      [data-testid="stTabs"] button {font-size:1rem;font-weight:650;}
      button[kind="primary"] {border:0!important;font-weight:750!important;
        background:linear-gradient(100deg,#7c3aed,#2563eb)!important;box-shadow:0 10px 28px rgba(109,40,217,.26);}
      button[kind="secondary"] {border-color:#30445c!important;background:#0d1824!important;}
      .lab-brand {display:flex;align-items:center;gap:.75rem;margin:.2rem 0 1.7rem;}
      .lab-mark {width:42px;height:42px;border-radius:13px;display:grid;place-items:center;color:white;
        font-size:1.35rem;background:linear-gradient(135deg,#8b5cf6,#06b6d4);box-shadow:0 8px 24px rgba(34,211,238,.18);}
      .lab-brand strong {display:block;color:#f8fafc;font-size:1.02rem;letter-spacing:.02em;}
      .lab-brand small {color:#64748b;text-transform:uppercase;letter-spacing:.15em;font-size:.68rem;}
      .side-label {color:#64748b;font-size:.72rem;font-weight:800;letter-spacing:.15em;text-transform:uppercase;margin:1rem 0 .8rem;}
      .flow-step {display:grid;grid-template-columns:30px 1fr;gap:.7rem;margin-bottom:.85rem;align-items:start;}
      .flow-dot {width:28px;height:28px;border-radius:9px;display:grid;place-items:center;background:#142235;
        border:1px solid #29415e;color:#a78bfa;font-weight:800;font-size:.75rem;}
      .flow-step b {color:#e2e8f0;font-size:.86rem;display:block;margin-top:.12rem;}
      .flow-step p {color:#64748b;font-size:.73rem;line-height:1.4;margin:.12rem 0 0;}
      .side-note {margin-top:1.4rem;padding:1rem;border-radius:14px;background:rgba(34,211,238,.07);
        border:1px solid rgba(34,211,238,.17);color:#a5f3fc;font-size:.78rem;line-height:1.55;}
      .hero {position:relative;overflow:hidden;padding:34px 38px;border-radius:26px;margin-bottom:1.6rem;
        border:1px solid rgba(139,92,246,.32);background:linear-gradient(120deg,rgba(15,27,42,.98),rgba(39,20,77,.95));
        box-shadow:0 24px 70px rgba(0,0,0,.24);}
      .hero:after {content:"";position:absolute;width:250px;height:250px;right:-65px;top:-100px;border-radius:50%;
        background:radial-gradient(circle,rgba(34,211,238,.36),rgba(139,92,246,.04) 65%,transparent 70%);}
      .eyebrow {display:inline-flex;align-items:center;gap:.45rem;padding:.36rem .65rem;border-radius:999px;color:#c4b5fd;
        background:rgba(139,92,246,.12);border:1px solid rgba(167,139,250,.24);text-transform:uppercase;
        font-size:.7rem;font-weight:800;letter-spacing:.14em;}
      .eyebrow i {width:7px;height:7px;border-radius:50%;background:#34d399;box-shadow:0 0 12px #34d399;}
      .hero h1 {position:relative;z-index:1;color:#fff;font-size:clamp(2rem,4vw,3.35rem);line-height:1.03;
        letter-spacing:-.045em;margin:1rem 0 .75rem;max-width:800px;}
      .hero h1 em {font-style:normal;color:#67e8f9;}
      .hero p {position:relative;z-index:1;color:#b8c6d8;font-size:1.02rem;line-height:1.65;max-width:730px;margin:0;}
      .hero-meta {display:flex;gap:1.6rem;flex-wrap:wrap;margin-top:1.4rem;color:#94a3b8;font-size:.78rem;}
      .hero-meta b {color:#e2e8f0;font-weight:700;}
      .section-heading {margin:1.3rem 0 1rem;}.section-heading span {color:#22d3ee;font-size:.7rem;font-weight:800;
        letter-spacing:.15em;text-transform:uppercase;}.section-heading h2 {font-size:1.65rem;letter-spacing:-.025em;
        margin:.28rem 0 .35rem;color:#f8fafc;}.section-heading p {color:#94a3b8;margin:0;line-height:1.55;}
      .metric-card {position:relative;min-height:134px;padding:1.15rem 1.2rem;border-radius:18px;
        background:linear-gradient(145deg,#101c2a,#0b1520);border:1px solid #22354b;overflow:hidden;}
      .metric-card:before {content:"";position:absolute;left:0;top:0;width:100%;height:3px;}
      .metric-card.violet:before {background:linear-gradient(90deg,#8b5cf6,transparent);}
      .metric-card.cyan:before {background:linear-gradient(90deg,#22d3ee,transparent);}
      .metric-card.green:before {background:linear-gradient(90deg,#34d399,transparent);}
      .metric-card.amber:before {background:linear-gradient(90deg,#fbbf24,transparent);}
      .metric-label {color:#94a3b8;text-transform:uppercase;letter-spacing:.1em;font-size:.68rem;font-weight:800;}
      .metric-value {color:#fff;font-size:2rem;font-weight:820;letter-spacing:-.04em;margin:.38rem 0 .2rem;}
      .metric-note {color:#64748b;font-size:.74rem;}
      .success-banner {display:flex;align-items:center;justify-content:space-between;gap:1rem;margin:1rem 0 1.3rem;
        padding:1rem 1.1rem;border-radius:16px;background:rgba(16,185,129,.08);border:1px solid rgba(52,211,153,.22);}
      .success-banner b {color:#6ee7b7;}.success-banner span {color:#94a3b8;font-size:.8rem;}
      .download-title {color:#f8fafc;font-size:1.05rem;font-weight:750;margin:.2rem 0 .2rem;}
      .download-copy {color:#64748b;font-size:.78rem;min-height:2.5rem;margin-bottom:.6rem;}
      .chart-card-title {color:#e2e8f0;font-size:.98rem;font-weight:750;margin-bottom:.1rem;}
      .chart-card-copy {color:#64748b;font-size:.75rem;margin-bottom:.5rem;}
      .info-strip {display:grid;grid-template-columns:auto 1fr;gap:.8rem;padding:1rem 1.1rem;border-radius:15px;
        background:rgba(139,92,246,.08);border:1px solid rgba(167,139,250,.2);margin-bottom:1rem;}
      .info-strip strong {color:#c4b5fd;font-size:1.15rem}.info-strip p {color:#a9b7c9;margin:0;line-height:1.5;font-size:.86rem;}
      .dataset-ribbon {display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.65rem;margin:.7rem 0 1rem;}
      .dataset-stat {padding:.8rem .9rem;border-radius:13px;background:#0b1622;border:1px solid #1f3348;}
      .dataset-stat b {display:block;color:#f1f5f9;font-size:1.05rem;margin-bottom:.1rem;}
      .dataset-stat span {color:#64748b;font-size:.68rem;text-transform:uppercase;letter-spacing:.08em;}
      .gt-ready {color:#6ee7b7!important}.gt-missing {color:#fca5a5!important}
      .trainval-summary {display:flex;align-items:center;justify-content:space-between;gap:1rem;
        margin:.9rem 0 .55rem;padding:.9rem 1rem;border-radius:15px;background:rgba(34,211,238,.06);
        border:1px solid rgba(34,211,238,.16);}
      .trainval-summary b {color:#e2e8f0}.trainval-summary span {color:#67e8f9;font-size:.78rem;font-weight:750;}
      .asset-row {display:grid;grid-template-columns:1.2fr 1.55fr auto;gap:.85rem;align-items:center;
        padding:.72rem .15rem;border-bottom:1px solid #1b2b3d;}
      .asset-row:last-child {border-bottom:0}.asset-name {color:#e2e8f0;font-size:.88rem;font-weight:700;}
      .asset-copy {color:#64748b;font-size:.74rem}.asset-status {white-space:nowrap;border-radius:999px;
        padding:.28rem .55rem;font-size:.69rem;font-weight:800;border:1px solid #2a3e55;color:#7f91a8;}
      .asset-status.ready {color:#6ee7b7;border-color:rgba(52,211,153,.28);background:rgba(52,211,153,.07);}
      .score-ledger {display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.65rem;margin:.8rem 0 1rem;}
      .score-ledger-card {padding:1rem;border-radius:15px;background:#0b1622;border:1px solid #213247;}
      .score-ledger-card span {display:block;color:#7f91a8;font-size:.7rem;text-transform:uppercase;
        letter-spacing:.08em;font-weight:800}.score-ledger-card b {display:block;color:#f8fafc;font-size:1.75rem;
        margin:.25rem 0 .12rem}.score-ledger-card small {color:#64748b;font-size:.72rem;}
      .score-ledger-card.good {border-color:rgba(52,211,153,.28)}.score-ledger-card.good b {color:#6ee7b7}
      .score-ledger-card.warn {border-color:rgba(251,191,36,.28)}.score-ledger-card.warn b {color:#fcd34d}
      .score-ledger-card.bad {border-color:rgba(248,113,113,.28)}.score-ledger-card.bad b {color:#fca5a5}
      .score-explain {padding:.9rem 1rem;border-radius:14px;background:rgba(59,130,246,.07);
        border:1px solid rgba(96,165,250,.18);color:#a9b7c9;font-size:.82rem;line-height:1.55;margin-bottom:1rem;}
      .guide-grid {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;margin:1rem 0;}
      .guide-card {padding:1.25rem;border-radius:18px;background:#0d1824;border:1px solid #213247;}
      .guide-card .num {color:#22d3ee;font-size:.68rem;font-weight:900;letter-spacing:.12em;}
      .guide-card h3 {font-size:1rem;color:#f1f5f9;margin:.45rem 0 .35rem;}
      .guide-card p {font-size:.8rem;color:#7f91a8;line-height:1.55;margin:0;}
      .report-lead {font-size:1.04rem;color:#cbd5e1;line-height:1.75;max-width:900px;margin:.35rem 0 1.2rem;}
      .report-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;margin:1rem 0;}
      .report-card {padding:1.2rem;border-radius:18px;background:linear-gradient(145deg,#101c2a,#0b1520);border:1px solid #22354b;}
      .report-card span {color:#22d3ee;font-size:.68rem;font-weight:900;letter-spacing:.12em;text-transform:uppercase;}
      .report-card h3 {color:#f8fafc;font-size:1rem;margin:.5rem 0 .4rem;}
      .report-card p {color:#7f91a8;font-size:.8rem;line-height:1.55;margin:0;}
      .verified-line {display:flex;justify-content:space-between;gap:1rem;padding:.72rem 0;border-bottom:1px solid #1e3043;}
      .verified-line:last-child {border-bottom:0}.verified-line span {color:#94a3b8;font-size:.82rem;}
      .verified-line b {color:#f8fafc;font-size:.86rem;text-align:right;}
      .role-row {display:grid;grid-template-columns:80px 1.15fr 1.5fr;gap:1rem;padding:.7rem 0;border-bottom:1px solid #1e3043;align-items:start;}
      .role-row:last-child {border-bottom:0}.role-row strong {color:#c4b5fd}.role-row b {color:#e2e8f0;font-size:.85rem}.role-row span {color:#7f91a8;font-size:.78rem;line-height:1.45;}
      code {color:#c4b5fd!important;background:#151f31!important;}
      @media(max-width:760px){.hero{padding:26px 22px}.guide-grid,.report-grid{grid-template-columns:1fr}.hero-meta{gap:.7rem}.dataset-ribbon{grid-template-columns:repeat(2,1fr)}.score-ledger{grid-template-columns:repeat(2,1fr)}.role-row{grid-template-columns:64px 1fr}.role-row span{grid-column:2}}
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown(
        """
        <div class="lab-brand"><div class="lab-mark">◈</div><div><strong>M43 Annotation Lab</strong><small>nuScenes teaching system</small></div></div>
        <div class="side-label">Pipeline</div>
        <div class="flow-step"><div class="flow-dot">01</div><div><b>Đọc nuScenes</b><p>Mini hoặc Trainval, LiDAR và sáu camera</p></div></div>
        <div class="flow-step"><div class="flow-dot">02</div><div><b>Chuẩn hóa tọa độ</b><p>Global → Ego → LIDAR_TOP</p></div></div>
        <div class="flow-step"><div class="flow-dot">03</div><div><b>Tạo teaching pack</b><p>Student data và Teacher ground truth</p></div></div>
        <div class="flow-step"><div class="flow-dot">04</div><div><b>Triển khai & chấm</b><p>CVAT jobs, validator và scorer</p></div></div>
        <div class="side-note"><b>Nguyên tắc tách biệt</b><br>Student ZIP không chứa ground truth. Teacher Pack chỉ dành cho giảng viên và bộ chấm.</div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <div class="hero"><div class="eyebrow"><i></i>M43 · 3D Annotation Teaching Pack</div>
      <h1>Từ nuScenes đến <em>CVAT 3D</em> trong một workflow</h1>
      <p>Chuyển LiDAR sang PCD XYZI, ghép sáu camera, tách Student và Teacher, chia tải cho nhóm rồi chấm cuboid bằng số liệu định lượng.</p>
      <div class="hero-meta"><span><b>Input</b> · Mini / Trainval</span><span><b>Output</b> · PCD XYZI + 6 camera</span><span><b>Task</b> · 3D Cuboid</span><span><b>Team</b> · 5 thành viên</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

convert_tab, evaluate_tab, usage_tab, report_tab, presentation_tab = st.tabs(
    ["◈  Converter", "◎  Chấm bài", "▤  Hướng dẫn", "◫  Báo cáo dự án", "▶  Thuyết trình"]
)

with convert_tab:
    section_header("Build workspace", "Tạo teaching pack", "Chọn nguồn dữ liệu và cấu hình. Mỗi lần chạy được lưu độc lập để dễ kiểm tra và tái lập.")
    source_left, source_right = st.columns([1.8, 1])
    with source_left:
        dataset = st.text_input(
            "Thư mục gốc nuScenes",
            str(DEFAULT_DATASET),
            help="Thư mục chứa metadata v1.0-* và samples/LIDAR_TOP/.",
        )
    try:
        catalog = scan_dataset(dataset)
    except Exception as error:
        catalog = {}
        st.error(f"Không thể quét dataset: {error}")
    with source_right:
        version = st.selectbox(
            "Phiên bản metadata",
            list(catalog) if catalog else ["Không tìm thấy"],
            disabled=not catalog,
        )

    submitted = False
    if catalog:
        profile = catalog[version]
        gt_class = "gt-ready" if profile["has_ground_truth"] else "gt-missing"
        gt_text = "Sẵn sàng" if profile["has_ground_truth"] else "Không có"
        st.markdown(
            f"""
            <div class="dataset-ribbon">
              <div class="dataset-stat"><b>{profile['scene_count']:,}</b><span>Scene</span></div>
              <div class="dataset-stat"><b>{profile['sample_count']:,}</b><span>Keyframe</span></div>
              <div class="dataset-stat"><b>{profile['available_lidar_count']:,}</b><span>LiDAR cục bộ</span></div>
              <div class="dataset-stat"><b>{profile['annotation_count']:,}</b><span>Annotation</span></div>
              <div class="dataset-stat"><b class="{gt_class}">{gt_text}</b><span>Ground truth</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if not profile["has_ground_truth"]:
            st.warning("Phiên bản này không có ground truth nên chưa thể tạo Teacher Pack và chạy GT fidelity.")
        if profile["available_lidar_count"] < profile["sample_count"]:
            st.info(
                f"Đã có {profile['ready_scene_count']:,}/{profile['scene_count']:,} scene đầy đủ LiDAR. "
                "Danh sách bên dưới chỉ hiển thị scene có thể convert ngay."
            )

        if version == "v1.0-trainval":
            trainval_parts = scan_trainval_parts(dataset)
            downloaded_parts = sum(part["downloaded_count"] > 0 for part in trainval_parts)
            downloaded_assets = sum(part["downloaded_count"] for part in trainval_parts)
            st.markdown(
                f'<div class="trainval-summary"><b>Danh mục Trainval · 10 part × 85 scene</b>'
                f'<span>{downloaded_parts}/10 part · {downloaded_assets}/50 gói đã có</span></div>',
                unsafe_allow_html=True,
            )
            for part in trainval_parts:
                expanded = part["downloaded_count"] > 0
                with st.expander(
                    f"Part {part['number']:02d} · 85 scene · {part['downloaded_count']}/5 gói đã có",
                    expanded=expanded,
                ):
                    rows = []
                    for asset in part["assets"]:
                        if asset["downloaded"]:
                            detail = "Đã giải nén" if asset["extracted"] else "Đã tải"
                            size = readable_size(asset["archive_size_bytes"])
                            status = f"{detail} · {size}" if size else detail
                            status_class = "ready"
                        else:
                            status = "Chưa tải"
                            status_class = ""
                        rows.append(
                            f'<div class="asset-row"><div><div class="asset-name">{asset["label"]}</div>'
                            f'<div class="asset-copy">{asset["filename"]}</div></div>'
                            f'<div class="asset-copy">{asset["description"]}</div>'
                            f'<span class="asset-status {status_class}">{status}</span></div>'
                        )
                    st.markdown("".join(rows), unsafe_allow_html=True)

        ready_scenes = [scene for scene in profile["scenes"] if scene["is_ready"]]
        scene_names = [scene["name"] for scene in ready_scenes]
        scene_labels = {
            scene["name"]: f"{scene['name']} · {scene['available_lidar_count']} frame"
            for scene in ready_scenes
        }
        default_scenes = (
            scene_names[:1]
            if profile["available_lidar_count"] < profile["sample_count"]
            else []
        )
        with st.form("converter", border=True):
            selected_scenes = st.multiselect(
                "Scene cần convert",
                scene_names,
                default=default_scenes,
                format_func=lambda name: scene_labels[name],
                placeholder="Để trống để dùng tất cả scene",
                help="Chỉ chọn một vài scene khi pilot; để trống để lấy mẫu trên toàn bộ phiên bản.",
            )
            mode_col, frame_col, job_col, seed_col = st.columns([1.25, 1, 1, 1])
            with mode_col:
                mode_label = st.selectbox("Cách lấy frame", ["Ngẫu nhiên phân tán", "Liên tiếp theo thời gian"])
            with frame_col:
                frame_count = st.number_input(
                    "Số frame",
                    min_value=1,
                    max_value=max(1, int(profile["sample_count"])),
                    value=min(80, max(1, int(profile["sample_count"]))),
                )
            with job_col:
                job_count = st.number_input(
                    "Số job",
                    min_value=1,
                    max_value=min(20, max(1, int(profile["sample_count"]))),
                    value=min(5, max(1, int(profile["sample_count"]))),
                )
            with seed_col:
                seed = st.number_input("Seed tái lập", min_value=0, value=43)
            submitted = st.form_submit_button(
                "Khởi tạo Teaching Pack",
                type="primary",
                use_container_width=True,
                disabled=not profile["has_ground_truth"] or not ready_scenes,
            )

    if submitted:
        try:
            with st.status("Đang xây dựng pipeline dữ liệu…", expanded=True) as status:
                st.write("Đọc bảng metadata và chọn keyframe xác định")
                st.write("Chuyển ground truth sang hệ tọa độ LIDAR_TOP")
                result = create_teaching_run(
                    Path(dataset),
                    DEFAULT_RUNS,
                    version=version,
                    max_samples=int(frame_count),
                    seed=int(seed),
                    job_count=int(job_count),
                    scene_names=selected_scenes,
                    selection_mode=(
                        "random" if mode_label == "Ngẫu nhiên phân tán" else "sequential"
                    ),
                )
                st.write("Đóng gói Velodyne XYZI, cân bằng job và chạy validator")
                st.session_state["conversion"] = result
                st.session_state["teacher_dir"] = str(Path(result["pack_dir"]) / "teacher")
                status.update(label="Teaching pack đã sẵn sàng", state="complete")
        except Exception as error:
            st.error(f"Không thể convert: {error}")

    result = st.session_state.get("conversion")
    if result:
        validation, metadata, cvat = result["validation"], result["metadata"], result["cvat"]
        st.markdown("<br>", unsafe_allow_html=True)
        section_header("Validation report", "Kết quả build", "Các chỉ số được tính trực tiếp trên pack vừa tạo, không dùng dữ liệu minh họa.")
        a, b, c, d = st.columns(4)
        with a:
            metric_card("Frame LiDAR", f"{metadata['sample_count']}", "Keyframe đã chọn", "violet")
        with b:
            metric_card("GT cuboid", f"{metadata['box_count']:,}", "Trong Teacher Pack", "cyan")
        with c:
            metric_card("Import success", f"{validation['import_success']:.1%}", "Asset và checksum", "green")
        with d:
            metric_card("GT fidelity", f"{validation['gt_fidelity']:.1%}", "Schema và hình học", "amber")
        st.markdown(f'<div class="success-banner"><b>✓ Pipeline hoàn tất · {cvat["job_count"]} job đã cân bằng</b><span>{cvat["point_count"]:,} điểm LiDAR · {cvat.get("camera_count", 0):,} ảnh camera · run {result["run_id"]}</span></div>', unsafe_allow_html=True)

        chart_left, chart_right = st.columns([1, 1.35])
        with chart_left:
            with st.container(border=True):
                st.markdown('<div class="chart-card-title">Khối lượng theo job</div><div class="chart-card-copy">Số cuboid được phân cho từng thành viên</div>', unsafe_allow_html=True)
                job_df = pd.DataFrame({"Job": [f"TV{i + 1}" for i in range(len(cvat["job_box_counts"]))], "Cuboid": cvat["job_box_counts"]})
                job_chart = alt.Chart(job_df).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#22d3ee").encode(
                    x=alt.X("Job:N", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("Cuboid:Q", title=None, scale=alt.Scale(zero=True)),
                    tooltip=["Job", alt.Tooltip("Cuboid", format=",")]).properties(height=230)
                st.altair_chart(job_chart, use_container_width=True)
        with chart_right:
            with st.container(border=True):
                st.markdown('<div class="chart-card-title">Phân bố lớp annotation</div><div class="chart-card-copy">Top class trong bộ ground truth đã chuẩn hóa</div>', unsafe_allow_html=True)
                class_df = pd.DataFrame([{"Class": name.replace("_", " ").title(), "Cuboid": count} for name, count in metadata["teaching_class_counts"].items()]).sort_values("Cuboid", ascending=False)
                class_chart = alt.Chart(class_df).mark_bar(cornerRadiusEnd=5, color="#8b5cf6").encode(
                    x=alt.X("Cuboid:Q", title=None), y=alt.Y("Class:N", sort="-x", title=None),
                    tooltip=["Class", alt.Tooltip("Cuboid", format=",")]).properties(height=230)
                st.altair_chart(class_chart, use_container_width=True)

        section_header("Export center", "Tải gói đầu ra", "Student và Teacher được đóng gói riêng để tránh làm lộ đáp án.")
        first, second, third = st.columns(3)
        with first:
            with st.container(border=True):
                st.markdown('<div class="download-title">Student workspace</div><div class="download-copy">Point cloud PCD XYZI cùng sáu camera đã calibration, sẵn sàng tạo task CVAT.</div>', unsafe_allow_html=True)
                download(result["student_zip"], "Tải Student CVAT ZIP", "application/zip", "student")
                download(result["labels_json"], "Tải 11 nhãn cuboid", "application/json", "labels")
        with second:
            with st.container(border=True):
                st.markdown('<div class="download-title">Teacher workspace</div><div class="download-copy">Ground truth LIDAR_TOP dùng để hướng dẫn và chấm.</div>', unsafe_allow_html=True)
                download(result["teacher_zip"], "Tải Teacher Pack", "application/zip", "teacher")
                download(result["assignments_csv"], "Tải phân công 5 job", "text/csv", "assignments")
        with third:
            with st.container(border=True):
                st.markdown('<div class="download-title">Audit & reproducibility</div><div class="download-copy">Thông tin run, chỉ số kiểm tra và đường dẫn đầu ra.</div>', unsafe_allow_html=True)
                download(result["report_json"], "Tải báo cáo convert", "application/json", "report")
                with st.expander("Đường dẫn run"):
                    st.code(result["run_dir"], language=None)

with evaluate_tab:
    section_header("Evaluation studio", "Chấm bài cuboid 3D", "So sánh bài nộp với Teacher Ground Truth bằng class và khoảng cách tâm cuboid.")
    st.markdown('<div class="info-strip"><strong>◎</strong><p>ZIP bài nộp cần chứa các file <code>&lt;sample_token&gt;.json</code>. Bộ chấm ghép cuboid cùng class trong ngưỡng tâm đã chọn.</p></div>', unsafe_allow_html=True)
    generated = st.session_state.get("conversion")
    default_teacher = Path(generated["pack_dir"]) / "teacher" if generated else PROJECT_ROOT / "pack" / "teacher"
    if "teacher_dir" not in st.session_state:
        st.session_state["teacher_dir"] = str(default_teacher)
    with st.container(border=True):
        teacher_dir = st.text_input("Thư mục Teacher", key="teacher_dir")
        upload_col, threshold_col = st.columns([1.6, 1])
        with upload_col:
            submission = st.file_uploader("Bài nộp của sinh viên (.zip)", type=["zip"])
        with threshold_col:
            threshold = st.slider("Ngưỡng ghép tâm (m)", 0.25, 5.0, 2.0, 0.25)
        grade = st.button("Chạy bộ chấm", type="primary", disabled=submission is None, use_container_width=True)
    if grade:
        try:
            with tempfile.TemporaryDirectory(prefix="m43-submission-") as directory:
                submission_dir = extract_submission_zip(submission.getvalue(), Path(directory))
                score = score_submission(Path(teacher_dir), submission_dir, threshold)
            st.session_state["score"] = score
        except Exception as error:
            st.error(f"Không thể chấm bài: {error}")

    score = st.session_state.get("score")
    if score:
        section_header("Scoring report", "Đối soát số lượng cuboid", "So sánh trực tiếp bài nộp với Teacher Ground Truth trên toàn bộ frame được giao.")
        completion = (
            score["matched_cuboid_count"] / score["ground_truth_cuboid_count"]
            if score["ground_truth_cuboid_count"]
            else 0.0
        )
        st.markdown(
            f"""
            <div class="score-ledger">
              <div class="score-ledger-card"><span>Tổng GT yêu cầu</span><b>{score['ground_truth_cuboid_count']:,}</b><small>cuboid chuẩn của giáo viên</small></div>
              <div class="score-ledger-card"><span>Sinh viên đã vẽ</span><b>{score['submitted_cuboid_count']:,}</b><small>tổng cuboid trong bài nộp</small></div>
              <div class="score-ledger-card good"><span>Ghép đúng</span><b>{score['matched_cuboid_count']:,}</b><small>{completion:.1%} khối lượng yêu cầu</small></div>
              <div class="score-ledger-card warn"><span>Còn thiếu</span><b>{score['missing_cuboid_count']:,}</b><small>GT chưa có cuboid đạt ngưỡng</small></div>
              <div class="score-ledger-card bad"><span>Dư hoặc sai</span><b>{score['extra_cuboid_count']:,}</b><small>không ghép được với GT</small></div>
            </div>
            <div class="score-explain"><b>Cách đọc:</b> Ghép đúng = cùng lớp và tâm nằm trong ngưỡng {score['center_threshold_m']:.2f} m. Còn thiếu là GT chưa được ghép; dư hoặc sai là cuboid sinh viên không khớp GT.</div>
            """,
            unsafe_allow_html=True,
        )
        a, b, c, d = st.columns(4)
        with a:
            metric_card("Precision", f"{score['precision']:.2%}", "Độ chính xác", "violet")
        with b:
            metric_card("Recall", f"{score['recall']:.2%}", "Độ bao phủ", "cyan")
        with c:
            metric_card("Sai số tâm", f"{score['center_mae_m'] or 0:.3f} m", "Center MAE", "amber")
        with d:
            metric_card("Frame đã nộp", f"{score['submitted_frame_count']}/{score['teacher_frame_count']}", f"Thiếu {score['missing_frame_count']} frame", "green")
        st.download_button("Tải báo cáo chấm JSON", json.dumps(score, ensure_ascii=False, indent=2), "scoring-report.json", "application/json", use_container_width=True)
        with st.expander("Chi tiết từng frame"):
            frame_rows = [
                {
                    "Sample token": row["sample_token"],
                    "GT cuboid": row["ground_truth_cuboids"],
                    "Đã vẽ": row["submitted_cuboids"],
                    "Ghép đúng": row["matched_cuboids"],
                    "Thiếu": row["missing_cuboids"],
                    "Dư / sai": row["extra_cuboids"],
                }
                for row in score["per_frame"]
            ]
            st.dataframe(frame_rows, use_container_width=True, hide_index=True)

with usage_tab:
    section_header("User guide", "Hướng dẫn sử dụng từ đầu đến cuối", "Quy trình dành cho người chuẩn bị dữ liệu, sinh viên gán nhãn và giảng viên chấm bài.")
    st.markdown(
        """
        <div class="guide-grid">
          <div class="guide-card"><div class="num">BƯỚC 01 · DATASET</div><h3>Chuẩn bị nuScenes</h3><p>Giải nén metadata và các gói LiDAR, camera vào cùng thư mục <code>data/nuscenes</code>. App tự nhận diện Mini và Trainval.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 02 · CONVERT</div><h3>Tạo Teaching Pack</h3><p>Chọn phiên bản, scene, số frame, số job và seed. App tạo Student ZIP, Teacher Pack, nhãn và file phân công.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 03 · CVAT</div><h3>Tạo task 3D</h3><p>Nạp Student ZIP vào CVAT. Kiểm tra mỗi frame có point cloud và tối đa sáu ảnh camera liên quan trước khi giao job.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 04 · ANNOTATE</div><h3>Vẽ cuboid</h3><p>Sinh viên chọn đúng lớp, đặt tâm, kích thước và yaw theo cụm điểm. Teacher Pack không chia sẻ cho sinh viên.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 05 · EXPORT</div><h3>Xuất bài nộp</h3><p>Đóng gói các file <code>&lt;sample_token&gt;.json</code> thành ZIP. Tên token phải giữ nguyên để bộ chấm ghép đúng frame.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 06 · SCORE</div><h3>Đọc báo cáo chấm</h3><p>Ưu tiên tổng GT, số đã vẽ, số ghép đúng, số thiếu và số dư. Sau đó dùng precision, recall và sai số tâm để giải thích chất lượng.</p></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown("#### Kiểm tra nhanh khi CVAT chỉ hiện LiDAR")
        st.markdown(
            "Mở task đã tạo từ Student ZIP mới nhất, chọn bố cục **3D + Related images**, rồi kiểm tra "
            "thư mục `related_images/` trong ZIP. Gói đã kiểm chứng có **60 ảnh camera cho 10 frame**. "
            "Task mẫu cục bộ: [CVAT task 33](http://localhost:8080/tasks/33/jobs/33)."
        )
    guide_path = PROJECT_ROOT / "docs" / "USER_GUIDE.md"
    if guide_path.exists():
        download(str(guide_path), "Tải hướng dẫn Markdown", "text/markdown", "user-guide")

with report_tab:
    section_header("Project report", "Báo cáo dự án M43", "Tóm tắt đúng yêu cầu đầu ra, kiến trúc, kết quả đã kiểm chứng và phần việc của nhóm 5 thành viên.")
    st.markdown(
        '<p class="report-lead">Dự án xây dựng một pipeline học liệu cho bài gán nhãn cuboid 3D. '
        'Pipeline nhận dữ liệu nuScenes, chuyển LiDAR sang định dạng CVAT, ghép ngữ cảnh camera, '
        'giữ riêng ground truth cho giảng viên và cung cấp bộ chấm định lượng.</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="report-grid">
          <div class="report-card"><span>Đầu vào</span><h3>nuScenes Mini và Trainval</h3><p>Metadata, LIDAR_TOP, sáu camera, calibration và annotation gốc.</p></div>
          <div class="report-card"><span>Đầu ra bắt buộc</span><h3>Student, Teacher, Converter</h3><p>Student ZIP cho CVAT, Teacher GT, labels, assignments, validator, scorer và hướng dẫn.</p></div>
          <div class="report-card"><span>Giá trị đo</span><h3>Import success và GT fidelity</h3><p>Kiểm tra asset/checksum và tính hợp lệ của ground truth sau biến đổi tọa độ.</p></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    left, right = st.columns([1, 1])
    with left:
        with st.container(border=True):
            st.markdown("#### Kết quả đã kiểm chứng")
            st.markdown(
                """
                <div class="verified-line"><span>Subset thử nghiệm</span><b>10 keyframe</b></div>
                <div class="verified-line"><span>Point cloud</span><b>346.976 điểm</b></div>
                <div class="verified-line"><span>Camera liên quan</span><b>60 ảnh · 6 kênh</b></div>
                <div class="verified-line"><span>Ground truth</span><b>123 cuboid</b></div>
                <div class="verified-line"><span>Import success</span><b>100%</b></div>
                <div class="verified-line"><span>GT fidelity</span><b>100%</b></div>
                <div class="verified-line"><span>Phân việc</span><b>5 job · 25/25/25/24/24 cuboid</b></div>
                """,
                unsafe_allow_html=True,
            )
    with right:
        with st.container(border=True):
            st.markdown("#### Phân công nhóm 5 thành viên")
            st.markdown(
                """
                <div class="role-row"><strong>TV1</strong><b>Lead và tích hợp</b><span>Scope, cấu hình, release và demo cuối.</span></div>
                <div class="role-row"><strong>TV2</strong><b>Dữ liệu</b><span>Loader, subset, camera asset và data card.</span></div>
                <div class="role-row"><strong>TV3</strong><b>Hình học</b><span>Biến đổi tọa độ, quaternion và kiểm thử fidelity.</span></div>
                <div class="role-row"><strong>TV4</strong><b>CVAT và QA</b><span>Exporter PCD, task, validator và kiểm thử import.</span></div>
                <div class="role-row"><strong>TV5</strong><b>Giảng dạy và UX</b><span>Hướng dẫn, rubric, scorer, báo cáo và slide.</span></div>
                """,
                unsafe_allow_html=True,
            )
    st.info("Giới hạn hiện tại: GT fidelity kiểm tra schema và hình học; nhóm vẫn cần duyệt trực quan cuboid trong CVAT trước khi phát hành chính thức.")
    report_docx = DELIVERABLES / "M43_Project_Report.docx"
    report_md = PROJECT_ROOT / "docs" / "PROJECT_REPORT.md"
    dl1, dl2 = st.columns(2)
    with dl1:
        if report_docx.exists():
            download(str(report_docx), "Tải báo cáo Word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "report-docx")
    with dl2:
        if report_md.exists():
            download(str(report_md), "Tải nội dung báo cáo", "text/markdown", "report-md")

with presentation_tab:
    section_header("Presentation mode", "Kịch bản thuyết trình trước giáo viên", "Luồng 8 đến 10 phút, có bằng chứng chạy thật và kết luận gắn đúng yêu cầu đề án.")
    st.markdown(
        """
        <div class="guide-grid">
          <div class="guide-card"><div class="num">PHÚT 00–01 · BÀI TOÁN</div><h3>Yêu cầu của đề án</h3><p>Nêu bốn đầu ra: Student, Teacher, converter và instructions; hai KPI là Import success và GT fidelity.</p></div>
          <div class="guide-card"><div class="num">PHÚT 01–03 · KIẾN TRÚC</div><h3>Luồng chuyển đổi</h3><p>Giải thích Global sang Ego sang LIDAR_TOP, PCD XYZI và sáu camera có calibration.</p></div>
          <div class="guide-card"><div class="num">PHÚT 03–06 · DEMO</div><h3>Web app và CVAT</h3><p>Chạy converter với 10 frame, tải Student ZIP, mở task 33 và đổi giữa LiDAR với related images.</p></div>
          <div class="guide-card"><div class="num">PHÚT 06–08 · ĐO LƯỜNG</div><h3>Kết quả kiểm chứng</h3><p>Trình bày 123 cuboid, 60 ảnh camera, Import success 100% và GT fidelity 100%.</p></div>
          <div class="guide-card"><div class="num">PHÚT 08–09 · NHÓM</div><h3>Phân công 5 thành viên</h3><p>Cho thấy mỗi người có deliverable riêng và có review chéo, thay vì chia đều nhưng không có owner.</p></div>
          <div class="guide-card"><div class="num">PHÚT 09–10 · KẾT LUẬN</div><h3>Giá trị và giới hạn</h3><p>Nhấn mạnh pipeline tái lập, chống lộ GT và chấm định lượng; nêu rõ vẫn cần QA trực quan.</p></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown("#### Thông điệp kết luận")
        st.markdown("Dự án dùng CVAT làm công cụ gán nhãn. Phần nhóm xây dựng là **pipeline chuyển đổi có thể tái lập**, **quản lý ground truth an toàn**, **chia tải cho nhóm** và **chấm bài định lượng**.")
    talk_path = PROJECT_ROOT / "docs" / "PRESENTATION_SCRIPT.md"
    if talk_path.exists():
        download(str(talk_path), "Tải lời thuyết trình", "text/markdown", "presentation-script")
