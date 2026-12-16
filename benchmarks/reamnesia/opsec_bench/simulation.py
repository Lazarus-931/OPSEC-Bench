"""Synthetic cross-cuts and controlled, independent rigid-body drops."""

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

import mujoco as mj
import numpy as np
from PIL import Image

PX = 12
MM = 0.01
DT = 0.0002
SECONDS = 0.6
THICKNESS = 0.12
PROFILES = {"n2205": (1, 1, 0), "stagger": (1, 1, 0.2)}


@dataclass(frozen=True)
class Cut:
    page: int
    x: float
    y: float
    w: float
    h: float


def cut_page(page, profile, width=210, height=297):
    """Use hundredths of a millimeter so adjacent cuts share exact endpoints."""
    pitch, length, phase = (round(v * 100) for v in PROFILES[profile])
    width, height = round(width * 100), round(height * 100)
    for lane, x in enumerate(range(0, width, pitch)):
        offset = (lane * phase) % length
        for top in range(offset - length, height, length):
            y = max(0, top)
            h = min(height, top + length) - y
            if h > 0:
                yield Cut(page, x / 100, y / 100, min(pitch, width - x) / 100, h / 100)


def check_partition(cuts, sizes, profile):
    pitch, length, _ = PROFILES[profile]
    spans = [defaultdict(list) for _ in sizes]
    for c in cuts:
        if not (0 < c.w <= 1 and c.w * c.h <= 5):
            raise ValueError("Exceeds regular paper P-7 bounds")
        if not (c.w <= pitch and 0 < c.h <= length):
            raise ValueError("Exceeds selected cutter dimensions")
        if not 0 <= c.page < len(sizes):
            raise ValueError("Invalid source page")
        x, y, w, h = (round(v * 100) for v in (c.x, c.y, c.w, c.h))
        spans[c.page][(x, w)].append((y, h))
    for lanes, (width, height) in zip(spans, sizes):
        right = 0
        for (x, w), pieces in sorted(lanes.items()):
            if x != right:
                raise ValueError("Lanes must meet without gaps or overlap")
            bottom = 0
            for y, h in sorted(pieces):
                if y != bottom:
                    raise ValueError("Fragments must meet without gaps or overlap")
                bottom = y + h
            if bottom != round(height * 100):
                raise ValueError("Lane does not cover sheet height")
            right = x + w
        if right != round(width * 100):
            raise ValueError("Lanes do not cover sheet width")
    area = math.fsum(c.w * c.h for c in cuts)
    if not math.isclose(area, sum(w * h for w, h in sizes)):
        raise ValueError("Area mismatch")
    return {
        "pages": len(sizes),
        "sizes_mm": sizes,
        "pieces": len(cuts),
        "area_mm2": round(area, 4),
        "max_area_mm2": round(max(c.w * c.h for c in cuts), 4),
        "max_width_mm": max(c.w for c in cuts),
        "max_length_mm": max(c.h for c in cuts),
    }


@lru_cache(maxsize=20)
def model_for(w, h, n, dt):
    size = " ".join(str(v * MM / 2) for v in (w, h, THICKNESS))
    body = f'<body><freejoint/><geom type="box" size="{size}" density="67" contype="1" conaffinity="2"/></body>'
    xml = f"""<mujoco>
      <option timestep="{dt}" gravity="0 0 -98.1"/>
      <default><geom friction="0.6 0.003 0.0001" solref="0.0006 1"/></default>
      <worldbody>
        <geom type="plane" size="0 0 .1" conaffinity="1" contype="2"/>
        {body * n}
      </worldbody>
    </mujoco>"""
    return mj.MjModel.from_xml_string(xml)


