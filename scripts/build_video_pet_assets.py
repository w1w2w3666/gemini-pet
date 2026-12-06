# -*- coding: utf-8 -*-
from __future__ import annotations

"""
将即梦生成的 4 段高清动作视频 (walk / happy_idle / angry_hiss / sleepy) 自动处理为桌宠高清透明序列帧：
1. 自动抹除画面四角边缘可能存在的平台浅色角标水印；
2. 保持『固定机位统一包围盒』裁剪（绝不逐帧居中抵消跳跃与迈步幅度！）；
3. 精细边缘去白底与去白边抗锯齿；
4. 生成腰腿比例微缩协调的『少女变身形态』(tall_proportional.png)；
5. 生成清脆悦耳的非人机互动音效包 (assets/sfx/*.wav)。
"""

from collections import deque
import glob
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
from typing import List, Tuple
import wave
import numpy as np
from PIL import Image, ImageFilter

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEOS_DIR = os.path.join(ROOT_DIR, "assets", "videos")
CHIBI_DIR = os.path.join(ROOT_DIR, "pets", "hajimi_chibi")
TALL_SRC_PNG = (
    os.path.join(ROOT_DIR, "pets", "hajimi", "front.png")
    if os.path.exists(os.path.join(ROOT_DIR, "pets", "hajimi", "front.png"))
    else os.path.join(ROOT_DIR, "assets", "tall_reference", "front.png")
)
SFX_DIR = os.path.join(ROOT_DIR, "assets", "sfx")

FRAME_DIM = 220  # 高清序列帧单帧尺寸 220x220


def clean_video_frame_rgba(rgb: np.ndarray) -> np.ndarray:
    """去除单帧纯白背景及四角浅水印，保留角色内部白裙、白袜与高光。"""
    work = rgb.copy()
    h, w, _ = work.shape

    # 1. 抹白画面四角与最外圈安全留白带（彻底消除平台角标水印，角色居中绝不会碰到角落）
    work[: int(h * 0.13), : int(w * 0.28)] = 255
    work[int(h * 0.89) :, int(w * 0.70) :] = 255
    work[: int(h * 0.04), :] = 255
    work[int(h * 0.96) :, :] = 255
    work[:, : int(w * 0.06)] = 255
    work[:, int(w * 0.94) :] = 255

    r = work[:, :, 0].astype(np.int16)
    g = work[:, :, 1].astype(np.int16)
    b = work[:, :, 2].astype(np.int16)
    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    chroma = max_c - min_c
    lum = (r * 299 + g * 587 + b * 114) // 1000

    # 视频 H.264 压缩后白底通常在 238~255 之间，底部可能有淡淡脚底投影
    walkable = (min_c >= 234) & (chroma <= 18)
    bottom_band = np.zeros((h, w), dtype=bool)
    bottom_band[int(h * 0.86) :, :] = True
    ground_shadow = bottom_band & (lum >= 210) & (min_c >= 198) & (chroma <= 34)
    walkable = walkable | ground_shadow

    bg = np.zeros((h, w), dtype=bool)
    q: deque[Tuple[int, int]] = deque()
    for x in range(w):
        bg[0, x] = True
        q.append((0, x))
        bg[h - 1, x] = True
        q.append((h - 1, x))
    for y in range(h):
        if not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and walkable[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    # 识别双腿、手臂与发丝间被围住的纯白背景孔洞
    pure_hole = (~bg) & (((min_c >= 245) & (chroma <= 10)) | ground_shadow)
    visited = np.zeros((h, w), dtype=bool)
    strong_border = (lum < 182) | (chroma > 28)
    ys, xs = np.where(pure_hole)
    for sy, sx in zip(ys, xs):
        if visited[sy, sx]:
            continue
        comp = []
        btot = 0
        bstr = 0
        cq: deque[Tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        while cq:
            cy, cx = cq.popleft()
            comp.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w:
                    if pure_hole[ny, nx]:
                        if not visited[ny, nx]:
                            visited[ny, nx] = True
                            cq.append((ny, nx))
                    elif not bg[ny, nx]:
                        btot += 1
                        if strong_border[ny, nx]:
                            bstr += 1
        if len(comp) >= 35 and btot > 0 and (bstr / float(btot)) >= 0.56:
            for py, px in comp:
                bg[py, px] = True

    alpha = np.where(bg, 0.0, 255.0).astype(np.float32)
    bg_dil = bg.copy()
    bg_dil[1:, :] |= bg[:-1, :]
    bg_dil[:-1, :] |= bg[1:, :]
    bg_dil[:, 1:] |= bg[:, :-1]
    bg_dil[:, :-1] |= bg[:, 1:]
    edge = bg_dil & (~bg)

    whitish_edge = edge & (min_c > 195) & (chroma < 30)
    fade = np.clip((248.0 - lum.astype(np.float32)) / 52.0, 0.05, 1.0)
    alpha = np.where(whitish_edge, alpha * fade, alpha)

    alpha_im = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8), "L").filter(
        ImageFilter.GaussianBlur(radius=0.55)
    )
    blur_arr = np.array(alpha_im, dtype=np.float32)
    final_alpha = np.where(bg, 0.0, np.where(edge, blur_arr, alpha))

    out_rgb = work.astype(np.float32)
    decontam = edge & (final_alpha > 5) & (final_alpha < 245)
    a_norm = np.clip(final_alpha / 255.0, 0.25, 1.0)[:, :, None]
    cleaned = np.clip((out_rgb - (1.0 - a_norm) * 255.0) / a_norm, 0.0, 255.0)
    out_rgb = np.where(decontam[:, :, None], cleaned, out_rgb)

    return np.dstack([out_rgb.astype(np.uint8), np.clip(final_alpha, 0, 255).astype(np.uint8)])


