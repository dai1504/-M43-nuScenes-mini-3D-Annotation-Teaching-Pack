"""Polished web UI for the nuScenes-mini → CVAT teaching workflow."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Optional

import altair as alt
import numpy as np
import pandas as pd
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
from m43_pack.curriculum import rank_teacher_frames, select_curriculum_frames  # noqa: E402
from m43_pack.cvat_sync import (  # noqa: E402
    create_cvat_workspace,
    download_cvat_annotations_and_score,
    frame_tokens_from_assignments,
)
from m43_pack.scorer import compare_frame_boxes, score_submission  # noqa: E402
from m43_pack.tracking import analyze_tracking  # noqa: E402
from m43_pack.web import (  # noqa: E402
    create_teaching_run,
    discover_nuscenes_datasets,
    discover_trainval_parts,
    extract_submission_zip,
)


DEFAULT_DATASET = PROJECT_ROOT / "data" / "nuscenes"
DEFAULT_RUNS = PROJECT_ROOT / "artifacts" / "web_runs"
DELIVERABLES = PROJECT_ROOT / "deliverables"
DEMO_PACK = PROJECT_ROOT / "demo_data" / "pack"
FREE_TIER_MODE = os.environ.get("M43_FREE_TIER", "").lower() in {"1", "true", "yes"}
MAX_EXTRACTED_UPLOAD_BYTES = (256 * 1024 * 1024 if FREE_TIER_MODE else 6 * 1024 * 1024 * 1024)
MAX_UPLOAD_MEMBERS = 5_000 if FREE_TIER_MODE else 200_000
UPLOAD_CHUNK_BYTES = 4 * 1024 * 1024


def render_canvas_3d(
    point_frame: pd.DataFrame,
    edge_rows: list[dict],
    center_rows: Optional[list[dict]] = None,
    height: int = 560,
) -> None:
    """Render a CVAT-inspired interactive software 3D viewer without WebGL."""
    canvas_points = point_frame
    total_points = len(canvas_points)
    if len(canvas_points) > 18_000:
        indices = np.linspace(0, len(canvas_points) - 1, 18_000, dtype=int)
        canvas_points = canvas_points.iloc[indices]
    points = canvas_points[["x", "y", "z", "signal"]].to_numpy().tolist()
    edges = [
        {
            "a": [float(value) for value in row["path"][0]],
            "b": [float(value) for value in row["path"][1]],
            "color": row.get("color", [34, 211, 238]),
            "width": row.get("width", 3),
        }
        for row in edge_rows
    ]
    centers = []
    for row in center_rows or []:
        centers.append(
            {
                "position": [float(value) for value in row["position"]],
                "class": row.get("class", "cuboid"),
                "status": row.get("status", ""),
                "priority": row.get("priority", ""),
                "difficulty": row.get("difficulty", ""),
                "points": row.get("points", ""),
                "color": row.get("color", [34, 211, 238]),
            }
        )
    payload = json.dumps(
        {
            "points": points,
            "totalPoints": total_points,
            "edges": edges,
            "centers": centers,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    document = """
