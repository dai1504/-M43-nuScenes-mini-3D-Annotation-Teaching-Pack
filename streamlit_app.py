"""Polished web UI for the nuScenes-mini → CVAT teaching workflow."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from m43_pack.qa import (  # noqa: E402
    BOX_EDGES,
    cuboid_corners,
    inspect_teacher_frame,
    inspect_teacher_pack,
    teacher_samples,
)
from m43_pack.scorer import compare_frame_boxes, score_submission  # noqa: E402
from m43_pack.web import (  # noqa: E402
    create_teaching_run,
    discover_nuscenes_datasets,
    discover_trainval_parts,
    extract_submission_zip,
)


DEFAULT_DATASET = PROJECT_ROOT / "data" / "nuscenes"
DEFAULT_RUNS = PROJECT_ROOT / "artifacts" / "web_runs"
DELIVERABLES = PROJECT_ROOT / "deliverables"
VERIFIED_RUN = PROJECT_ROOT / "artifacts" / "web_runs" / "20261130-142140-7b6f90"
DEMO_PACK = PROJECT_ROOT / "demo_data" / "pack"


@st.cache_data(show_spinner=False)
def scan_dataset(path: str):
    return discover_nuscenes_datasets(Path(path))


@st.cache_data(show_spinner=False)
def scan_trainval_parts(path: str):
    return discover_trainval_parts(Path(path))


def scan_teacher_samples(path: str):
    return teacher_samples(Path(path))


def inspect_qa_frame(path: str, sample_token: str):
    return inspect_teacher_frame(Path(path), sample_token)


@st.cache_data(show_spinner=False)
def pack_zip_bytes(pack_root: str) -> bytes:
    root = Path(pack_root)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(root.parent))
    return buffer.getvalue()


@st.cache_data(show_spinner=False)
def submission_template_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        manifest = json.loads((DEMO_PACK / "teacher" / "manifest.json").read_text(encoding="utf-8"))
        for sample in manifest["samples"]:
            payload = {
                "sample_token": sample["sample_token"],
                "coordinate_frame": "LIDAR_TOP",
                "boxes": [],
            }
            archive.writestr(
                f"{sample['sample_token']}.json",
                json.dumps(payload, ensure_ascii=False, indent=2),
            )
        archive.writestr(
            "README.txt",
            "Mỗi file tương ứng một frame. Thêm cuboid vào mảng boxes và giữ nguyên sample_token.",
        )
    return buffer.getvalue()


def materialize_uploaded_pack(payload: bytes) -> Path:
    digest = hashlib.sha256(payload).hexdigest()[:16]
    destination = DEFAULT_RUNS / "qa_uploads" / digest
    teacher_manifest = destination / "pack" / "teacher" / "manifest.json"
    if not teacher_manifest.exists():
        destination.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            total_size = sum(item.file_size for item in archive.infolist())
            if total_size > 250 * 1024 * 1024:
                raise ValueError("Teaching Pack sau giải nén vượt quá 250 MB")
            root = destination.resolve()
            for item in archive.infolist():
                target = (destination / item.filename).resolve()
                if target != root and root not in target.parents:
                    raise ValueError("ZIP chứa đường dẫn không an toàn")
            archive.extractall(destination)
        candidates = list(destination.rglob("teacher/manifest.json"))
        if not candidates:
            raise ValueError("Không tìm thấy teacher/manifest.json trong ZIP")
        return candidates[0].parent
    return teacher_manifest.parent


def materialize_submission(payload: bytes) -> Path:
    digest = hashlib.sha256(payload).hexdigest()[:16]
    destination = DEFAULT_RUNS / "comparison_submissions" / digest
    if not destination.is_dir() or not any(destination.glob("*.json")):
        extract_submission_zip(payload, destination)
    return destination


def demo_student_boxes(truth_boxes: list[dict]) -> list[dict]:
    """Create a deterministic imperfect submission for the public comparison demo."""
    predictions = json.loads(json.dumps(truth_boxes[:-1]))
    for index, box in enumerate(predictions):
        box["center_xyz_m"][0] += 0.25 + index * 0.08
        box["center_xyz_m"][1] -= 0.12
        box["yaw_rad"] = float(box["yaw_rad"]) + 0.04
    if truth_boxes:
        extra = json.loads(json.dumps(truth_boxes[0]))
        extra["annotation_token"] = "student-extra-cuboid"
        extra["center_xyz_m"] = [-22.0, 18.0, -0.7]
        predictions.append(extra)
    return predictions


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
        width="stretch",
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
      .qa-hero {position:relative;overflow:hidden;padding:1.45rem 1.55rem;margin:.6rem 0 1rem;border-radius:20px;
        border:1px solid rgba(34,211,238,.25);background-color:#091722;
        background-image:linear-gradient(rgba(34,211,238,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(34,211,238,.035) 1px,transparent 1px);
        background-size:24px 24px;box-shadow:inset 0 1px 0 rgba(255,255,255,.03);}
      .qa-hero:after {content:"QA";position:absolute;right:1.3rem;top:-.8rem;color:rgba(34,211,238,.06);
        font-size:7rem;font-weight:900;letter-spacing:-.08em;}
      .qa-kicker {color:#67e8f9;font-size:.66rem;font-weight:900;letter-spacing:.18em;text-transform:uppercase;}
      .qa-hero h3 {color:#f8fafc;font-size:1.45rem;margin:.42rem 0 .32rem;letter-spacing:-.025em;}
      .qa-hero p {color:#8fa4b8;max-width:760px;margin:0;line-height:1.55;font-size:.86rem;}
      .qa-strip {display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.65rem;margin:.75rem 0 1rem;}
      .qa-stat {padding:.9rem 1rem;border-radius:14px;background:#0a1621;border:1px solid #1e3447;}
      .qa-stat span {display:block;color:#6f879a;font-size:.64rem;font-weight:850;letter-spacing:.11em;text-transform:uppercase;}
      .qa-stat b {display:block;color:#f8fafc;font-size:1.35rem;margin:.24rem 0 0;}
      .qa-stat.good b {color:#6ee7b7}.qa-stat.warn b {color:#fcd34d}.qa-stat.bad b {color:#fca5a5}
      .qa-note {padding:.8rem 1rem;border-left:3px solid #22d3ee;background:rgba(34,211,238,.055);color:#9fb0c2;
        font-size:.78rem;line-height:1.55;margin:.5rem 0 1rem;}
      .release-gate {display:grid;grid-template-columns:1.4fr .8fr;gap:1rem;padding:1.15rem 1.25rem;
        border:1px solid rgba(52,211,153,.25);border-radius:18px;background:linear-gradient(120deg,rgba(52,211,153,.08),rgba(34,211,238,.035));margin:1rem 0;}
      .release-gate.blocked {border-color:rgba(251,191,36,.3);background:linear-gradient(120deg,rgba(251,191,36,.08),rgba(248,113,113,.035));}
      .release-gate span {color:#6ee7b7;font-size:.68rem;font-weight:900;letter-spacing:.13em;text-transform:uppercase;}
      .release-gate.blocked span {color:#fcd34d}.release-gate h4 {color:#f8fafc;margin:.35rem 0 .2rem;font-size:1.08rem;}
      .release-gate p {color:#8295a8;margin:0;font-size:.78rem;line-height:1.5}.release-score {text-align:right;align-self:center;}
      .release-score b {display:block;color:#f8fafc;font-size:1.8rem}.release-score small {color:#71869b;font-size:.68rem;text-transform:uppercase;letter-spacing:.1em;}
      .team-card {padding:1rem;border-radius:16px;background:#0b1722;border:1px solid #20364a;min-height:148px;}
      .team-card .team-id {color:#67e8f9;font-size:.64rem;font-weight:900;letter-spacing:.12em}.team-card h4 {color:#f8fafc;margin:.4rem 0 .15rem;font-size:.96rem;}
      .team-card p {color:#7f91a8;font-size:.72rem;line-height:1.45;margin:.2rem 0 .75rem}.team-load {display:flex;justify-content:space-between;color:#cbd5e1;font-size:.72rem;}
      .camera-kicker {color:#67e8f9;font-size:.68rem;font-weight:900;letter-spacing:.14em;text-transform:uppercase;margin-top:1.2rem;}
      .compare-hero {display:grid;grid-template-columns:1.5fr 1fr;gap:1rem;padding:1.3rem 1.4rem;border-radius:20px;
        border:1px solid rgba(167,139,250,.26);background:linear-gradient(125deg,rgba(124,58,237,.13),rgba(34,211,238,.04));margin:.65rem 0 1rem;}
      .compare-hero span {color:#c4b5fd;font-size:.66rem;font-weight:900;letter-spacing:.15em;text-transform:uppercase}.compare-hero h3 {color:#f8fafc;margin:.38rem 0 .25rem;font-size:1.3rem;}
      .compare-hero p {color:#8799ac;font-size:.8rem;line-height:1.55;margin:0}.compare-legend {display:grid;grid-template-columns:1fr 1fr;gap:.55rem;align-content:center;}
      .legend-chip {display:flex;align-items:center;gap:.5rem;color:#cbd5e1;font-size:.72rem}.legend-chip i {width:12px;height:12px;border-radius:4px;box-shadow:0 0 14px currentColor;}
      .pack-gate {padding:1.2rem 1.3rem;border-radius:18px;border:1px solid rgba(34,211,238,.24);background:#091722;margin-top:1.2rem;}
      .pack-gate h4 {color:#f8fafc;margin:.2rem 0 .25rem}.pack-gate p {color:#8195a8;font-size:.78rem;margin:0 0 .8rem;line-height:1.5}
      code {color:#c4b5fd!important;background:#151f31!important;}
      @media(max-width:760px){.hero{padding:26px 22px}.guide-grid,.report-grid{grid-template-columns:1fr}.hero-meta{gap:.7rem}.dataset-ribbon{grid-template-columns:repeat(2,1fr)}.score-ledger{grid-template-columns:repeat(2,1fr)}.qa-strip{grid-template-columns:repeat(2,1fr)}.release-gate{grid-template-columns:1fr}.release-score{text-align:left}.role-row{grid-template-columns:64px 1fr}.role-row span{grid-column:2}}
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

convert_tab, qa_tab, compare_tab, evaluate_tab, team_tab, usage_tab, report_tab, presentation_tab = st.tabs(
    ["◈  Converter", "⌖  3D QA Studio", "⇄  GT Compare", "◎  Chấm bài", "◆  Team Dashboard", "▤  Hướng dẫn", "◫  Báo cáo dự án", "▶  Thuyết trình"]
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

    if not catalog and DEMO_PACK.is_dir():
        st.markdown(
            """
            <div class="info-strip"><strong>☁</strong><p><b>Cloud demo đang hoạt động.</b> Bộ dữ liệu
            mô phỏng tích hợp sẵn dùng cho 3D QA Studio và bộ chấm. Để chạy converter với nuScenes-mini
            thật, hãy clone dự án và đặt dataset vào <code>data/nuscenes</code>.</p></div>
            """,
            unsafe_allow_html=True,
        )
        demo_left, demo_right = st.columns(2)
        with demo_left:
            st.download_button(
                "Tải Teaching Pack demo",
                pack_zip_bytes(str(DEMO_PACK)),
                "m43-demo-teaching-pack.zip",
                "application/zip",
                width="stretch",
            )
        with demo_right:
            st.download_button(
                "Tải submission template",
                submission_template_zip(),
                "m43-submission-template.zip",
                "application/zip",
                width="stretch",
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
                width="stretch",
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
                st.altair_chart(job_chart, width="stretch")
        with chart_right:
            with st.container(border=True):
                st.markdown('<div class="chart-card-title">Phân bố lớp annotation</div><div class="chart-card-copy">Top class trong bộ ground truth đã chuẩn hóa</div>', unsafe_allow_html=True)
                class_df = pd.DataFrame([{"Class": name.replace("_", " ").title(), "Cuboid": count} for name, count in metadata["teaching_class_counts"].items()]).sort_values("Cuboid", ascending=False)
                class_chart = alt.Chart(class_df).mark_bar(cornerRadiusEnd=5, color="#8b5cf6").encode(
                    x=alt.X("Cuboid:Q", title=None), y=alt.Y("Class:N", sort="-x", title=None),
                    tooltip=["Class", alt.Tooltip("Cuboid", format=",")]).properties(height=230)
                st.altair_chart(class_chart, width="stretch")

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

with qa_tab:
    section_header(
        "Quality control workspace",
        "3D Quality Assurance Studio",
        "Duyệt Teacher Ground Truth trên point cloud trước khi phát hành cho giảng viên và bộ chấm.",
    )
    st.markdown(
        """
        <div class="qa-hero">
          <div class="qa-kicker">Teacher Pack · Release Gate</div>
          <h3>Geometry đúng chưa đủ — cuboid phải thực sự ôm cụm điểm</h3>
          <p>Studio tính lại point support cho từng hộp, phát hiện kích thước hoặc quaternion bất thường,
          rồi hiển thị wireframe 3D để người phụ trách QA quyết định đạt, cần xem lại hay lỗi.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    generated = st.session_state.get("conversion")
    verified_teacher = VERIFIED_RUN / "pack" / "teacher"
    demo_teacher = DEMO_PACK / "teacher"
    local_teacher = (
        Path(generated["pack_dir"]) / "teacher"
        if generated
        else verified_teacher if verified_teacher.is_dir()
        else PROJECT_ROOT / "pack" / "teacher"
    )
    source_mode = st.radio(
        "Nguồn dữ liệu QA",
        ["Demo tích hợp", "Upload Teaching Pack ZIP", "Thư mục cục bộ"],
        index=2 if generated else 0,
        horizontal=True,
    )
    qa_teacher_dir = ""
    source_col, density_col = st.columns([2.1, 1])
    with source_col:
        if source_mode == "Demo tích hợp":
            qa_teacher_dir = str(demo_teacher)
            st.caption("☁ Point cloud mô phỏng theo đúng schema Teacher Pack, an toàn để trình diễn công khai.")
        elif source_mode == "Upload Teaching Pack ZIP":
            uploaded_pack = st.file_uploader(
                "Teaching Pack QA (.zip)",
                type=["zip"],
                help="ZIP cần chứa pack/teacher và pack/student/lidar.",
            )
            if uploaded_pack is not None:
                try:
                    qa_teacher_dir = str(materialize_uploaded_pack(uploaded_pack.getvalue()))
                    st.success("Đã mở Teaching Pack upload")
                except Exception as error:
                    st.error(f"Không thể mở ZIP: {error}")
        else:
            qa_teacher_dir = st.text_input(
                "Nguồn Teacher Pack",
                str(local_teacher),
                help="Thư mục chứa manifest.json và labels/. Point cloud được đọc từ student/ cùng run.",
            )
    with density_col:
        point_budget = st.select_slider(
            "Mật độ hiển thị",
            options=[5_000, 10_000, 20_000, 40_000],
            value=20_000,
            format_func=lambda value: f"{value // 1000}K điểm",
        )

    qa_samples = []
    if qa_teacher_dir:
        try:
            qa_samples = scan_teacher_samples(qa_teacher_dir)
        except Exception as error:
            st.error(f"Không thể mở Teacher Pack: {error}")
    elif source_mode == "Upload Teaching Pack ZIP":
        st.info("Chọn Teaching Pack ZIP để bắt đầu kiểm tra.")

    if qa_samples:
        token_options = [row["sample_token"] for row in qa_samples]
        token_labels = {
            row["sample_token"]: f"Frame {index + 1:02d} · {row['sample_token'][:12]}… · {len(row.get('cameras', []))} camera"
            for index, row in enumerate(qa_samples)
        }
        selected_token = st.selectbox(
            "Frame cần kiểm tra",
            token_options,
            format_func=lambda token: token_labels[token],
        )
        try:
            qa = inspect_qa_frame(qa_teacher_dir, selected_token)
        except Exception as error:
            qa = None
            st.error(f"Không thể phân tích frame: {error}")

        if qa:
            st.markdown(
                f"""
                <div class="qa-strip">
                  <div class="qa-stat"><span>LiDAR points</span><b>{qa['point_count']:,}</b></div>
                  <div class="qa-stat"><span>GT cuboid</span><b>{qa['box_count']:,}</b></div>
                  <div class="qa-stat good"><span>Đạt tự động</span><b>{qa['passed_count']:,}</b></div>
                  <div class="qa-stat warn"><span>Cần xem</span><b>{qa['review_count']:,}</b></div>
                  <div class="qa-stat bad"><span>Lỗi hình học</span><b>{qa['failed_count']:,}</b></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            filter_left, filter_right, filter_score = st.columns([1.2, 1.2, 1])
            all_classes = sorted({row["teaching_class"] for row in qa["box_results"]})
            with filter_left:
                selected_classes = st.multiselect(
                    "Lớp cuboid",
                    all_classes,
                    default=all_classes,
                    placeholder="Chọn lớp cần xem",
                )
            with filter_right:
                selected_status = st.multiselect(
                    "Trạng thái QA",
                    ["Đạt", "Cần xem", "Lỗi"],
                    default=["Đạt", "Cần xem", "Lỗi"],
                )
            with filter_score:
                st.metric("QA health", f"{qa['health_score']:.1%}", help="Tỷ lệ cuboid vượt qua kiểm tra tự động")

            visible_pairs = [
                (box, result)
                for box, result in zip(qa["boxes"], qa["box_results"])
                if result["teaching_class"] in selected_classes and result["status"] in selected_status
            ]
            points = qa["points"]
            if len(points) > point_budget:
                indices = np.linspace(0, len(points) - 1, point_budget, dtype=int)
                display_points = points[indices]
            else:
                display_points = points
            intensities = display_points[:, 3]
            high = float(np.percentile(intensities, 98)) if len(intensities) else 1.0
            scaled = np.clip(intensities / max(high, 1e-6), 0, 1)
            point_frame = pd.DataFrame(
                {
                    "x": display_points[:, 0],
                    "y": display_points[:, 1],
                    "z": display_points[:, 2],
                    "r": (35 + 55 * scaled).astype(int),
                    "g": (115 + 105 * scaled).astype(int),
                    "b": (150 + 105 * scaled).astype(int),
                }
            )
            class_palette = {
                "car": [34, 211, 238], "truck": [251, 191, 36], "bus": [167, 139, 250],
                "traffic_cone": [251, 113, 133], "construction_vehicle": [52, 211, 153],
            }
            status_palette = {"Đạt": [52, 211, 153], "Cần xem": [251, 191, 36], "Lỗi": [248, 113, 113]}
            edge_rows, center_rows = [], []
            for box, result in visible_pairs:
                corners = cuboid_corners(box)
                color = status_palette[result["status"]]
                for start, end in BOX_EDGES:
                    edge_rows.append({"path": [corners[start].tolist(), corners[end].tolist()], "color": color})
                center_rows.append(
                    {
                        "position": [float(v) for v in box["center_xyz_m"]],
                        "class": result["teaching_class"],
                        "status": result["status"],
                        "points": result["computed_points"],
                        "color": class_palette.get(result["teaching_class"], [147, 197, 253]),
                    }
                )
            layers = [
                pdk.Layer(
                    "PointCloudLayer",
                    point_frame,
                    get_position="[x, y, z]",
                    get_color="[r, g, b, 150]",
                    point_size=2,
                    coordinate_system="COORDINATE_SYSTEM.CARTESIAN",
                    pickable=False,
                ),
                pdk.Layer(
                    "PathLayer",
                    edge_rows,
                    get_path="path",
                    get_color="color",
                    get_width=3,
                    width_units="pixels",
                    coordinate_system="COORDINATE_SYSTEM.CARTESIAN",
                    pickable=False,
                ),
                pdk.Layer(
                    "ScatterplotLayer",
                    center_rows,
                    get_position="position",
                    get_fill_color="color",
                    get_radius=0.22,
                    radius_units="meters",
                    coordinate_system="COORDINATE_SYSTEM.CARTESIAN",
                    pickable=True,
                ),
            ]
            deck = pdk.Deck(
                layers=layers,
                views=[pdk.View(type="OrbitView", controller=True)],
                initial_view_state=pdk.ViewState(target=[0, 0, 0], zoom=5.2, rotation_x=58, rotation_orbit=-35),
                tooltip={"html": "<b>{class}</b><br/>QA: {status}<br/>Points in box: {points}"},
                map_style=None,
            )
            st.pydeck_chart(deck, width="stretch", height=610)
            st.markdown(
                '<div class="qa-note"><b>Điều khiển:</b> kéo để xoay · cuộn để zoom · rê chuột lên tâm hộp để xem lớp và số điểm. '
                'Wireframe xanh = đạt, vàng = cần xem, đỏ = lỗi hình học.</div>',
                unsafe_allow_html=True,
            )

            student_root = Path(qa_teacher_dir).parent / "student"
            camera_files = []
            for camera in qa["sample"].get("cameras", []):
                camera_file = camera.get("file")
                if camera_file and (student_root / camera_file).is_file():
                    camera_files.append((camera.get("channel", "CAMERA"), student_root / camera_file))
            st.markdown('<div class="camera-kicker">Six-camera sync viewer</div>', unsafe_allow_html=True)
            st.markdown("#### Ngữ cảnh camera đồng bộ")
            if camera_files:
                camera_columns = st.columns(3)
                for index, (channel, image_path) in enumerate(camera_files):
                    with camera_columns[index % 3]:
                        st.image(str(image_path), caption=channel, width="stretch")
            else:
                st.caption("Frame này chưa kèm ảnh camera. Point cloud và QA cuboid vẫn hoạt động bình thường.")

            qa_rows = []
            for row in qa["box_results"]:
                if row["teaching_class"] not in selected_classes or row["status"] not in selected_status:
                    continue
                center = row["center_xyz_m"]
                size = row["size_wlh_m"]
                qa_rows.append(
                    {
                        "Trạng thái": row["status"],
                        "Lớp": row["teaching_class"],
                        "Tâm X/Y/Z": " · ".join(f"{float(v):.2f}" for v in center),
                        "W/L/H": " · ".join(f"{float(v):.2f}" for v in size),
                        "Điểm metadata": row["source_points"],
                        "Điểm tính lại": row["computed_points"],
                        "Nhận xét": row["reason"],
                    }
                )
            st.markdown("#### QA inspector · từng cuboid")
            st.dataframe(qa_rows, width="stretch", hide_index=True)
            qa_export = {
                "sample_token": selected_token,
                "point_count": qa["point_count"],
                "box_count": qa["box_count"],
                "passed_count": qa["passed_count"],
                "review_count": qa["review_count"],
                "failed_count": qa["failed_count"],
                "health_score": qa["health_score"],
                "boxes": qa["box_results"],
            }
            st.download_button(
                "Tải QA report của frame",
                json.dumps(qa_export, ensure_ascii=False, indent=2),
                f"qa-{selected_token}.json",
                "application/json",
                width="stretch",
            )
            gate_ready = qa["review_count"] == 0 and qa["failed_count"] == 0
            gate_class = "release-gate" if gate_ready else "release-gate blocked"
            gate_title = "Frame đủ điều kiện phát hành" if gate_ready else "Frame đang bị chặn phát hành"
            gate_copy = (
                "Không còn cuboid cần xem hoặc lỗi hình học. Người phụ trách QA cần xác nhận lần cuối."
                if gate_ready
                else f"Còn {qa['review_count']} cuboid cần xem và {qa['failed_count']} lỗi hình học."
            )
            st.markdown(
                f'<div class="{gate_class}"><div><span>QA Release Gate</span><h4>{gate_title}</h4>'
                f'<p>{gate_copy}</p></div><div class="release-score"><b>{qa["health_score"]:.0%}</b>'
                '<small>health score</small></div></div>',
                unsafe_allow_html=True,
            )
            confirmed = st.checkbox(
                "Tôi xác nhận đã duyệt trực quan frame này",
                disabled=not gate_ready,
                key=f"release-confirm-{selected_token}",
            )
            certificate = {
                "release_gate": "approved" if gate_ready and confirmed else "pending",
                "sample_token": selected_token,
                "health_score": qa["health_score"],
                "review_count": qa["review_count"],
                "failed_count": qa["failed_count"],
                "confirmed_at_utc": datetime.now(timezone.utc).isoformat() if confirmed else None,
                "project": "M43 nuScenes-mini 3D Annotation Teaching Pack",
            }
            release_left, release_right = st.columns(2)
            with release_left:
                st.download_button(
                    "Phát hành chứng nhận QA",
                    json.dumps(certificate, ensure_ascii=False, indent=2),
                    f"release-{selected_token}.json",
                    "application/json",
                    disabled=not (gate_ready and confirmed),
                    width="stretch",
                )
            with release_right:
                st.download_button(
                    "Tải pack đã duyệt",
                    pack_zip_bytes(str(Path(qa_teacher_dir).parent)),
                    f"approved-pack-{selected_token[:8]}.zip",
                    "application/zip",
                    disabled=not (gate_ready and confirmed),
                    width="stretch",
                )

            st.markdown('<div class="pack-gate"><h4>Pack-wide Release Gate</h4>'
                        '<p>Quét toàn bộ frame, cộng dồn cuboid cần xem và lỗi hình học trước khi phát hành Teacher Pack.</p></div>',
                        unsafe_allow_html=True)
            if st.button("Quét toàn bộ Teaching Pack", key="audit-whole-pack", width="stretch"):
                with st.spinner("Đang kiểm tra point support và geometry trên toàn bộ frame…"):
                    st.session_state["pack_audit"] = inspect_teacher_pack(Path(qa_teacher_dir))
                    st.session_state["pack_audit_source"] = qa_teacher_dir
            pack_audit = (
                st.session_state.get("pack_audit")
                if st.session_state.get("pack_audit_source") == qa_teacher_dir
                else None
            )
            if pack_audit:
                audit_a, audit_b, audit_c, audit_d = st.columns(4)
                with audit_a:
                    metric_card("Frame đã quét", str(pack_audit["frame_count"]), "Toàn bộ manifest", "violet")
                with audit_b:
                    metric_card("Tổng cuboid", str(pack_audit["box_count"]), "Teacher Ground Truth", "cyan")
                with audit_c:
                    metric_card("Cần xử lý", str(pack_audit["review_count"] + pack_audit["failed_count"]), "Review + lỗi", "amber")
                with audit_d:
                    metric_card("Pack health", f'{pack_audit["health_score"]:.1%}', "Release readiness", "green")
                audit_rows = [
                    {
                        "Frame": index + 1,
                        "Sample token": frame["sample_token"],
                        "Cuboid": frame["box_count"],
                        "Đạt": frame["passed_count"],
                        "Cần xem": frame["review_count"],
                        "Lỗi": frame["failed_count"],
                        "Health": f'{frame["health_score"]:.1%}',
                    }
                    for index, frame in enumerate(pack_audit["frames"])
                ]
                st.dataframe(audit_rows, width="stretch", hide_index=True)
                pack_confirmed = st.checkbox(
                    "Tôi xác nhận đã duyệt toàn bộ Teaching Pack",
                    disabled=not pack_audit["release_ready"],
                    key="pack-release-confirm",
                )
                pack_certificate = {
                    "release_gate": "approved" if pack_audit["release_ready"] and pack_confirmed else "blocked",
                    "frame_count": pack_audit["frame_count"],
                    "box_count": pack_audit["box_count"],
                    "health_score": pack_audit["health_score"],
                    "review_count": pack_audit["review_count"],
                    "failed_count": pack_audit["failed_count"],
                    "confirmed_at_utc": datetime.now(timezone.utc).isoformat() if pack_confirmed else None,
                    "frames": pack_audit["frames"],
                }
                pack_release_left, pack_release_right = st.columns(2)
                with pack_release_left:
                    st.download_button(
                        "Tải chứng nhận toàn pack",
                        json.dumps(pack_certificate, ensure_ascii=False, indent=2),
                        "m43-pack-release-certificate.json",
                        "application/json",
                        disabled=not (pack_audit["release_ready"] and pack_confirmed),
                        width="stretch",
                    )
                with pack_release_right:
                    st.download_button(
                        "Phát hành Teaching Pack",
                        pack_zip_bytes(str(Path(qa_teacher_dir).parent)),
                        "m43-approved-teaching-pack.zip",
                        "application/zip",
                        disabled=not (pack_audit["release_ready"] and pack_confirmed),
                        width="stretch",
                    )

with compare_tab:
    section_header(
        "Visual scoring workspace",
        "Student–Teacher 3D Comparison",
        "Chồng cuboid bài nộp lên Teacher Ground Truth để nhìn ngay khối ghép đúng, còn thiếu và dư hoặc sai.",
    )
    st.markdown(
        """
        <div class="compare-hero"><div><span>Dual-layer diagnostics</span>
        <h3>Một point cloud · hai lớp cuboid · bốn trạng thái rõ ràng</h3>
        <p>Matching dùng cùng class và khoảng cách tâm. Teacher cho biết yêu cầu; Student cho biết kết quả thực tế.</p></div>
        <div class="compare-legend">
          <div class="legend-chip"><i style="background:#34d399;color:#34d399"></i>Teacher ghép đúng</div>
          <div class="legend-chip"><i style="background:#22d3ee;color:#22d3ee"></i>Student ghép đúng</div>
          <div class="legend-chip"><i style="background:#f87171;color:#f87171"></i>Teacher còn thiếu</div>
          <div class="legend-chip"><i style="background:#fbbf24;color:#fbbf24"></i>Student dư / sai</div>
        </div></div>
        """,
        unsafe_allow_html=True,
    )
    compare_teacher_dir = DEMO_PACK / "teacher"
    compare_source, compare_threshold = st.columns([1.7, 1])
    with compare_source:
        comparison_mode = st.radio(
            "Bài nộp cần so sánh",
            ["Demo có lỗi chủ đích", "Upload submission ZIP"],
            horizontal=True,
        )
        comparison_upload = None
        if comparison_mode == "Upload submission ZIP":
            comparison_upload = st.file_uploader(
                "Submission (.zip)", type=["zip"], key="comparison-upload"
            )
    with compare_threshold:
        comparison_threshold = st.slider(
            "Ngưỡng ghép tâm (m)", 0.25, 5.0, 2.0, 0.25, key="comparison-threshold"
        )

    comparison_samples = teacher_samples(compare_teacher_dir)
    comparison_tokens = [sample["sample_token"] for sample in comparison_samples]
    comparison_labels = {
        sample["sample_token"]: f"Frame {index + 1:02d} · {sample['sample_token'][:12]}…"
        for index, sample in enumerate(comparison_samples)
    }
    comparison_token = st.selectbox(
        "Frame cần đối chiếu",
        comparison_tokens,
        format_func=lambda token: comparison_labels[token],
        key="comparison-frame",
    )
    comparison_qa = inspect_teacher_frame(compare_teacher_dir, comparison_token)
    prediction_boxes = []
    if comparison_mode == "Demo có lỗi chủ đích":
        prediction_boxes = demo_student_boxes(comparison_qa["boxes"])
    elif comparison_upload is not None:
        try:
            submission_dir = materialize_submission(comparison_upload.getvalue())
            prediction_path = submission_dir / f"{comparison_token}.json"
            if prediction_path.is_file():
                prediction_boxes = json.loads(
                    prediction_path.read_text(encoding="utf-8")
                ).get("boxes", [])
            else:
                st.warning("Submission chưa có file JSON cho frame đang chọn.")
        except Exception as error:
            st.error(f"Không thể mở submission: {error}")

    comparison = compare_frame_boxes(
        comparison_qa["boxes"], prediction_boxes, comparison_threshold
    )
    compare_a, compare_b, compare_c, compare_d = st.columns(4)
    with compare_a:
        metric_card("Ghép đúng", str(comparison["matched_count"]), "Cùng class · đúng tâm", "green")
    with compare_b:
        metric_card("Còn thiếu", str(comparison["missing_count"]), "Teacher chưa được ghép", "amber")
    with compare_c:
        metric_card("Dư hoặc sai", str(comparison["extra_count"]), "Student không khớp", "violet")
    with compare_d:
        metric_card("Precision / Recall", f'{comparison["precision"]:.0%} / {comparison["recall"]:.0%}', "Frame hiện tại", "cyan")

    compare_points = comparison_qa["points"]
    if len(compare_points) > 20_000:
        compare_indices = np.linspace(0, len(compare_points) - 1, 20_000, dtype=int)
        compare_points = compare_points[compare_indices]
    compare_intensity = compare_points[:, 3]
    compare_high = float(np.percentile(compare_intensity, 98)) if len(compare_intensity) else 1.0
    compare_scaled = np.clip(compare_intensity / max(compare_high, 1e-6), 0, 1)
    compare_point_frame = pd.DataFrame(
        {
            "x": compare_points[:, 0],
            "y": compare_points[:, 1],
            "z": compare_points[:, 2],
            "r": (24 + 46 * compare_scaled).astype(int),
            "g": (76 + 90 * compare_scaled).astype(int),
            "b": (104 + 110 * compare_scaled).astype(int),
        }
    )
    compare_edges = []
    for result in comparison["truth_results"]:
        color = [52, 211, 153] if result["status"] == "Ghép đúng" else [248, 113, 113]
        corners = cuboid_corners(result["box"])
        for start, end in BOX_EDGES:
            compare_edges.append(
                {"path": [corners[start].tolist(), corners[end].tolist()], "color": color, "width": 4}
            )
    for result in comparison["prediction_results"]:
        color = [34, 211, 238] if result["status"] == "Ghép đúng" else [251, 191, 36]
        corners = cuboid_corners(result["box"])
        for start, end in BOX_EDGES:
            compare_edges.append(
                {"path": [corners[start].tolist(), corners[end].tolist()], "color": color, "width": 2}
            )
    comparison_deck = pdk.Deck(
        layers=[
            pdk.Layer(
                "PointCloudLayer",
                compare_point_frame,
                get_position="[x, y, z]",
                get_color="[r, g, b, 135]",
                point_size=2,
                coordinate_system="COORDINATE_SYSTEM.CARTESIAN",
            ),
            pdk.Layer(
                "PathLayer",
                compare_edges,
                get_path="path",
                get_color="color",
                get_width="width",
                width_units="pixels",
                coordinate_system="COORDINATE_SYSTEM.CARTESIAN",
            ),
        ],
        views=[pdk.View(type="OrbitView", controller=True)],
        initial_view_state=pdk.ViewState(
            target=[0, 0, 0], zoom=5.2, rotation_x=58, rotation_orbit=-35
        ),
        map_style=None,
    )
    st.pydeck_chart(comparison_deck, width="stretch", height=620)
    comparison_rows = []
    for result in comparison["truth_results"]:
        comparison_rows.append(
            {
                "Nguồn": "Teacher",
                "Trạng thái": result["status"],
                "Lớp": result["box"].get("teaching_class", "unknown"),
                "Sai số tâm": (
                    f'{result["center_error_m"]:.3f} m'
                    if result["center_error_m"] is not None
                    else "—"
                ),
            }
        )
    for result in comparison["prediction_results"]:
        if result["status"] != "Ghép đúng":
            comparison_rows.append(
                {
                    "Nguồn": "Student",
                    "Trạng thái": result["status"],
                    "Lớp": result["box"].get("teaching_class", "unknown"),
                    "Sai số tâm": "—",
                }
            )
    st.dataframe(comparison_rows, width="stretch", hide_index=True)
    comparison_report = {
        "sample_token": comparison_token,
        "center_threshold_m": comparison_threshold,
        "matched_count": comparison["matched_count"],
        "missing_count": comparison["missing_count"],
        "extra_count": comparison["extra_count"],
        "precision": comparison["precision"],
        "recall": comparison["recall"],
        "rows": comparison_rows,
    }
    st.download_button(
        "Tải báo cáo GT comparison",
        json.dumps(comparison_report, ensure_ascii=False, indent=2),
        f"comparison-{comparison_token}.json",
        "application/json",
        width="stretch",
    )

with evaluate_tab:
    section_header("Evaluation studio", "Chấm bài cuboid 3D", "So sánh bài nộp với Teacher Ground Truth bằng class và khoảng cách tâm cuboid.")
    st.markdown('<div class="info-strip"><strong>◎</strong><p>ZIP bài nộp cần chứa các file <code>&lt;sample_token&gt;.json</code>. Bộ chấm ghép cuboid cùng class trong ngưỡng tâm đã chọn.</p></div>', unsafe_allow_html=True)
    generated = st.session_state.get("conversion")
    default_teacher = (
        Path(generated["pack_dir"]) / "teacher"
        if generated
        else DEMO_PACK / "teacher"
        if (DEMO_PACK / "teacher").is_dir()
        else PROJECT_ROOT / "pack" / "teacher"
    )
    if "teacher_dir" not in st.session_state:
        st.session_state["teacher_dir"] = str(default_teacher)
    with st.container(border=True):
        teacher_dir = st.text_input("Thư mục Teacher", key="teacher_dir")
        upload_col, threshold_col = st.columns([1.6, 1])
        with upload_col:
            submission = st.file_uploader("Bài nộp của sinh viên (.zip)", type=["zip"])
        with threshold_col:
            threshold = st.slider("Ngưỡng ghép tâm (m)", 0.25, 5.0, 2.0, 0.25)
        grade = st.button("Chạy bộ chấm", type="primary", disabled=submission is None, width="stretch")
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
        st.download_button("Tải báo cáo chấm JSON", json.dumps(score, ensure_ascii=False, indent=2), "scoring-report.json", "application/json", width="stretch")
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
            st.dataframe(frame_rows, width="stretch", hide_index=True)

with team_tab:
    section_header(
        "Annotation operations",
        "Team Command Center",
        "Theo dõi khối lượng, owner kỹ thuật và trạng thái review của năm thành viên trong pilot.",
    )
    team_rows = [
        {"Mã": "04068", "Thành viên": "Vũ Đức Toàn", "Vai trò": "Lead · Annotation Ops", "Cuboid": 25, "Review": "Approved", "Tiến độ": 100},
        {"Mã": "03072", "Thành viên": "Nguyễn Đại", "Vai trò": "Cloud DevOps · Web", "Cuboid": 25, "Review": "Approved", "Tiến độ": 100},
        {"Mã": "03318", "Thành viên": "Nguyễn Thanh Sơn", "Vai trò": "Computer Vision · App", "Cuboid": 25, "Review": "Approved", "Tiến độ": 100},
        {"Mã": "03347", "Thành viên": "Hoàng Quang Trường", "Vai trò": "Data Platform · QA", "Cuboid": 24, "Review": "Approved", "Tiến độ": 100},
        {"Mã": "03065", "Thành viên": "Đặng Hoàng Gia", "Vai trò": "3D LiDAR · CVAT", "Cuboid": 24, "Review": "Approved", "Tiến độ": 100},
    ]
    total_cuboids = sum(row["Cuboid"] for row in team_rows)
    top_a, top_b, top_c, top_d = st.columns(4)
    with top_a:
        metric_card("Thành viên", "5/5", "Đủ owner theo năng lực", "violet")
    with top_b:
        metric_card("Pilot cuboid", f"{total_cuboids}", "Đã cân bằng 5 job", "cyan")
    with top_c:
        metric_card("Review hoàn tất", "5/5", "Không còn job chờ", "green")
    with top_d:
        metric_card("Độ lệch tải", "1 cuboid", "Max 25 · Min 24", "amber")

    card_columns = st.columns(5)
    for index, member in enumerate(team_rows):
        with card_columns[index]:
            st.markdown(
                f'<div class="team-card"><div class="team-id">TV{index + 1} · {member["Mã"]}</div>'
                f'<h4>{member["Thành viên"]}</h4><p>{member["Vai trò"]}</p>'
                f'<div class="team-load"><span>{member["Cuboid"]} cuboid</span><b>{member["Tiến độ"]}%</b></div></div>',
                unsafe_allow_html=True,
            )

    chart_col, table_col = st.columns([1.05, 1.45])
    team_frame = pd.DataFrame(team_rows)
    with chart_col:
        with st.container(border=True):
            st.markdown("#### Cân bằng khối lượng")
            workload_chart = (
                alt.Chart(team_frame)
                .mark_bar(cornerRadiusEnd=7, color="#22d3ee")
                .encode(
                    x=alt.X("Cuboid:Q", scale=alt.Scale(domain=[0, 28]), title=None),
                    y=alt.Y("Thành viên:N", sort=None, title=None),
                    tooltip=["Thành viên", "Vai trò", "Cuboid", "Review"],
                )
                .properties(height=285)
            )
            st.altair_chart(workload_chart, width="stretch")
    with table_col:
        with st.container(border=True):
            st.markdown("#### Ownership và review chéo")
            ownership_rows = [
                {"Workstream": "Scope · rubric · release", "Owner": "Vũ Đức Toàn", "Reviewer": "Hoàng Quang Trường"},
                {"Workstream": "Cloud · CI/CD · deployment", "Owner": "Nguyễn Đại", "Reviewer": "Nguyễn Thanh Sơn"},
                {"Workstream": "Web app · scorer · visual QA", "Owner": "Nguyễn Thanh Sơn", "Reviewer": "Đặng Hoàng Gia"},
                {"Workstream": "Loader · validator · data QA", "Owner": "Hoàng Quang Trường", "Reviewer": "Vũ Đức Toàn"},
                {"Workstream": "Geometry · PCD · CVAT", "Owner": "Đặng Hoàng Gia", "Reviewer": "Nguyễn Đại"},
            ]
            st.dataframe(ownership_rows, width="stretch", hide_index=True)
    st.download_button(
        "Tải bảng phân công CSV",
        team_frame.to_csv(index=False).encode("utf-8-sig"),
        "m43-team-dashboard.csv",
        "text/csv",
        width="stretch",
    )

with usage_tab:
    section_header("User guide", "Hướng dẫn sử dụng từ đầu đến cuối", "Quy trình dành cho người chuẩn bị dữ liệu, sinh viên gán nhãn và giảng viên chấm bài.")
    st.markdown(
        """
        <div class="guide-grid">
          <div class="guide-card"><div class="num">BƯỚC 01 · DATASET</div><h3>Chuẩn bị nuScenes</h3><p>Giải nén metadata và các gói LiDAR, camera vào cùng thư mục <code>data/nuscenes</code>. App tự nhận diện Mini và Trainval.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 02 · CONVERT</div><h3>Tạo Teaching Pack</h3><p>Chọn phiên bản, scene, số frame, số job và seed. App tạo Student ZIP, Teacher Pack, nhãn và file phân công.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 03 · 3D QA</div><h3>Duyệt Teacher Ground Truth</h3><p>Mở 3D QA Studio, chọn frame và xử lý các cuboid màu vàng hoặc đỏ trước khi phát hành Teacher Pack.</p></div>
          <div class="guide-card"><div class="num">BƯỚC 04 · CVAT</div><h3>Tạo task và gán nhãn</h3><p>Nạp Student ZIP, kiểm tra point cloud cùng sáu camera. Sinh viên vẽ cuboid; Teacher Pack không được chia sẻ.</p></div>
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
        'Pipeline nhận subset nuScenes-mini, chuyển LiDAR sang định dạng CVAT, ghép ngữ cảnh camera, '
        'giữ riêng ground truth cho giảng viên và cung cấp bộ chấm định lượng.</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="report-grid">
          <div class="report-card"><span>Đầu vào đề án</span><h3>nuScenes Mini · v1.0-mini</h3><p>Metadata, LIDAR_TOP, sáu camera, calibration và annotation gốc của subset mini.</p></div>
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
                <div class="role-row"><strong>TV1 · Vũ Đức Toàn</strong><b>Lead và Annotation Operations</b><span>Scope, rubric, pilot, release và demo.</span></div>
                <div class="role-row"><strong>TV2 · Nguyễn Đại</strong><b>Cloud DevOps và Web Delivery</b><span>CI/CD, môi trường, đóng gói và triển khai.</span></div>
                <div class="role-row"><strong>TV3 · Nguyễn Thanh Sơn</strong><b>Computer Vision và Application</b><span>Web app, scorer, visual QA và trình bày.</span></div>
                <div class="role-row"><strong>TV4 · Hoàng Quang Trường</strong><b>Data Platform, QA và Project Operations</b><span>Loader mini, validator và QA automation.</span></div>
                <div class="role-row"><strong>TV5 · Đặng Hoàng Gia</strong><b>3D LiDAR và CVAT Technical Lead</b><span>Geometry, PCD, calibration và exporter.</span></div>
                """,
                unsafe_allow_html=True,
            )
    st.info("3D QA Studio bổ sung point-support và duyệt trực quan; quyết định phát hành Teacher Pack vẫn cần người phụ trách QA xác nhận.")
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
          <div class="guide-card"><div class="num">PHÚT 03–06 · DEMO</div><h3>Converter, 3D QA và CVAT</h3><p>Tạo pack 10 frame, kiểm tra cuboid trong 3D QA Studio rồi mở task 33 với LiDAR và related images.</p></div>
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