def extract_video_rgba_sequence(
    mp4_path: str, fps: int = 12, start_sec: float = 0.0, duration_sec: float = 0.0
) -> List[Image.Image]:
    tmp_dir = tempfile.mkdtemp(prefix="hajimi_vid_")
    try:
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        if start_sec > 0:
            cmd += ["-ss", f"{start_sec:.2f}"]
        if duration_sec > 0:
            cmd += ["-t", f"{duration_sec:.2f}"]
        cmd += ["-i", mp4_path, "-vf", f"fps={fps},scale=420:420", os.path.join(tmp_dir, "f_%04d.png")]
        subprocess.run(cmd, check=True)

        files = sorted(glob.glob(os.path.join(tmp_dir, "f_*.png")))
        rgba_list: List[np.ndarray] = []
        x_min_all, y_min_all, x_max_all, y_max_all = 9999, 9999, 0, 0

        for fp in files:
            arr = np.array(Image.open(fp).convert("RGB"))
            rgba = clean_video_frame_rgba(arr)
            rgba_list.append(rgba)
            ys, xs = np.where(rgba[:, :, 3] > 20)
            if len(xs) > 0:
                x_min_all = min(x_min_all, int(xs.min()))
                y_min_all = min(y_min_all, int(ys.min()))
                x_max_all = max(x_max_all, int(xs.max()))
                y_max_all = max(y_max_all, int(ys.max()))

        if not rgba_list:
            return []

        # 使用整段视频的统一相机包围盒，完整保留蹦跳高度与跺脚迈步位移！
        h, w, _ = rgba_list[0].shape
        pad = 8
        x0 = max(0, x_min_all - pad)
        y0 = max(0, y_min_all - pad)
        x1 = min(w, x_max_all + pad + 1)
        y1 = min(h, y_max_all + pad + 1)

        box_w = x1 - x0
        box_h = y1 - y0
        scale = min((FRAME_DIM - 10) / float(box_w), (FRAME_DIM - 10) / float(box_h))
        tw = max(1, int(round(box_w * scale)))
        th = max(1, int(round(box_h * scale)))
        paste_x = (FRAME_DIM - tw) // 2
        paste_y = FRAME_DIM - 6 - th  # 底部基准对齐

        out_frames: List[Image.Image] = []
        for rgba in rgba_list:
            crop_im = Image.fromarray(rgba[y0:y1, x0:x1], "RGBA").resize(
                (tw, th), Image.Resampling.LANCZOS
            )
            canvas = Image.new("RGBA", (FRAME_DIM, FRAME_DIM), (0, 0, 0, 0))
            canvas.paste(crop_im, (paste_x, paste_y), crop_im)
            out_frames.append(canvas)
        return out_frames
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def save_grid_spritesheet(frames: List[Image.Image], out_path: str, cols: int = 10) -> Tuple[int, int]:
    rows = int(math.ceil(len(frames) / float(cols)))
    sheet = Image.new("RGBA", (FRAME_DIM * cols, FRAME_DIM * rows), (0, 0, 0, 0))
    for idx, im in enumerate(frames):
        r = idx // cols
        c = idx % cols
        sheet.paste(im, (c * FRAME_DIM, r * FRAME_DIM))
    sheet.save(out_path, "PNG", optimize=True)
    return cols, rows