<!doctype html><html><head><meta charset="utf-8"><style>
:root{--ink:#d9e2ea;--muted:#81909e;--panel:rgba(25,29,33,.94);--line:#343b42;--accent:#76c442;--cyan:#55d6e8}
*{box-sizing:border-box}html,body{margin:0;background:#111417;color:var(--ink);font-family:"IBM Plex Sans","Segoe UI",sans-serif;overflow:hidden}
.viewer{position:relative;height:__HEIGHT__px;border:1px solid #32383e;border-radius:8px;overflow:hidden;background:radial-gradient(circle at 52% 43%,#252a2f 0,#171b1f 48%,#101316 100%);box-shadow:inset 0 0 80px rgba(0,0,0,.25)}
.viewer:after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(90deg,rgba(255,255,255,.018) 1px,transparent 1px),linear-gradient(rgba(255,255,255,.018) 1px,transparent 1px);background-size:32px 32px;mix-blend-mode:screen;opacity:.32}
canvas{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab}canvas.dragging{cursor:grabbing}
.topbar{position:absolute;z-index:4;left:12px;right:12px;top:10px;display:flex;justify-content:space-between;gap:10px;pointer-events:none}
.brand,.controls{display:flex;align-items:center;gap:7px;border:1px solid var(--line);border-radius:6px;background:var(--panel);box-shadow:0 8px 24px rgba(0,0,0,.25);backdrop-filter:blur(10px);pointer-events:auto}
.brand{padding:7px 10px;font-size:10px;color:var(--muted);letter-spacing:.04em}.brand strong{color:#fff;letter-spacing:.12em}.dot{width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 10px rgba(118,196,66,.8)}
.controls{padding:4px}.controls button,.controls select{height:28px;border:1px solid transparent;border-radius:4px;background:transparent;color:#b9c4ce;font:600 10px "Segoe UI",sans-serif;cursor:pointer}.controls button{padding:0 10px}.controls button:hover,.controls button.active{background:#353b41;color:#fff;border-color:#48515a}.controls select{padding:0 7px;background:#252a2f;border-color:#3b4249;outline:none}
.side{position:absolute;z-index:4;right:12px;top:58px;width:178px;padding:10px;border:1px solid var(--line);border-radius:6px;background:var(--panel);box-shadow:0 8px 24px rgba(0,0,0,.22)}
.side .title{margin-bottom:5px;color:#9aa8b4;font-size:9px;font-weight:700;letter-spacing:.12em}.side .frame{margin-bottom:9px;color:#76c442;font-size:8px;font-weight:700;letter-spacing:.06em}.side label{display:flex;align-items:center;justify-content:space-between;gap:8px;color:#aab5be;font-size:10px}.side input{width:88px;accent-color:var(--accent)}
.legend{display:flex;gap:4px;margin-top:9px}.legend i{height:4px;flex:1;border-radius:2px}.legend i:nth-child(1){background:#3255a4}.legend i:nth-child(2){background:#45c7d7}.legend i:nth-child(3){background:#f2d04f}.legend i:nth-child(4){background:#e86b3d}.legend-labels{display:flex;justify-content:space-between;margin-top:4px;color:#6f7d88;font-size:8px}
.tip{position:absolute;z-index:6;display:none;min-width:175px;padding:10px 12px;border:1px solid #4b555e;border-radius:5px;background:rgba(24,28,32,.97);color:#b9c4ce;font-size:10px;line-height:1.55;pointer-events:none;box-shadow:0 12px 30px rgba(0,0,0,.42)}.tip b{color:#fff;font-size:11px}
.axis{position:absolute;z-index:4;left:14px;bottom:32px;width:68px;height:58px;pointer-events:none}.axis span{position:absolute;font-size:9px;font-weight:800}.axis .x{right:0;bottom:7px;color:#ff6b6b}.axis .y{left:29px;top:0;color:#69db7c}.axis .z{left:0;bottom:7px;color:#74c0fc}.axis:before{content:"";position:absolute;left:31px;bottom:12px;width:31px;height:1px;background:#ff6b6b;box-shadow:-18px -26px 0 #69db7c;transform:rotate(-12deg)}
.footer{position:absolute;z-index:4;left:0;right:0;bottom:0;height:24px;display:flex;align-items:center;justify-content:center;border-top:1px solid rgba(255,255,255,.06);background:rgba(16,19,22,.82);color:#6f7d88;font-size:9px;letter-spacing:.06em;pointer-events:none}
@media(max-width:760px){.side{display:none}.controls button{padding:0 7px}.brand span:last-child{display:none}}
</style></head><body><div class="viewer"><canvas id="scene"></canvas>
<div class="topbar"><div class="brand"><span class="dot"></span><strong>CVAT STYLE 3D</strong><span id="counter"></span></div><div class="controls"><button data-view="perspective" class="active">Phối cảnh</button><button data-view="top">Top</button><button data-view="front">Front</button><button data-view="left">Left</button><select id="colorMode"><option value="height">Màu theo độ cao</option><option value="intensity">Màu theo cường độ</option><option value="mono">Đơn sắc CVAT</option></select><button id="reset">Reset</button></div></div>
<div class="side"><div class="title">POINT CLOUD DISPLAY</div><div class="frame">X RIGHT · Y FRONT · Z UP</div><label>Kích thước điểm <input id="pointSize" type="range" min="0.6" max="2.8" value="1.15" step="0.05"></label><div class="legend"><i></i><i></i><i></i><i></i></div><div class="legend-labels"><span>THẤP</span><span>CAO</span></div></div>
<div class="tip" id="tip"></div><div class="axis"><span class="x">X</span><span class="y">Y</span><span class="z">Z</span></div>
<div class="footer">KÉO: XOAY · CUỘN: ZOOM · HOVER CUBOID: CHI TIẾT · DOUBLE CLICK: RESET</div></div>
<script>
const scene=__PAYLOAD__;const canvas=document.getElementById('scene');const ctx=canvas.getContext('2d');
const tip=document.getElementById('tip');const counter=document.getElementById('counter');
counter.textContent=`${scene.totalPoints.toLocaleString()} điểm · ${scene.centers.length} cuboid`;
let rotZ=0,rotX=-0.82,zoom=1,drag=false,lastX=0,lastY=0,projectedCenters=[],pointSize=1.15,colorMode='height';
const all=scene.points.map(p=>[p[0],p[1],p[2]]).concat(scene.edges.flatMap(e=>[e.a,e.b]));
const extent=Math.max(10,...all.flatMap(p=>[Math.abs(p[0]),Math.abs(p[1]),Math.abs(p[2])]))*1.08;
const zValues=scene.points.map(p=>p[2]);const zMin=Math.min(-2,...zValues),zMax=Math.max(2,...zValues);
function resize(){const dpr=Math.min(window.devicePixelRatio||1,2);const rect=canvas.getBoundingClientRect();canvas.width=Math.round(rect.width*dpr);canvas.height=Math.round(rect.height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()}
function transform(p,w,h){const cz=Math.cos(rotZ),sz=Math.sin(rotZ),cx=Math.cos(rotX),sx=Math.sin(rotX);const x1=cz*p[0]-sz*p[1],y1=sz*p[0]+cz*p[1];const y2=cx*y1-sx*p[2],z2=sx*y1+cx*p[2];const perspective=260/(260+z2);const scale=Math.min(w,h)/(extent*2.18)*zoom;return{x:w/2+x1*scale*perspective,y:h/2-y2*scale*perspective,d:z2,s:perspective}}
function line(a,b,color,width,w,h){const pa=transform(a,w,h),pb=transform(b,w,h);ctx.beginPath();ctx.moveTo(pa.x,pa.y);ctx.lineTo(pb.x,pb.y);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()}
function axisLabel(p,text,color,w,h){const q=transform(p,w,h);ctx.fillStyle=color;ctx.font='700 10px ui-sans-serif,system-ui';ctx.fillText(text,q.x+6,q.y-5)}
function rgb(c,a=1){return`rgba(${c[0]},${c[1]},${c[2]},${a})`}
function mix(a,b,t){return a.map((v,i)=>Math.round(v+(b[i]-v)*t))}function pointColor(p){if(colorMode==='mono')return[194,206,216,.68];const intensity=Math.max(0,Math.min(1,p[3]||0));if(colorMode==='intensity'){const c=mix([44,77,92],[105,229,245],intensity);return[...c,.35+intensity*.55]}const t=Math.max(0,Math.min(1,(p[2]-zMin)/(zMax-zMin||1)));let c=t<.5?mix([43,79,164],[62,207,211],t*2):mix([62,207,211],[238,105,55],(t-.5)*2);return[...c,.72]}
function drawEgo(w,h){const body=[[-.9,-2.2,-1.9],[.9,-2.2,-1.9],[.9,2.2,-1.9],[-.9,2.2,-1.9],[-.9,-2.2,-1.9]];for(let i=0;i<body.length-1;i++)line(body[i],body[i+1],'rgba(255,255,255,.78)',1.4,w,h);line([-.9,2.2,-1.9],[0,3.2,-1.9],'#76c442',1.8,w,h);line([0,3.2,-1.9],[.9,2.2,-1.9],'#76c442',1.8,w,h)}
function draw(){const w=canvas.clientWidth,h=canvas.clientHeight;ctx.clearRect(0,0,w,h);const step=10,limit=Math.ceil(extent/step)*step;for(let v=-limit;v<=limit;v+=step){const major=v===0;line([-limit,v,-2],[limit,v,-2],major?'rgba(118,196,66,.25)':'rgba(148,163,174,.11)',major?1.1:.65,w,h);line([v,-limit,-2],[v,limit,-2],major?'rgba(118,196,66,.25)':'rgba(148,163,174,.11)',major?1.1:.65,w,h)}drawEgo(w,h);line([0,0,-2],[12,0,-2],'#ff6b6b',1.7,w,h);line([0,0,-2],[0,12,-2],'#69db7c',1.7,w,h);line([0,0,-2],[0,0,10],'#74c0fc',1.7,w,h);axisLabel([12,0,-2],'X · RIGHT','#ff8787',w,h);axisLabel([0,12,-2],'Y · FRONT','#8ce99a',w,h);axisLabel([0,0,10],'Z · UP','#91caff',w,h);
const transformed=scene.points.map(p=>({p,t:transform(p,w,h)})).sort((a,b)=>a.t.d-b.t.d);for(const item of transformed){const p=item.p,t=item.t,c=pointColor(p),radius=pointSize*Math.max(.55,Math.min(1.7,t.s));ctx.beginPath();ctx.arc(t.x,t.y,radius,0,Math.PI*2);ctx.fillStyle=`rgba(${c[0]},${c[1]},${c[2]},${c[3]})`;ctx.fill()}
for(const e of scene.edges)line(e.a,e.b,rgb(e.color,.98),Math.max(1.7,e.width||2.4),w,h);projectedCenters=[];for(const c of scene.centers){const p=transform(c.position,w,h);projectedCenters.push({...c,x:p.x,y:p.y});ctx.beginPath();ctx.arc(p.x,p.y,4.5,0,Math.PI*2);ctx.fillStyle=rgb(c.color,1);ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle='#161a1e';ctx.stroke();ctx.font='700 9px "Segoe UI",sans-serif';ctx.fillStyle='rgba(242,246,249,.9)';ctx.fillText(c.class,p.x+8,p.y-7)}}
const views={perspective:[0,-.82,1],top:[0,-.08,1.05],front:[0,-1.48,1.05],left:[-Math.PI/2,-1.48,1.05]};function setView(name){[rotZ,rotX,zoom]=views[name];document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===name));tip.style.display='none';draw()}
function reset(){setView('perspective')}document.getElementById('reset').onclick=reset;canvas.ondblclick=reset;document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));document.getElementById('pointSize').oninput=e=>{pointSize=Number(e.target.value);draw()};document.getElementById('colorMode').onchange=e=>{colorMode=e.target.value;draw()};
function esc(value){return String(value??'—').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]))}
canvas.addEventListener('pointerdown',e=>{drag=true;lastX=e.clientX;lastY=e.clientY;canvas.classList.add('dragging');canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointerup',()=>{drag=false;canvas.classList.remove('dragging')});canvas.addEventListener('pointercancel',()=>{drag=false;canvas.classList.remove('dragging')});
canvas.addEventListener('pointermove',e=>{if(drag){rotZ+=(e.clientX-lastX)*.008;rotX=Math.max(-1.48,Math.min(-.08,rotX+(e.clientY-lastY)*.008));lastX=e.clientX;lastY=e.clientY;tip.style.display='none';document.querySelectorAll('[data-view]').forEach(b=>b.classList.remove('active'));draw();return}const rect=canvas.getBoundingClientRect(),mx=e.clientX-rect.left,my=e.clientY-rect.top;let hit=null,best=18;for(const c of projectedCenters){const d=Math.hypot(c.x-mx,c.y-my);if(d<best){best=d;hit=c}}if(hit){tip.style.display='block';tip.style.left=Math.min(mx+14,rect.width-195)+'px';tip.style.top=Math.max(48,my-12)+'px';tip.innerHTML=`<b>${esc(hit.class)}</b><br>Trạng thái QA: ${esc(hit.status)}<br>Ưu tiên: ${esc(hit.priority)} · Độ khó: ${esc(hit.difficulty)}<br>Điểm trong hộp: ${esc(hit.points)}`}else tip.style.display='none'});
canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(.35,Math.min(5,zoom*Math.exp(-e.deltaY*.0012)));draw()},{passive:false});new ResizeObserver(resize).observe(canvas.parentElement);resize();
</script></body></html>
"""
    st.iframe(
        document.replace("__PAYLOAD__", payload).replace("__HEIGHT__", str(height)),
        width="stretch",
        height=height,
        alt="CVAT Style 3D point cloud viewer không cần WebGL",
    )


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
            if total_size > MAX_EXTRACTED_UPLOAD_BYTES:
                raise ValueError("Teaching Pack sau giải nén vượt quá giới hạn máy chủ")
            if len(archive.infolist()) > MAX_UPLOAD_MEMBERS:
                raise ValueError("ZIP chứa quá nhiều file")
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


def _extract_uploaded_archive(archive_path: Path, filename: str, destination: Path) -> None:
    """Extract ZIP/TAR/TGZ data after validating size, count and member paths."""
    root = destination.resolve()
    if zipfile.is_zipfile(archive_path):
        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            if len(members) > MAX_UPLOAD_MEMBERS:
                raise ValueError("Archive chứa quá nhiều file")
            for item in members:
                target = (destination / item.filename).resolve()
                if target != root and root not in target.parents:
                    raise ValueError("Archive chứa đường dẫn không an toàn")
            archive.extractall(destination)
        return

    try:
        with tarfile.open(archive_path, mode="r:*") as archive:
            members = archive.getmembers()
            if len(members) > MAX_UPLOAD_MEMBERS:
                raise ValueError("Archive chứa quá nhiều file")
            for item in members:
                if not (item.isfile() or item.isdir()):
                    raise ValueError("TGZ chứa link hoặc kiểu file đặc biệt không an toàn")
                target = (destination / item.name).resolve()
                if target != root and root not in target.parents:
                    raise ValueError("Archive chứa đường dẫn không an toàn")
            archive.extractall(destination, filter="data")
    except tarfile.TarError as error:
        raise ValueError(
            f"{filename} không phải ZIP, TGZ hoặc TAR hợp lệ"
        ) from error


def materialize_uploaded_dataset(payload: bytes | BinaryIO, filename: str) -> Path:
    """Stream a nuScenes archive to disk, safely extract it and return its dataroot."""
    incoming = DEFAULT_RUNS / "dataset_uploads" / ".incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    source = io.BytesIO(payload) if isinstance(payload, bytes) else payload
    source.seek(0)
    with tempfile.TemporaryDirectory(prefix="m43-upload-", dir=incoming) as workspace:
        archive_path = Path(workspace) / "dataset.archive"
        with archive_path.open("wb") as output:
            while chunk := source.read(UPLOAD_CHUNK_BYTES):
                digest.update(chunk)
                output.write(chunk)

        destination = incoming.parent / f"v2-{digest.hexdigest()[:16]}"
        marker = destination / ".extract-complete"
        extraction = destination
        if not marker.is_file():
            extraction = Path(workspace) / "extracted"
            extraction.mkdir()
            _extract_uploaded_archive(archive_path, filename, extraction)
        candidates = {
            scene_file.parent.parent
            for scene_file in extraction.rglob("scene.json")
            if scene_file.parent.name.startswith("v1.0-")
        }
        if not candidates:
            raise ValueError(
                "Không tìm thấy v1.0-*/scene.json. Hãy chọn gói nuScenes có cả metadata "
                "và dữ liệu cảm biến. Gói chỉ có file blobs hoặc Student CVAT ZIP không đủ."
            )
        dataroot = max(candidates, key=lambda path: (len(list(path.glob("v1.0-*"))), str(path)))
        if extraction != destination:
            (extraction / marker.name).write_text("ok\n", encoding="utf-8")
            try:
                extraction.rename(destination)
            except OSError:
                if not marker.is_file():
                    raise
        return (destination / dataroot.relative_to(extraction)).resolve()


def materialize_uploaded_file(payload: bytes, filename: str, category: str) -> Path:
    """Persist an uploaded ZIP/CSV under a content-addressed run directory."""
    digest = hashlib.sha256(payload).hexdigest()[:16]
    safe_name = Path(filename).name
    destination = DEFAULT_RUNS / category / digest / safe_name
    if not destination.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
    return destination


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
      .smart-queue {position:relative;overflow:hidden;padding:1.25rem 1.35rem;border-radius:18px;
        border:1px solid rgba(251,191,36,.25);background:linear-gradient(120deg,rgba(251,191,36,.09),rgba(124,58,237,.06));margin:1rem 0;}
      .smart-queue:after {content:"P0→P3";position:absolute;right:1rem;top:.45rem;color:rgba(251,191,36,.09);font-size:2.8rem;font-weight:900;}
      .smart-queue span {color:#fcd34d;font-size:.66rem;font-weight:900;letter-spacing:.14em;text-transform:uppercase;}
      .smart-queue h4 {color:#f8fafc;margin:.38rem 0 .25rem;font-size:1.08rem}.smart-queue p {color:#8ea0b3;font-size:.78rem;line-height:1.55;margin:0;max-width:760px;}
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

(
    convert_tab,
    qa_tab,
    tracking_tab,
    compare_tab,
    evaluate_tab,
    cvat_tab,
) = st.tabs(
    [
        "◈  Converter",
        "⌖  3D QA Studio",
        "⌁  Tracking Lab",
        "⇄  GT Compare",
        "◎  Chấm bài",
        "⇅  CVAT Sync",
    ]
)

with convert_tab:
    section_header("Build workspace", "Tạo teaching pack", "Chọn nguồn dữ liệu và cấu hình. Mỗi lần chạy được lưu độc lập để dễ kiểm tra và tái lập.")
    if FREE_TIER_MODE:
        if (DEFAULT_DATASET / "v1.0-mini" / "scene.json").is_file():
            st.info(
                "Chế độ Google Cloud Free Tier: nuScenes-mini đã được đặt trực tiếp trên VM. "
                "Hãy chọn vài frame để convert thử; VM 1 GB RAM không phù hợp chạy cả bộ cùng lúc. "
                "Upload archive nhiều GB qua trình duyệt vẫn được tắt."
            )
        else:
            st.info(
                "Chế độ Google Cloud Free Tier: dùng Teaching Pack demo tích hợp. "
                "VM 1 GB RAM không nhận archive nuScenes nhiều GB qua trình duyệt. "
                "Các tab QA, Tracking, GT Compare và Chấm bài vẫn dùng được."
            )
        dataset_source = "Dataset mặc định trên máy"
    else:
        dataset_source = st.radio(
            "Nguồn nuScenes",
            ["Upload nuScenes TGZ / ZIP", "Dataset mặc định trên máy"],
            horizontal=True,
            help="App tự giải nén và tìm thư mục metadata v1.0-* trong .tgz, .tar.gz, .tar hoặc .zip.",
        )
    source_left, source_right = st.columns([1.8, 1])
    dataset = ""
    with source_left:
        if dataset_source == "Upload nuScenes TGZ / ZIP":
            st.info(
                "Có thể tải archive nuScenes lớn trên VPS nếu RAM và ổ đĩa đủ. "
                "Giới hạn mỗi file do cấu hình Streamlit của máy chủ quyết định."
            )
            uploaded_dataset = st.file_uploader(
                "nuScenes dataset (.tgz, .tar.gz, .tar hoặc .zip)",
                type=["tgz", "gz", "tar", "zip"],
                key="nuscenes-dataset-upload",
                help="Archive cần có metadata v1.0-* và dữ liệu cảm biến tương ứng.",
            )
            if uploaded_dataset is not None:
                try:
                    with st.spinner(
                        f"Đang kiểm tra và giải nén {uploaded_dataset.name} "
                        f"({readable_size(uploaded_dataset.size)})..."
                    ):
                        dataset = str(
                            materialize_uploaded_dataset(
                                uploaded_dataset, uploaded_dataset.name
                            )
                        )
                    st.success(f"Đã giải nén {uploaded_dataset.name} và nhận diện dataset nuScenes")
                except Exception as error:
                    st.error(f"Không thể đọc archive nuScenes: {error}")
        else:
            dataset = str(DEFAULT_DATASET)
            st.caption("Dùng data/nuscenes trong thư mục dự án.")
    catalog = {}
    if dataset:
        try:
            catalog = scan_dataset(dataset)
        except Exception as error:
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
                mode_label = st.selectbox(
                    "Cách lấy frame",
                    [
                        "Ngẫu nhiên phân tán",
                        "Liên tiếp theo thời gian",
                        "Thông minh · Dễ",
                        "Thông minh · Trung bình",
                        "Thông minh · Khó",
                    ],
                    help="Smart selection chấm độ khó theo số vật thể, số lớp, che khuất và mật độ LiDAR.",
                )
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
                    selection_mode={
                        "Ngẫu nhiên phân tán": "random",
                        "Liên tiếp theo thời gian": "sequential",
                        "Thông minh · Dễ": "smart_easy",
                        "Thông minh · Trung bình": "smart_medium",
                        "Thông minh · Khó": "smart_hard",
                    }[mode_label],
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
    demo_teacher = DEMO_PACK / "teacher"
    qa_source_options = ["Demo tích hợp", "Upload Teaching Pack ZIP"]
    if generated:
        qa_source_options.append("Teaching Pack vừa tạo")
    source_mode = st.radio(
        "Nguồn dữ liệu QA",
        qa_source_options,
        index=len(qa_source_options) - 1 if generated else 0,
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
            qa_teacher_dir = str(Path(generated["pack_dir"]) / "teacher")
            st.success("Đang dùng Teaching Pack của lần convert gần nhất")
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
                    "signal": scaled,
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
            edge_rows, center_rows, top_down_edges = [], [], []
            for box_index, (box, result) in enumerate(visible_pairs):
                corners = cuboid_corners(box)
                color = status_palette[result["status"]]
                for start, end in BOX_EDGES:
                    edge_rows.append({"path": [corners[start].tolist(), corners[end].tolist()], "color": color})
                for order, corner_index in enumerate((0, 1, 2, 3, 0)):
                    top_down_edges.append(
                        {
                            "box_id": box_index,
                            "order": order,
                            "x": float(corners[corner_index][0]),
                            "y": float(corners[corner_index][1]),
                            "status": result["status"],
                        }
                    )
                center_rows.append(
                    {
                        "position": [float(v) for v in box["center_xyz_m"]],
                        "x": float(box["center_xyz_m"][0]),
                        "y": float(box["center_xyz_m"][1]),
                        "class": result["teaching_class"],
                        "status": result["status"],
                        "points": result["computed_points"],
                        "priority": result["review_priority"],
                        "difficulty": result["difficulty_score"],
                        "color": class_palette.get(result["teaching_class"], [147, 197, 253]),
                    }
                )
            viewer_mode = st.radio(
                "Chế độ point cloud",
                ["CVAT Style 3D", "2D mặt phẳng"],
                horizontal=True,
                key=f"qa-viewer-{selected_token}",
                help="CVAT Style 3D mô phỏng workspace point cloud của CVAT và không cần WebGL.",
            )
            if viewer_mode == "CVAT Style 3D":
                render_canvas_3d(point_frame, edge_rows, center_rows, height=560)
                viewer_note = (
                    "<b>CVAT Style 3D:</b> chọn Perspective/Top/Front/Left, đổi màu theo độ cao hoặc "
                    "cường độ, chỉnh cỡ điểm và rê chuột lên cuboid để xem QA. Renderer không phụ thuộc WebGL."
                )
            else:
                chart_points = point_frame
                if len(chart_points) > 7_500:
                    chart_indices = np.linspace(0, len(chart_points) - 1, 7_500, dtype=int)
                    chart_points = chart_points.iloc[chart_indices]
                point_chart = (
                    alt.Chart(chart_points)
                    .mark_circle(size=7, opacity=0.42)
                    .encode(
                        x=alt.X("x:Q", title="X · LIDAR_TOP (m)", scale=alt.Scale(zero=False)),
                        y=alt.Y("y:Q", title="Y · LIDAR_TOP (m)", scale=alt.Scale(zero=False)),
                        color=alt.Color(
                            "signal:Q",
                            title="Cường độ",
                            scale=alt.Scale(range=["#17364a", "#67e8f9"]),
                        ),
                        tooltip=[
                            alt.Tooltip("x:Q", format=".2f"),
                            alt.Tooltip("y:Q", format=".2f"),
                            alt.Tooltip("z:Q", format=".2f"),
                        ],
                    )
                )
                box_frame = pd.DataFrame(top_down_edges)
                center_frame = pd.DataFrame(center_rows)
                chart_layers = [point_chart]
                if not box_frame.empty:
                    chart_layers.append(
                        alt.Chart(box_frame)
                        .mark_line(strokeWidth=3)
                        .encode(
                            x="x:Q",
                            y="y:Q",
                            detail="box_id:N",
                            order="order:Q",
                            color=alt.Color(
                                "status:N",
                                title="QA",
                                scale=alt.Scale(
                                    domain=["Đạt", "Cần xem", "Lỗi"],
                                    range=["#34d399", "#fbbf24", "#f87171"],
                                ),
                            ),
                        )
                    )
                if not center_frame.empty:
                    chart_layers.append(
                        alt.Chart(center_frame)
                        .mark_point(filled=True, size=95, stroke="#07111b", strokeWidth=1.5)
                        .encode(
                            x="x:Q",
                            y="y:Q",
                            color=alt.Color("status:N", legend=None),
                            tooltip=["class:N", "status:N", "priority:N", "difficulty:Q", "points:Q"],
                        )
                    )
                top_down_chart = (
                    alt.layer(*chart_layers)
                    .resolve_scale(color="independent")
                    .properties(height=560)
                    .interactive()
                )
                st.altair_chart(top_down_chart, width="stretch")
                viewer_note = (
                    "<b>2D mặt phẳng:</b> kéo để pan · cuộn để zoom · cuboid được chiếu xuống mặt phẳng LIDAR_TOP. "
                    "Xanh = đạt, vàng = cần xem, đỏ = lỗi hình học."
                )
            st.markdown(f'<div class="qa-note">{viewer_note}</div>', unsafe_allow_html=True)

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
                        "Độ khó": f'{row["difficulty_score"]}/100 · {row["difficulty_level"]}',
                        "Ưu tiên": row["review_priority"],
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
                    "Tải Teaching Pack",
                    pack_zip_bytes(str(Path(qa_teacher_dir).parent)),
                    f"teaching-pack-{selected_token[:8]}.zip",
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
                        "Độ khó TB": f'{frame["average_difficulty"]:.1f}/100',
                        "Rủi ro cao nhất": f'{frame["max_difficulty"]}/100',
                    }
                    for index, frame in enumerate(pack_audit["frames"])
                ]
                st.dataframe(audit_rows, width="stretch", hide_index=True)
                review_queue = pack_audit["review_queue"]
                priority_critical = sum(row["priority"] in {"P0", "P1"} for row in review_queue)
                priority_context = sum(row["priority"] == "P2" for row in review_queue)
                auto_clear = pack_audit["box_count"] - len(review_queue)
                st.markdown(
                    '<div class="smart-queue"><span>Explainable QA Intelligence</span>'
                    '<h4>Smart Review Queue · xử lý cuboid rủi ro trước</h4>'
                    '<p>Điểm độ khó kết hợp khoảng cách, mật độ LiDAR, kích thước, metadata drift và geometry. '
                    'Mỗi cuboid có lý do cùng hành động đề xuất, giúp reviewer không phải duyệt tuần tự.</p></div>',
                    unsafe_allow_html=True,
                )
                queue_a, queue_b, queue_c, queue_d = st.columns(4)
                with queue_a:
                    metric_card("P0–P1", str(priority_critical), "Sửa hoặc review ngay", "amber")
                with queue_b:
                    metric_card("P2", str(priority_context), "Đối chiếu đa cảm biến", "violet")
                with queue_c:
                    metric_card("Auto-clear", str(auto_clear), "Có thể duyệt sampling", "green")
                with queue_d:
                    metric_card("Difficulty TB", f'{pack_audit["average_difficulty"]:.1f}', "Thang điểm 100", "cyan")

                insights_frame = pd.DataFrame(pack_audit["box_insights"])
                if not insights_frame.empty:
                    difficulty_chart = (
                        alt.Chart(insights_frame)
                        .mark_circle(opacity=0.82, stroke="#07111b", strokeWidth=1)
                        .encode(
                            x=alt.X("distance_m:Q", title="Khoảng cách tới ego (m)"),
                            y=alt.Y("computed_points:Q", title="Điểm LiDAR trong cuboid"),
                            size=alt.Size("difficulty_score:Q", title="Độ khó", scale=alt.Scale(range=[70, 520])),
                            color=alt.Color(
                                "priority:N",
                                title="Ưu tiên",
                                scale=alt.Scale(
                                    domain=["P0", "P1", "P2", "P3"],
                                    range=["#f87171", "#fbbf24", "#a78bfa", "#34d399"],
                                ),
                            ),
                            tooltip=[
                                alt.Tooltip("frame:Q", title="Frame"),
                                alt.Tooltip("teaching_class:N", title="Lớp"),
                                alt.Tooltip("priority:N", title="Ưu tiên"),
                                alt.Tooltip("difficulty_score:Q", title="Độ khó"),
                                alt.Tooltip("reason:N", title="Lý do"),
                            ],
                        )
                        .properties(height=310)
                    )
                    st.altair_chart(difficulty_chart, width="stretch")

                if review_queue:
                    queue_rows = [
                        {
                            "Ưu tiên": row["priority"],
                            "Frame": row["frame"],
                            "Lớp": row["teaching_class"],
                            "Độ khó": f'{row["difficulty_score"]}/100',
                            "Khoảng cách": f'{row["distance_m"]:.1f} m',
                            "Point support": row["computed_points"],
                            "Vì sao": row["reason"],
                            "Hành động": row["recommended_action"],
                        }
                        for row in review_queue
                    ]
                    st.dataframe(queue_rows, width="stretch", hide_index=True)
                else:
                    st.success("Không có cuboid P0–P2. Toàn bộ pack có thể review theo sampling.")
                st.download_button(
                    "Tải Smart Review Queue",
                    json.dumps(review_queue, ensure_ascii=False, indent=2),
                    "m43-smart-review-queue.json",
                    "application/json",
                    width="stretch",
                )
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

with tracking_tab:
    section_header(
        "Temporal intelligence",
        "3D Tracking & Smart Frame Lab",
        "Nối cuboid theo instance_token, hiển thị quỹ đạo, phát hiện ID switch và tạo bộ bài theo độ khó.",
    )
    st.markdown(
        """
        <div class="info-strip"><strong>⌁</strong><p><b>Tracking thật theo chuỗi thời gian.</b>
        Mỗi observation giữ nguyên <code>instance_token</code> của nuScenes. Khi có submission,
        hệ thống ghép cuboid theo lớp và khoảng cách tâm rồi báo thời điểm ID bị đổi.</p></div>
        """,
        unsafe_allow_html=True,
    )
    tracking_generated = st.session_state.get("conversion")
    tracking_source_options = ["Demo tích hợp", "Upload Teaching Pack ZIP"]
    if tracking_generated:
        tracking_source_options.append("Teaching Pack vừa tạo")
    tracking_source_mode = st.radio(
        "Nguồn Teacher Pack",
        tracking_source_options,
        index=len(tracking_source_options) - 1 if tracking_generated else 0,
        horizontal=True,
        key="tracking-source-mode",
    )
    tracking_source, tracking_upload_col = st.columns([1.5, 1])
    tracking_teacher_dir = ""
    with tracking_source:
        if tracking_source_mode == "Demo tích hợp":
            tracking_teacher_dir = str(DEMO_PACK / "teacher")
            st.caption("Dùng chuỗi tracking mẫu đi kèm dự án.")
        elif tracking_source_mode == "Upload Teaching Pack ZIP":
            tracking_pack_upload = st.file_uploader(
                "Teaching Pack cho Tracking (.zip)",
                type=["zip"],
                key="tracking-pack-upload",
            )
            if tracking_pack_upload is not None:
                try:
                    tracking_teacher_dir = str(
                        materialize_uploaded_pack(tracking_pack_upload.getvalue())
                    )
                    st.success("Đã tự nhận diện teacher/manifest.json")
                except Exception as error:
                    st.error(f"Không thể mở Teaching Pack: {error}")
        else:
            tracking_teacher_dir = str(
                Path(tracking_generated["pack_dir"]) / "teacher"
            )
            st.success("Đang dùng Teaching Pack của lần convert gần nhất")
    with tracking_upload_col:
        tracking_submission_zip = st.file_uploader(
            "Submission để dò ID switch (tùy chọn)",
            type=["zip"],
            key="tracking-submission",
        )
    try:
        tracking_submission_dir = (
            materialize_submission(tracking_submission_zip.getvalue())
            if tracking_submission_zip is not None
            else None
        )
        if not tracking_teacher_dir:
            raise ValueError("Hãy upload Teaching Pack để bắt đầu phân tích")
        tracking_report = analyze_tracking(Path(tracking_teacher_dir), tracking_submission_dir)
        curriculum_rows = rank_teacher_frames(Path(tracking_teacher_dir))
    except Exception as error:
        tracking_report = None
        curriculum_rows = []
        st.error(f"Không thể phân tích tracking: {error}")

    if tracking_report:
        track_a, track_b, track_c, track_d = st.columns(4)
        with track_a:
            metric_card("Chuỗi đối tượng", str(tracking_report["track_count"]), "instance_token", "violet")
        with track_b:
            metric_card("Track nhiều frame", str(tracking_report["multi_frame_track_count"]), "Có quỹ đạo thời gian", "cyan")
        with track_c:
            metric_card("ID switch", str(tracking_report["id_switch_count"]), "Đổi ID sau khi matching", "amber")
        with track_d:
            metric_card("Observation", str(tracking_report["observation_count"]), f'{tracking_report["frame_count"]} frame', "green")

        trajectory_frame = pd.DataFrame(tracking_report["trajectories"])
        multi_tokens = {
            row["instance_token"]
            for row in tracking_report["tracks"]
            if row["frame_count"] > 1
        }
        trajectory_frame = trajectory_frame[
            trajectory_frame["instance_token"].isin(multi_tokens)
        ]
        if not trajectory_frame.empty:
            trajectory_frame["Track"] = trajectory_frame["instance_token"].str[:8]
            trajectory_chart = (
                alt.Chart(trajectory_frame)
                .mark_line(point=alt.OverlayMarkDef(size=85, filled=True), strokeWidth=3)
                .encode(
                    x=alt.X("x:Q", title="X · LIDAR_TOP (m)"),
                    y=alt.Y("y:Q", title="Y · LIDAR_TOP (m)"),
                    detail="instance_token:N",
                    order="frame_index:Q",
                    color=alt.Color("teaching_class:N", title="Lớp"),
                    tooltip=[
                        alt.Tooltip("Track:N"),
                        alt.Tooltip("teaching_class:N", title="Lớp"),
                        alt.Tooltip("frame_index:Q", title="Frame"),
                        alt.Tooltip("x:Q", format=".2f"),
                        alt.Tooltip("y:Q", format=".2f"),
                        alt.Tooltip("num_lidar_pts:Q", title="LiDAR points"),
                    ],
                )
                .properties(height=430)
                .interactive()
            )
            st.altair_chart(trajectory_chart, width="stretch")
        else:
            st.info("Pack hiện tại chưa có instance xuất hiện ở từ hai frame trở lên.")

        tracking_table = [
            {
                "Instance": row["instance_token"][:12] + "…",
                "Lớp": row["teaching_class"],
                "Số frame": row["frame_count"],
                "Frame đầu–cuối": f'{row["first_frame"]}–{row["last_frame"]}',
                "Quãng đường": f'{row["distance_m"]:.2f} m',
                "Vận tốc TB": f'{row["average_speed_mps"]:.2f} m/s',
            }
            for row in tracking_report["tracks"]
        ]
        st.dataframe(tracking_table, width="stretch", hide_index=True)
        if tracking_report["submission_analyzed"]:
            if tracking_report["id_switches"]:
                st.error(
                    f'Phát hiện {tracking_report["id_switch_count"]} ID switch. '
                    "Các frame bên dưới cần được sửa track ID."
                )
                st.dataframe(tracking_report["id_switches"], width="stretch", hide_index=True)
            else:
                st.success("Không phát hiện ID switch trong các cuboid ghép được.")
        else:
            st.caption("Upload submission ZIP để kích hoạt bộ phát hiện ID switch.")

        section_header(
            "Curriculum builder",
            "Chọn frame thông minh",
            "Mỗi frame được chấm theo số vật thể, độ đa dạng lớp, che khuất, khoảng cách và point support.",
        )
        curriculum_level_col, curriculum_count_col = st.columns([1.4, 1])
        with curriculum_level_col:
            curriculum_level = st.segmented_control(
                "Mức bài học",
                ["Dễ", "Trung bình", "Khó"],
                default="Trung bình",
                key="curriculum-level",
            )
        with curriculum_count_col:
            curriculum_count = st.number_input(
                "Số frame đề xuất",
                min_value=1,
                max_value=max(1, len(curriculum_rows)),
                value=min(10, max(1, len(curriculum_rows))),
                key="curriculum-count",
            )
        selected_curriculum = select_curriculum_frames(
            Path(tracking_teacher_dir),
            curriculum_level or "Trung bình",
            int(curriculum_count),
        )
        curriculum_table = [
            {
                "Frame": row["frame_index"] + 1,
                "Sample token": row["sample_token"],
                "Mức tự động": row["difficulty_level"],
                "Điểm khó": row["difficulty_score"],
                "Vật thể": row["object_count"],
                "Số lớp": row["class_count"],
                "Che khuất": row["occluded_count"],
                "LiDAR thưa": row["sparse_count"],
                "Giải thích": row["reason"],
            }
            for row in selected_curriculum
        ]
        st.dataframe(curriculum_table, width="stretch", hide_index=True)
        st.download_button(
            "Tải danh sách frame thông minh",
            json.dumps(selected_curriculum, ensure_ascii=False, indent=2),
            f"m43-smart-frames-{(curriculum_level or 'medium').lower()}.json",
            "application/json",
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
            "signal": compare_scaled,
            "r": (24 + 46 * compare_scaled).astype(int),
            "g": (76 + 90 * compare_scaled).astype(int),
            "b": (104 + 110 * compare_scaled).astype(int),
        }
    )
    compare_edges, compare_top_edges = [], []
    outline_index = 0
    for result in comparison["truth_results"]:
        color = [52, 211, 153] if result["status"] == "Ghép đúng" else [248, 113, 113]
        outline_status = (
            "Teacher · ghép đúng" if result["status"] == "Ghép đúng" else "Teacher · còn thiếu"
        )
        corners = cuboid_corners(result["box"])
        for start, end in BOX_EDGES:
            compare_edges.append(
                {"path": [corners[start].tolist(), corners[end].tolist()], "color": color, "width": 4}
            )
        for order, corner_index in enumerate((0, 1, 2, 3, 0)):
            compare_top_edges.append(
                {
                    "outline_id": outline_index,
                    "order": order,
                    "x": float(corners[corner_index][0]),
                    "y": float(corners[corner_index][1]),
                    "status": outline_status,
                }
            )
        outline_index += 1
    for result in comparison["prediction_results"]:
        color = [34, 211, 238] if result["status"] == "Ghép đúng" else [251, 191, 36]
        outline_status = (
            "Student · ghép đúng" if result["status"] == "Ghép đúng" else "Student · dư / sai"
        )
        corners = cuboid_corners(result["box"])
        for start, end in BOX_EDGES:
            compare_edges.append(
                {"path": [corners[start].tolist(), corners[end].tolist()], "color": color, "width": 2}
            )
        for order, corner_index in enumerate((0, 1, 2, 3, 0)):
            compare_top_edges.append(
                {
                    "outline_id": outline_index,
                    "order": order,
                    "x": float(corners[corner_index][0]),
                    "y": float(corners[corner_index][1]),
                    "status": outline_status,
                }
            )
        outline_index += 1

    comparison_viewer = st.radio(
        "Chế độ so sánh point cloud",
        ["CVAT Style 3D", "2D mặt phẳng"],
        horizontal=True,
        key=f"compare-viewer-{comparison_token}",
        help="CVAT Style 3D hoạt động cả khi WebGL bị trình duyệt hoặc GPU chặn.",
    )
    if comparison_viewer == "CVAT Style 3D":
        render_canvas_3d(compare_point_frame, compare_edges, height=560)
    else:
        chart_compare_points = compare_point_frame
        if len(chart_compare_points) > 7_500:
            chart_compare_indices = np.linspace(
                0, len(chart_compare_points) - 1, 7_500, dtype=int
            )
            chart_compare_points = chart_compare_points.iloc[chart_compare_indices]
        compare_cloud_chart = (
            alt.Chart(chart_compare_points)
            .mark_circle(size=7, opacity=0.38)
            .encode(
                x=alt.X("x:Q", title="X · LIDAR_TOP (m)", scale=alt.Scale(zero=False)),
                y=alt.Y("y:Q", title="Y · LIDAR_TOP (m)", scale=alt.Scale(zero=False)),
                color=alt.Color(
                    "signal:Q",
                    title="Cường độ",
                    scale=alt.Scale(range=["#142a3a", "#67e8f9"]),
                ),
                tooltip=[
                    alt.Tooltip("x:Q", format=".2f"),
                    alt.Tooltip("y:Q", format=".2f"),
                    alt.Tooltip("z:Q", format=".2f"),
                ],
            )
        )
        compare_outline_frame = pd.DataFrame(compare_top_edges)
        compare_outline_chart = (
            alt.Chart(compare_outline_frame)
            .mark_line(strokeWidth=3)
            .encode(
                x="x:Q",
                y="y:Q",
                detail="outline_id:N",
                order="order:Q",
                color=alt.Color(
                    "status:N",
                    title="Cuboid",
                    scale=alt.Scale(
                        domain=[
                            "Teacher · ghép đúng",
                            "Student · ghép đúng",
                            "Teacher · còn thiếu",
                            "Student · dư / sai",
                        ],
                        range=["#34d399", "#22d3ee", "#f87171", "#fbbf24"],
                    ),
                ),
                tooltip=["status:N"],
            )
        )
        comparison_chart = (
            alt.layer(compare_cloud_chart, compare_outline_chart)
            .resolve_scale(color="independent")
            .properties(height=560)
            .interactive()
        )
        st.altair_chart(comparison_chart, width="stretch")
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
    grading_source_options = ["Demo tích hợp", "Upload Teaching Pack ZIP"]
    if generated:
        grading_source_options.append("Teaching Pack vừa tạo")
    grading_source_mode = st.radio(
        "Nguồn Teacher Ground Truth",
        grading_source_options,
        index=len(grading_source_options) - 1 if generated else 0,
        horizontal=True,
        key="grading-source-mode",
    )
    teacher_dir = ""
    with st.container(border=True):
        upload_col, threshold_col = st.columns([1.6, 1])
        with upload_col:
            if grading_source_mode == "Demo tích hợp":
                teacher_dir = str(DEMO_PACK / "teacher")
                st.caption("Teacher GT demo được nạp tự động.")
            elif grading_source_mode == "Upload Teaching Pack ZIP":
                grading_pack_upload = st.file_uploader(
                    "Teacher Ground Truth (.zip)",
                    type=["zip"],
                    key="grading-pack-upload",
                    help="App tự tìm teacher/manifest.json trong Teaching Pack.",
                )
                if grading_pack_upload is not None:
                    try:
                        teacher_dir = str(
                            materialize_uploaded_pack(grading_pack_upload.getvalue())
                        )
                        st.success("Đã nhận diện Teacher Ground Truth")
                    except Exception as error:
                        st.error(f"Không thể mở Teaching Pack: {error}")
            else:
                teacher_dir = str(Path(generated["pack_dir"]) / "teacher")
                st.success("Đang dùng Ground Truth của lần convert gần nhất")
            submission = st.file_uploader("Bài nộp của sinh viên (.zip)", type=["zip"])
        with threshold_col:
            threshold = st.slider("Ngưỡng ghép tâm (m)", 0.25, 5.0, 2.0, 0.25)
        grade = st.button(
            "Chạy bộ chấm",
            type="primary",
            disabled=submission is None or not teacher_dir,
            width="stretch",
        )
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

with cvat_tab:
    section_header(
        "One-click delivery",
        "CVAT API Sync Center",
        "Tạo project/task 3D, nạp Student ZIP, chia năm job rồi kéo annotation về để chấm tự động.",
    )
    st.markdown(
        """
        <div class="info-strip"><strong>⇅</strong><p>Integration dùng <b>CVAT SDK chính thức</b>.
        Access token chỉ được dùng trong lần bấm nút hiện tại và không được ghi vào file hoặc session state.
        Task trong project kế thừa đúng 11 label cuboid.</p></div>
        """,
        unsafe_allow_html=True,
    )
    conversion_result = st.session_state.get("conversion")
    default_assignments = conversion_result["assignments_csv"] if conversion_result else ""
    default_frame_count = (
        int(conversion_result["metadata"]["sample_count"])
        if conversion_result
        else len(teacher_samples(DEMO_PACK / "teacher"))
    )

    with st.container(border=True):
        cvat_host_col, cvat_token_col = st.columns([1.2, 1])
        with cvat_host_col:
            cvat_host = st.text_input(
                "CVAT Server URL",
                value="http://localhost:8080",
                key="cvat-sync-host",
            )
        with cvat_token_col:
            cvat_token = st.text_input(
                "Personal Access Token",
                type="password",
                key="cvat-sync-token",
                help="CVAT → Profile → Security. Token không được lưu vào dự án.",
            )
        cvat_path_col, cvat_org_col = st.columns([1.5, 1])
        with cvat_path_col:
            student_source_options = ["Upload Student CVAT ZIP"]
            if conversion_result:
                student_source_options.insert(0, "Student ZIP vừa tạo")
            cvat_student_source = st.radio(
                "Nguồn dữ liệu Student",
                student_source_options,
                horizontal=True,
                key="cvat-student-source",
            )
            cvat_student_zip = None
            if cvat_student_source == "Student ZIP vừa tạo":
                cvat_student_zip = Path(conversion_result["student_zip"])
                st.success("Đã nạp Student ZIP của lần convert gần nhất")
            else:
                cvat_student_upload = st.file_uploader(
                    "Student CVAT ZIP (.zip)",
                    type=["zip"],
                    key="cvat-student-upload",
                )
                if cvat_student_upload is not None:
                    cvat_student_zip = materialize_uploaded_file(
                        cvat_student_upload.getvalue(),
                        cvat_student_upload.name,
                        "cvat_student_uploads",
                    )
                    st.success("Student ZIP đã sẵn sàng để upload lên CVAT")
        with cvat_org_col:
            cvat_organization = st.text_input(
                "Organization slug (tùy chọn)",
                key="cvat-organization",
            )
        cvat_project_col, cvat_task_col = st.columns(2)
        with cvat_project_col:
            cvat_project_name = st.text_input(
                "Tên project",
                value="M43 · nuScenes 3D Teaching Pack",
                key="cvat-project-name",
            )
        with cvat_task_col:
            cvat_task_name = st.text_input(
                "Tên task",
                value="M43 · Student 3D Cuboid",
                key="cvat-task-name",
            )
        cvat_frame_col, cvat_job_col = st.columns(2)
        with cvat_frame_col:
            cvat_frame_count = st.number_input(
                "Số frame upload",
                min_value=1,
                value=max(1, default_frame_count),
                key="cvat-frame-count",
            )
        with cvat_job_col:
            cvat_job_count = st.number_input(
                "Số job mong muốn",
                min_value=1,
                max_value=max(1, int(cvat_frame_count)),
                value=min(5, max(1, int(cvat_frame_count))),
                key="cvat-job-count",
            )
        create_cvat = st.button(
            "Tạo project + task + upload + chia job",
            type="primary",
            width="stretch",
            disabled=not cvat_student_zip or not cvat_token,
            key="create-cvat-workspace",
        )

    if create_cvat:
        try:
            with st.status("Đang đồng bộ CVAT…", expanded=True) as status:
                st.write("Tạo project và 11 label cuboid")
                st.write("Tạo task 3D và tính segment_size cho năm job")
                st.write("Upload Student ZIP cùng point cloud và ảnh camera")
                cvat_sync_result = create_cvat_workspace(
                    cvat_host,
                    cvat_token,
                    cvat_student_zip,
                    frame_count=int(cvat_frame_count),
                    project_name=cvat_project_name,
                    task_name=cvat_task_name,
                    job_count=int(cvat_job_count),
                    organization=cvat_organization or None,
                )
                st.session_state["cvat_sync_result"] = cvat_sync_result
                status.update(label="CVAT workspace đã sẵn sàng", state="complete")
        except Exception as error:
            st.error(f"Không thể đồng bộ CVAT: {error}")

    cvat_sync_result = st.session_state.get("cvat_sync_result")
    if cvat_sync_result:
        sync_a, sync_b, sync_c, sync_d = st.columns(4)
        with sync_a:
            metric_card("Project", f'#{cvat_sync_result["project_id"]}', "11 label cuboid", "violet")
        with sync_b:
            metric_card("Task", f'#{cvat_sync_result["task_id"]}', cvat_sync_result["task_name"], "cyan")
        with sync_c:
            metric_card("Job thực tế", str(cvat_sync_result["job_count"]), f'Segment {cvat_sync_result["segment_size"]} frame', "green")
        with sync_d:
            metric_card("Frame", str(cvat_sync_result["frame_count"]), "Đã upload lên CVAT", "amber")
        st.link_button(
            "Mở task trong CVAT",
            cvat_sync_result["task_url"],
            width="stretch",
        )

    section_header(
        "Round-trip evaluation",
        "Tải annotation về và chấm",
        "Chuyển cuboid 3D của CVAT về schema M43, giữ track ID và chạy baseline scorer.",
    )
    with st.container(border=True):
        roundtrip_task_col, roundtrip_threshold_col = st.columns([1, 1])
        with roundtrip_task_col:
            roundtrip_task_id = st.number_input(
                "CVAT Task ID",
                min_value=1,
                value=int(cvat_sync_result["task_id"]) if cvat_sync_result else 1,
                key="roundtrip-task-id",
            )
        with roundtrip_threshold_col:
            roundtrip_threshold = st.slider(
                "Ngưỡng ghép tâm (m)",
                0.25,
                5.0,
                2.0,
                0.25,
                key="roundtrip-threshold",
            )
        roundtrip_source_options = ["Demo tích hợp", "Upload Teaching Pack ZIP"]
        if conversion_result:
            roundtrip_source_options.append("Teaching Pack vừa tạo")
        roundtrip_source = st.radio(
            "Nguồn Teacher Ground Truth",
            roundtrip_source_options,
            index=len(roundtrip_source_options) - 1 if conversion_result else 0,
            horizontal=True,
            key="roundtrip-teacher-source",
        )
        roundtrip_teacher = None
        if roundtrip_source == "Demo tích hợp":
            roundtrip_teacher = DEMO_PACK / "teacher"
            st.caption("Teacher GT demo được nạp tự động.")
        elif roundtrip_source == "Upload Teaching Pack ZIP":
            roundtrip_pack_upload = st.file_uploader(
                "Teaching Pack dùng để chấm (.zip)",
                type=["zip"],
                key="roundtrip-pack-upload",
            )
            if roundtrip_pack_upload is not None:
                try:
                    roundtrip_teacher = materialize_uploaded_pack(
                        roundtrip_pack_upload.getvalue()
                    )
                    st.success("Đã tự nhận diện Teacher Ground Truth")
                except Exception as error:
                    st.error(f"Không thể mở Teaching Pack: {error}")
        else:
            roundtrip_teacher = Path(conversion_result["pack_dir"]) / "teacher"
            st.success("Đang dùng Teacher Pack của lần convert gần nhất")

        assignments_upload = st.file_uploader(
            "Assignments CSV (tùy chọn)",
            type=["csv"],
            key="roundtrip-assignments-upload",
            help="Nếu bỏ trống, app ánh xạ frame theo thứ tự trong Teacher manifest.",
        )
        roundtrip_assignments = None
        if assignments_upload is not None:
            roundtrip_assignments = materialize_uploaded_file(
                assignments_upload.getvalue(),
                assignments_upload.name,
                "cvat_assignment_uploads",
            )
        elif roundtrip_source == "Teaching Pack vừa tạo" and default_assignments:
            roundtrip_assignments = Path(default_assignments)
            st.caption("Đã dùng assignments.csv của lần convert gần nhất.")
        run_roundtrip = st.button(
            "Tải annotation và chấm tự động",
            width="stretch",
            disabled=not cvat_token or roundtrip_teacher is None,
            key="run-cvat-roundtrip",
        )

    if run_roundtrip:
        try:
            teacher_path = Path(roundtrip_teacher)
            if roundtrip_assignments and roundtrip_assignments.is_file():
                frame_tokens = frame_tokens_from_assignments(roundtrip_assignments)
            else:
                frame_tokens = {
                    index: sample["sample_token"]
                    for index, sample in enumerate(teacher_samples(teacher_path))
                }
            roundtrip_dir = DEFAULT_RUNS / "cvat_roundtrip" / f"task-{int(roundtrip_task_id)}"
            roundtrip_result = download_cvat_annotations_and_score(
                cvat_host,
                cvat_token,
                int(roundtrip_task_id),
                teacher_path,
                frame_tokens,
                roundtrip_dir,
                center_threshold_m=roundtrip_threshold,
                organization=cvat_organization or None,
            )
            st.session_state["cvat_roundtrip_result"] = roundtrip_result
        except Exception as error:
            st.error(f"Không thể tải/chấm annotation CVAT: {error}")

    roundtrip_result = st.session_state.get("cvat_roundtrip_result")
    if roundtrip_result:
        roundtrip_score = roundtrip_result["score"]
        result_a, result_b, result_c, result_d = st.columns(4)
        with result_a:
            metric_card("Matched", str(roundtrip_score["matched_cuboid_count"]), "Cuboid ghép đúng", "green")
        with result_b:
            metric_card("Thiếu", str(roundtrip_score["missing_cuboid_count"]), "Teacher chưa được ghép", "amber")
        with result_c:
            metric_card("Precision", f'{roundtrip_score["precision"]:.1%}', "CVAT → M43", "violet")
        with result_d:
            metric_card("Recall", f'{roundtrip_score["recall"]:.1%}', "Độ bao phủ GT", "cyan")
        st.download_button(
            "Tải báo cáo round-trip",
            json.dumps(roundtrip_result, ensure_ascii=False, indent=2),
            f"cvat-task-{roundtrip_result['task_id']}-score.json",
            "application/json",
            width="stretch",
        )
