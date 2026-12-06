# -*- coding: utf-8 -*-
"""
高清版动作轨道构建（v2）：
- 在 640px 工作分辨率下用 OpenCV 连通域快速去白底（保护白裙/白袜/白龙娘衣服）
- 整段视频统一包围盒裁剪（保留蹦跳/扑腾幅度），输出高度 400px 高清帧 + 轻度线条锐化
- 单人 / 少女 / 双人 / 三人 轨道统一写入 pet.json 的 videoAnimations（含宽高比、显示倍率、是否循环）
"""
from __future__ import annotations

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from typing import List, Optional

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VID = os.path.join(ROOT, "assets", "videos")
PET = os.path.join(ROOT, "pets", "hajimi_chibi")
FFMPEG = r"E:\ffmpeg\ffmpeg-8.1.1-essentials_build\bin\ffmpeg.exe"
OUT_H = 400
WORK = 640


def cutout(rgb: np.ndarray) -> np.ndarray:
    """rgb: HxWx3 uint8 -> HxWx4 uint8"""
    h, w, _ = rgb.shape
    img = rgb.copy()
    # 去掉右下角/左上角平台水印区域
    img[int(h * 0.90):, int(w * 0.72):] = 255
    img[: int(h * 0.07), : int(w * 0.22)] = 255

    mx = img.max(axis=2).astype(np.int16)
    mn = img.min(axis=2).astype(np.int16)
    chroma = mx - mn
    lum = (0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]).astype(np.int16)

    walk = (mn >= 232) & (chroma <= 18)
    band = np.zeros((h, w), bool)
    band[int(h * 0.82):, :] = True
    walk |= band & (lum >= 205) & (mn >= 195) & (chroma <= 36)  # 脚底淡投影

    n, lab = cv2.connectedComponents(walk.astype(np.uint8), connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border)) & walk

    # 被线稿/发丝围住的纯白背景孔洞
    hole = (~bg) & (mn >= 244) & (chroma <= 10)
    strong = ((lum < 185) | (chroma > 28)).astype(np.uint8)
    n2, lab2, stats, _ = cv2.connectedComponentsWithStats(hole.astype(np.uint8), connectivity=4)
    kernel = np.ones((3, 3), np.uint8)
    for i in range(1, n2):
        x, y, ww, hh, area = stats[i]
        if area < 30:
            continue
        x0, y0 = max(0, x - 2), max(0, y - 2)
        x1, y1 = min(w, x + ww + 2), min(h, y + hh + 2)
        comp = (lab2[y0:y1, x0:x1] == i).astype(np.uint8)
        ring = cv2.dilate(comp, kernel) & (1 - comp) & (~bg[y0:y1, x0:x1]).astype(np.uint8)
        tot = int(ring.sum())
        if tot and strong[y0:y1, x0:x1][ring > 0].mean() >= 0.55:
            bg[y0:y1, x0:x1] |= comp.astype(bool)

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # 去掉孤立小碎点
    n3, lab3, st3, _ = cv2.connectedComponentsWithStats((alpha > 0).astype(np.uint8), connectivity=8)
    if n3 > 2:
        keep_min = max(250, int(st3[1:, 4].max() * 0.004))
        for i in range(1, n3):
            if st3[i, 4] < keep_min:
                alpha[lab3 == i] = 0

    # 边缘去白边
    fg = alpha > 0
    edge = fg & (cv2.dilate((~fg).astype(np.uint8), kernel) > 0)
    whit = edge & (mn > 195) & (chroma < 30)
    fade = np.clip((248.0 - lum) / 52.0, 0.05, 1.0)
    a = alpha.astype(np.float32)
    a[whit] *= fade[whit]
    a_blur = cv2.GaussianBlur(a, (3, 3), 0.6)
    a = np.where(edge, a_blur, a)
    a[~fg] = 0

    out = img.astype(np.float32)
    an = np.clip(a / 255.0, 0.25, 1.0)[:, :, None]
    clean = np.clip((out - (1 - an) * 255.0) / an, 0, 255)
    mask = (edge & (a > 5) & (a < 245))[:, :, None]
    out = np.where(mask, clean, out)
    return np.dstack([out.astype(np.uint8), a.astype(np.uint8)])