def build_proportional_tall_hajimi(src_png: str, out_png: str):
    """
    将修长版哈基米改造为协调好看的『星芒少女变身形态』：
    - 上半身（头、猫耳、异色瞳五官、肩膀胸口 y = 0 ~ 46%）保持 100% 原画比例绝不变形；
    - 下半身修长腿部（y = 46% ~ 100%）柔和纵向微缩 16%，消除瘦长竹竿感，同时横向略微舒展 4%！
    """
    im = Image.open(src_png).convert("RGBA")
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 15)
    cropped = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    w, h = cropped.size

    split_y = int(h * 0.46)
    upper = cropped.crop((0, 0, w, split_y))
    lower = cropped.crop((0, split_y, w, h))

    # 下半身纵向压缩至 83%（缩短过长小腿），整体宽度微增 5% 让比例更饱满灵动
    new_w = int(round(w * 1.05))
    upper_resized = upper.resize((new_w, split_y), Image.Resampling.LANCZOS)
    new_lower_h = int(round(lower.height * 0.83))
    lower_resized = lower.resize((new_w, new_lower_h), Image.Resampling.LANCZOS)

    combined_h = split_y + new_lower_h
    combined = Image.new("RGBA", (new_w, combined_h), (0, 0, 0, 0))
    combined.paste(upper_resized, (0, 0))
    combined.paste(lower_resized, (0, split_y))

    # 输出高分 360x440 立绘（供窗口动态放大至 285px 高度渲染）
    target_h = 420
    scale = target_h / float(combined_h)
    target_w = int(round(new_w * scale))
    final_im = combined.resize((target_w, target_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (340, 435), (0, 0, 0, 0))
    canvas.paste(final_im, ((340 - target_w) // 2, 430 - target_h), final_im)
    canvas.save(out_png, "PNG")


def generate_cute_sfx():
    """合成清脆软萌的游戏级互动短音效（零人机感，用户也可随时放自定义 mp3/wav 覆盖）。"""
    os.makedirs(SFX_DIR, exist_ok=True)
    sr = 44100

    def write_wav(name: str, samples: List[float]):
        path = os.path.join(SFX_DIR, name)
        with wave.open(path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            buf = bytearray()
            for s in samples:
                val = max(-32767, min(32767, int(s * 32767.0)))
                buf.extend(struct.pack("<h", val))
            wf.writeframes(bytes(buf))

    # 1. pat.wav：软萌上扬双音风铃（C6 -> G6 清透木琴泛音）
    pat = []
    for i in range(int(sr * 0.24)):
        t = i / float(sr)
        freq = 1046.5 if t < 0.09 else 1567.98
        lt = t if t < 0.09 else (t - 0.09)
        env = math.exp(-lt * 22.0) * min(1.0, lt * 250.0)
        val = (math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(4 * math.pi * freq * t)) * env * 0.28
        pat.append(val)
    write_wav("pat.wav", pat)

    # 2. drag.wav：Q弹气泡拎起音（柔和频率上滑 480Hz -> 880Hz）
    drag = []
    for i in range(int(sr * 0.16)):
        t = i / float(sr)
        freq = 480.0 + (t / 0.16) * 440.0
        env = math.sin((t / 0.16) * math.pi)
        drag.append(math.sin(2 * math.pi * freq * t) * env * 0.24)
    write_wav("drag.wav", drag)

    # 3. angry.wav：傲娇炸毛嘟嘴双促音
    angry = []
    for i in range(int(sr * 0.28)):
        t = i / float(sr)
        active = (0.0 <= t <= 0.11) or (0.14 <= t <= 0.27)
        if not active:
            angry.append(0.0)
            continue
        lt = t if t <= 0.11 else (t - 0.14)
        freq = 620.0 - lt * 900.0
        env = math.exp(-lt * 14.0)
        val = (math.sin(2 * math.pi * freq * t) + 0.45 * math.sin(6 * math.pi * freq * t)) * env * 0.26
        angry.append(val)
    write_wav("angry.wav", angry)

    # 4. transform.wav：星芒魔法少女变身竖琴琶音 (C6 - E6 - G6 - B6 - C7)
    notes = [1046.5, 1318.5, 1568.0, 1975.5, 2093.0]
    trans = [0.0] * int(sr * 0.52)
    for idx, freq in enumerate(notes):
        start_i = int(idx * 0.075 * sr)
        for j in range(int(0.24 * sr)):
            if start_i + j >= len(trans):
                break
            lt = j / float(sr)
            env = math.exp(-lt * 13.0) * min(1.0, lt * 300.0)
            trans[start_i + j] += (
                math.sin(2 * math.pi * freq * lt) + 0.25 * math.sin(4 * math.pi * freq * lt)
            ) * env * 0.20
    write_wav("transform.wav", trans)


def main():
    os.makedirs(CHIBI_DIR, exist_ok=True)
    print("[1/4] 正在抽帧并无损抠图 4 段即梦高清动作视频...")

    walk_frames = extract_video_rgba_sequence(os.path.join(VIDEOS_DIR, "walk.mp4"), fps=14)
    # happy_idle 前 1.8 秒是甜美眨眼摇尾巴待机，整段 5 秒是欢呼高举双手蹦跳！
    idle_frames = extract_video_rgba_sequence(
        os.path.join(VIDEOS_DIR, "happy_idle.mp4"), fps=12, start_sec=0.0, duration_sec=1.9
    )
    happy_frames = extract_video_rgba_sequence(
        os.path.join(VIDEOS_DIR, "happy_idle.mp4"), fps=14, start_sec=1.1, duration_sec=3.9
    )
    angry_frames = extract_video_rgba_sequence(os.path.join(VIDEOS_DIR, "angry_hiss.mp4"), fps=14)
    sleep_frames = extract_video_rgba_sequence(os.path.join(VIDEOS_DIR, "sleepy.mp4"), fps=12)

    sheets_meta = {}
    for key, frames, fps, loop, ping_pong in [
        ("idle", idle_frames, 12, True, True),
        ("walk", walk_frames, 15, True, False),
        ("happy", happy_frames, 14, True, True),
        ("error", angry_frames, 14, True, True),
        ("sleep", sleep_frames, 12, True, True),
    ]:
        fname = f"anim_{key}.png"
        cols, _rows = save_grid_spritesheet(frames, os.path.join(CHIBI_DIR, fname), cols=10)
        sheets_meta[key] = {
            "sheet": fname,
            "frameWidth": FRAME_DIM,
            "frameHeight": FRAME_DIM,
            "cols": cols,
            "frames": len(frames),
            "fps": fps,
            "loop": loop,
            "pingPong": ping_pong,
        }
        print(f"  -> {key}: {len(frames)} 帧高清透明序列图已导出 ({fname})")

    print("[2/4] 正在制作比例协调的『少女形态变身』立绘...")
    if os.path.exists(TALL_SRC_PNG):
        build_proportional_tall_hajimi(TALL_SRC_PNG, os.path.join(CHIBI_DIR, "tall_proportional.png"))

    print("[3/4] 正在生成清脆非人机互动短音效包...")
    generate_cute_sfx()

    print("[4/4] 正在更新哈基米皮肤清单 pet.json...")
    manifest_path = os.path.join(CHIBI_DIR, "pet.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    manifest["mode"] = "hybrid_video"
    manifest["name"] = "哈基米"
    manifest["displaySize"] = 185
    manifest["tallTransformFile"] = "tall_proportional.png"
    manifest["tallDisplaySize"] = 295
    manifest["videoAnimations"] = sheets_meta

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # 将原大版参考素材备份到 assets/tall_reference 后，合并移除旧独立大版皮肤目录
    old_tall_dir = os.path.join(ROOT_DIR, "pets", "hajimi")
    if os.path.isdir(old_tall_dir):
        backup_tall = os.path.join(ROOT_DIR, "assets", "tall_reference")
        os.makedirs(backup_tall, exist_ok=True)
        for fn in ("front.png", "side_left.png", "back.png", "reference_three_view.jpg"):
            sp = os.path.join(old_tall_dir, fn)
            if os.path.exists(sp):
                shutil.copy2(sp, os.path.join(backup_tall, fn))
        shutil.rmtree(old_tall_dir, ignore_errors=True)

    print("[DONE] 全部真动作序列帧、协调少女变身与短音效构建完毕！")


if __name__ == "__main__":
    main()