def drop(w, h, n, rng, record=False, dt=DT, seconds=SECONDS):
    if not (
        dt > 0 and seconds >= dt and math.isclose(round(seconds / dt) * dt, seconds)
    ):
        raise ValueError("Duration must contain a whole number of simulation ticks")
    if record and (
        seconds < 0.004
        or not math.isclose(round(seconds / 0.004) * 0.004, seconds)
        or not math.isclose(round(0.004 / dt) * dt, 0.004)
    ):
        raise ValueError("Recorded trajectories must align with 4 ms samples")
    model = model_for(w, h, n, dt)
    data = mj.MjData(model)
    p = data.qpos.reshape(n, 7)
    p[:, 0] = np.arange(n) * 0.7
    p[:, 2] = rng.uniform(0.30, 0.46, n)
    p[:, 3:] = rng.normal(size=(n, 4))
    p[:, 3:] /= np.linalg.norm(p[:, 3:], axis=1, keepdims=True)
    spin = 8.0
    data.qvel.reshape(n, 6)[:, 3:] = rng.uniform(-spin, spin, (n, 3))
    origin = p[:, 0].copy()
    history = []

    def sample():
        mj.mj_forward(model, data)
        xyz = data.xpos[1:].copy()
        xyz[:, 0] -= origin
        rot = data.xmat[1:].reshape(n, 3, 3).copy()
        if record:
            history.append(
                np.column_stack([xyz / MM, rot.reshape(n, 9)]).round(6).tolist()
            )
        return xyz / MM, rot

    if record:
        sample()
        for _ in range(round(seconds / 0.004)):
            mj.mj_step(model, data, nstep=round(0.004 / dt))
            xyz, rot = sample()
    else:
        mj.mj_step(model, data, nstep=round(seconds / dt))
        xyz, rot = sample()
    if any(warning.number for warning in data.warning):
        raise RuntimeError("MuJoCo reported a simulation warning")
    speed = np.linalg.norm(data.qvel.reshape(n, 6)[:, :3], axis=1) / MM
    if not all(np.isfinite(a).all() for a in (rot, xyz, speed)):
        raise ValueError("Nonfinite state")
    return xyz, rot, speed, history


def simulate(cuts, seed, dt=DT, seconds=SECONDS):
    rng = np.random.default_rng(seed)
    groups = defaultdict(list)
    for i, c in enumerate(cuts):
        groups[c.w, c.h].append(i)
    xyz, rot, speed = (
        np.empty((len(cuts), 3)),
        np.empty((len(cuts), 3, 3)),
        np.empty(len(cuts)),
    )
    for (w, h), ids in groups.items():
        for start in range(0, len(ids), 48):
            ix = ids[start : start + 48]
            xyz[ix], rot[ix], speed[ix], _ = drop(
                w, h, len(ix), rng, dt=dt, seconds=seconds
            )
    flat = np.abs(rot[:, 2, 2]) > 0.999
    near = np.abs(xyz[:, 2] - THICKNESS / 2) < 0.02
    settled = flat & near & (speed < 1)
    stats = {
        "settled_face_up": int(((rot[:, 2, 2] > 0) & settled).sum()),
        "flat_and_still": int(settled.sum()),
        "max_center_speed_mm_s": round(float(speed.max()), 5),
        "min_center_z_mm": round(float(xyz[:, 2].min()), 6),
        "max_center_z_mm": round(float(xyz[:, 2].max()), 6),
    }
    return xyz, rot, stats


def project(tile, rotation, side, scale, back=False):
    basis = np.diag([1.0, -1.0])
    matrix = basis @ rotation[:2, :2] @ basis
    if back:
        matrix[0] *= -1
    if abs(np.linalg.det(matrix)) < 0.001:
        return Image.new("RGBA", (side, side))
    inv = np.linalg.inv(matrix) * (PX / scale)
    off = np.array(tile.size) / 2 - inv @ np.array([side / 2, side / 2])
    coeffs = np.column_stack([inv, off]).flatten()
    visible = (rotation[2, 2] > 0) != back
    face = tile if visible else Image.new("RGB", tile.size, "#f1eee1")
    return face.convert("RGBA").transform(
        (side, side), Image.Transform.AFFINE, coeffs, resample=Image.Resampling.BILINEAR
    )


def face_up(rotations):
    """Model manually spreading the pieces face up while keeping their in-plane headings."""
    angles = np.arctan2(rotations[:, 1, 0], rotations[:, 0, 0])
    out = np.zeros_like(rotations)
    out[:, 0, 0] = out[:, 1, 1] = np.cos(angles)
    out[:, 1, 0] = np.sin(angles)
    out[:, 0, 1] = -np.sin(angles)
    out[:, 2, 2] = 1
    return out