def extract(name: str, fps: int, start: float = 0.0, dur: float = 0.0) -> List[Image.Image]:
    src = os.path.join(VID, f"{name}.mp4")
    tmp = tempfile.mkdtemp(prefix="hj_")
    try:
        cmd = [FFMPEG, "-y", "-loglevel", "error"]
        if start > 0:
            cmd += ["-ss", f"{start:.2f}"]
        if dur > 0:
            cmd += ["-t", f"{dur:.2f}"]
        cmd += ["-i", src, "-vf", f"fps={fps},scale={WORK}:-2:flags=lanczos", os.path.join(tmp, "f_%04d.png")]
        subprocess.run(cmd, check=True)
        files = sorted(glob.glob(os.path.join(tmp, "f_*.png")))
        rgbas = [cutout(np.array(Image.open(f).convert("RGB"))) for f in files]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not rgbas:
        return []
    x0 = y0 = 10 ** 9
    x1 = y1 = 0
    for r in rgbas:
        ys, xs = np.where(r[:, :, 3] > 20)
        if len(xs):
            x0, y0 = min(x0, xs.min()), min(y0, ys.min())
            x1, y1 = max(x1, xs.max()), max(y1, ys.max())
    pad = 6
    h, w = rgbas[0].shape[:2]
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(w, x1 + pad + 1), min(h, y1 + pad + 1)
    bw, bh = x1 - x0, y1 - y0
    tw = int(round(bw * OUT_H / bh))
    frames = []
    for r in rgbas:
        im = Image.fromarray(r[y0:y1, x0:x1], "RGBA").resize((tw, OUT_H), Image.Resampling.LANCZOS)
        rr, gg, bb, aa = im.split()
        rgb = Image.merge("RGB", (rr, gg, bb)).filter(ImageFilter.UnsharpMask(radius=1.0, percent=80, threshold=3))
        frames.append(Image.merge("RGBA", (*rgb.split(), aa)))
    return frames


def save_sheet(frames: List[Image.Image], fn: str) -> dict:
    fw, fh = frames[0].size
    cols = min(10, len(frames))
    rows = math.ceil(len(frames) / cols)
    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % cols) * fw, (i // cols) * fh))
    sheet.save(os.path.join(PET, fn), "PNG", optimize=True)
    return {"sheet": fn, "frameWidth": fw, "frameHeight": fh, "cols": cols, "frames": len(frames)}


# name, video, fps, start, dur, loop, pingpong, heightScale(相对Q版基础高度)
TRACKS = [
    ("blink", "happy_idle", 12, 0.0, 1.9, False, True, 1.0),
    ("walk", "walk", 12, 0.0, 0.0, True, False, 1.0),
    ("happy", "happy_idle", 12, 1.1, 3.9, False, False, 1.0),
    ("error", "angry_hiss", 12, 0.0, 0.0, False, False, 1.0),
    ("sleep", "sleepy", 10, 0.0, 0.0, True, True, 1.0),
    ("drag", "drag_flail", 12, 0.6, 4.4, True, True, 1.12),
    ("eat", "eat_fish", 12, 0.0, 2.2, False, True, 1.0),
    ("tall", "tall_grace", 12, 0.0, 0.0, True, True, 1.62),
    ("collab_whale", "collab_whale", 12, 0.0, 0.0, False, False, 1.05),
    ("collab_trio", "collab_trio", 12, 0.0, 0.0, False, False, 1.0),
    ("collab_drool", "collab_drool", 12, 0.0, 0.0, False, False, 1.05),
    ("collab_noble", "collab_noble", 12, 0.0, 0.0, False, False, 1.08),
]


def main(only: Optional[List[str]] = None):
    for f in glob.glob(os.path.join(PET, "anim_*.png")):
        if not only:
            os.remove(f)
    mp = os.path.join(PET, "pet.json")
    with open(mp, "r", encoding="utf-8") as f:
        man = json.load(f)
    anims = man.get("videoAnimations", {}) if only else {}
    for name, vid, fps, st, du, loop, pp, hs in TRACKS:
        if only and name not in only:
            continue
        frames = extract(vid, fps, st, du)
        meta = save_sheet(frames, f"anim_{name}.png")
        meta.update({"fps": fps, "loop": loop, "pingPong": pp, "heightScale": hs})
        anims[name] = meta
        print(f"  {name}: {meta['frames']} frames {meta['frameWidth']}x{meta['frameHeight']}")
    man["mode"] = "hybrid_video"
    man["videoAnimations"] = anims
    man["views"] = {"front": "front_uhd.png", "side_left": "side_left.png", "back": "back.png"}
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print("DONE")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
