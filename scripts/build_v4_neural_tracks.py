# -*- coding: utf-8 -*-
from __future__ import annotations

"""
v4 全量动漫神经网络 (`isnet-anime`) 高清动作轨道抽帧构建器：
- 每一帧均通过 `isnet-anime` + 背景色反混去边处理：
  彻底杜绝深色壁纸上的发丝缝隙白渣，100% 保护白色猫耳绒毛、白袜子、大白饭、白龙衣服不破洞！
- 保持整段视频统一相机包围盒裁剪，完整保留飞扑、蹦跳、贴脸敲屏幕与转圈幅度！
- 输出 420px 高分辨率锐化序列帧，支持高分屏清晰渲染。
"""

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from typing import List, Optional, Tuple
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.anime_matting import anime_cutout_rgba, get_anime_session

VID_V1 = os.path.join(ROOT, "assets", "videos")
VID_V2 = os.path.join(ROOT, "assets", "videos_v2")
PET_DIR = os.path.join(ROOT, "pets", "hajimi_chibi")
FFMPEG = r"E:\ffmpeg\ffmpeg-8.1.1-essentials_build\bin\ffmpeg.exe"

OUT_H = 420


def resolve_video(rel_path: str) -> str:
    p2 = os.path.join(VID_V2, rel_path)
    if os.path.exists(p2):
        return p2
    return os.path.join(VID_V1, rel_path)


def extract_neural_track(
    vid_file: str, fps: int = 11, start: float = 0.0, dur: float = 0.0
) -> List[Image.Image]:
    src = resolve_video(vid_file)
    tmp = tempfile.mkdtemp(prefix="hj_v4_")
    try:
        cmd = [FFMPEG, "-y", "-loglevel", "error"]
        if start > 0:
            cmd += ["-ss", f"{start:.2f}"]
        if dur > 0:
            cmd += ["-t", f"{dur:.2f}"]
        # 768px 高清抽帧送入 isnet-anime 分割
        cmd += ["-i", src, "-vf", f"fps={fps},scale=768:-2:flags=lanczos", os.path.join(tmp, "f_%04d.png")]
        subprocess.run(cmd, check=True)
        files = sorted(glob.glob(os.path.join(tmp, "f_*.png")))

        rgbas: List[np.ndarray] = []
        x0, y0, x1, y1 = 10**9, 10**9, 0, 0

        for fp in files:
            raw_im = Image.open(fp).convert("RGB")
            cut_pil = anime_cutout_rgba(raw_im)
            arr = np.array(cut_pil)
            rgbas.append(arr)
            ys, xs = np.where(arr[:, :, 3] > 24)
            if len(xs) > 0:
                x0 = min(x0, int(xs.min()))
                y0 = min(y0, int(ys.min()))
                x1 = max(x1, int(xs.max()))
                y1 = max(y1, int(ys.max()))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if not rgbas or x1 <= x0 or y1 <= y0:
        return []

    h, w = rgbas[0].shape[:2]
    pad = 6
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(w, x1 + pad + 1), min(h, y1 + pad + 1)
    bw, bh = x1 - x0, y1 - y0
    tw = max(1, int(round(bw * OUT_H / float(bh))))

    out_frames: List[Image.Image] = []
    for arr in rgbas:
        im = Image.fromarray(arr[y0:y1, x0:x1], "RGBA").resize((tw, OUT_H), Image.Resampling.LANCZOS)
        r, g, b, a = im.split()
        rgb = Image.merge("RGB", (r, g, b)).filter(
            ImageFilter.UnsharpMask(radius=0.95, percent=95, threshold=3)
        )
        out_frames.append(Image.merge("RGBA", (*rgb.split(), a)))
    return out_frames


def save_sheet(frames: List[Image.Image], fn: str) -> dict:
    fw, fh = frames[0].size
    cols = min(8, len(frames))
    rows = int(math.ceil(len(frames) / float(cols)))
    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % cols) * fw, (i // cols) * fh))
    sheet.save(os.path.join(PET_DIR, fn), "PNG", optimize=True)
    return {"sheet": fn, "frameWidth": fw, "frameHeight": fh, "cols": cols, "frames": len(frames)}


# (track_id, mp4_name, fps, start, dur, loop, pingPong, heightScale)
V4_TRACKS = [
    ("blink", "happy_idle.mp4", 11, 0.0, 1.9, False, True, 1.0),
    ("walk", "walk.mp4", 12, 0.0, 0.0, True, False, 1.0),            # 优先取 v2 欢快大步跑，侧走存 walk_side!
    ("drag", "drag.mp4", 12, 0.0, 0.0, True, True, 1.08),            # v2 无假手四肢悬空乱蹬
    ("error", "error.mp4", 12, 0.0, 0.0, False, False, 1.15),        # v2 超雄呲牙猛扑挠屏
    ("knock_screen", "knock_screen.mp4", 12, 0.0, 0.0, False, False, 1.22),  # v2 粉肉垫贴脸敲玻璃
    ("happy", "happy_idle.mp4", 12, 1.1, 3.9, False, False, 1.04),
    ("sleep", "sleepy.mp4", 10, 0.0, 0.0, True, True, 1.0),
    ("tall", "tall.mp4", 12, 0.0, 0.0, False, False, 1.58),          # 变大只播一遍，结束后恢复小只
    ("bully_pot_whale", "bully_pot_whale.mp4", 11, 0.0, 0.0, False, False, 1.16),
    ("bully_bite_whale", "bully_bite_whale.mp4", 11, 0.0, 0.0, False, False, 1.14),
    ("bully_steal_rice", "bully_steal_rice.mp4", 11, 0.0, 0.0, False, False, 1.16),
    ("tease_drool_dragon", "tease_drool_dragon.mp4", 11, 0.0, 0.0, False, False, 1.10),
    ("collab_whale", "collab_whale.mp4", 11, 0.0, 0.0, False, False, 1.08),
    ("collab_noble", "collab_noble.mp4", 11, 0.0, 0.0, False, False, 1.10),
    ("collab_trio", "collab_trio.mp4", 10, 0.0, 0.0, False, False, 1.04),
    ("eat_hotpot", "eat_hotpot.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("drink_boba", "drink_boba.mp4", 12, 0.0, 0.0, False, False, 1.08),
    ("fest_lion", "fest_lion.mp4", 12, 0.0, 0.0, False, False, 1.18),
    ("play_yarn", "play_yarn.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("costume_maid", "costume_maid.mp4", 12, 0.0, 0.0, False, False, 1.08),
    ("fest_leaves", "fest_leaves.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("orca_lecture", "orca_lecture.mp4", 11, 0.0, 0.0, False, False, 1.10),
    ("fest_spring", "fest_spring.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("fest_christmas", "fest_christmas.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("fest_moon", "fest_moon.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("fest_birthday", "fest_birthday.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("mood_tsundere", "mood_tsundere.mp4", 12, 0.0, 0.0, False, False, 1.08),
    ("mood_shy", "mood_shy.mp4", 12, 0.0, 0.0, False, False, 1.08),
    ("mood_sleepy", "mood_sleepy.mp4", 11, 0.0, 0.0, False, False, 1.08),
    ("mood_sad", "mood_sad.mp4", 11, 0.0, 0.0, False, False, 1.08),
    ("balance_low", "balance_low.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("balance_ok", "balance_ok.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("balance_rich", "balance_rich.mp4", 12, 0.0, 0.0, False, False, 1.14),
    ("eat_dried_fish", "eat_dried_fish.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("eat_cake_cream", "eat_cake_cream.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("eat_icecream", "eat_icecream.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("eat_yogurt_lid", "eat_yogurt_lid.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("play_box", "play_box.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("play_teaser", "play_teaser.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("play_mirror", "play_mirror.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("costume_pajama", "costume_pajama.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("costume_devil", "costume_devil.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("costume_angel", "costume_angel.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("costume_vampire", "costume_vampire.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("costume_mecha", "costume_mecha.mp4", 12, 0.0, 0.0, False, False, 1.14),
    ("costume_bachelor", "costume_bachelor.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("balance_piggybank", "balance_piggybank.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("balance_kline", "balance_kline.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("balance_gold_chain", "balance_gold_chain.mp4", 12, 0.0, 0.0, False, False, 1.12),
    # batch2 11 clips
    ("play_ghost_eye", "play_ghost_eye.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("work_code_fix", "work_code_fix.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("work_progress_bar", "work_progress_bar.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("work_window_pile", "work_window_pile.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("work_overtime_nap", "work_overtime_nap.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("work_slacking", "work_slacking.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("play_monitor_perch", "play_monitor_perch.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("daily_rain_window", "daily_rain_window.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("mood_jealous", "mood_jealous.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("mood_nuzzle", "mood_nuzzle.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("mood_startle", "mood_startle.mp4", 12, 0.0, 0.0, False, False, 1.10),
    # batch3 usable 8 (v2 sources staged as track names)
    ("play_thanos_snap", "play_thanos_snap.mp4", 12, 0.0, 0.0, False, False, 1.12),
    ("daily_ice_cup", "daily_ice_cup.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("look_around", "look_around.mp4", 12, 0.0, 0.0, False, False, 1.10),
    ("stretch", "stretch.mp4", 12, 0.0, 0.0, False, False, 1.10),
]


def main(only: Optional[List[str]] = None):
    get_anime_session()
    # 侧面迈步走路单独从 v1 walk.mp4 提取为 walk，正面欢快蹦跑从 v2 walk.mp4 提取为 run_joy！
    mp = os.path.join(PET_DIR, "pet.json")
    with open(mp, "r", encoding="utf-8") as f:
        man = json.load(f)
    anims = man.get("videoAnimations", {}) if only else {}

    if not only:
        for old_png in glob.glob(os.path.join(PET_DIR, "anim_*.png")):
            os.remove(old_png)

    # 先构建侧面走路 walk (来自 VID_V1/walk.mp4) 与 正面蹦跑 run_joy (来自 VID_V2/walk.mp4)
    special_walks = [
        ("walk", os.path.join(VID_V1, "walk.mp4"), 13, True, False, 1.0),
        ("run_joy", os.path.join(VID_V2, "walk.mp4"), 12, True, False, 1.05),
    ]
    for tid, full_mp4, fps, loop, pp, hs in special_walks:
        if only and tid not in only:
            continue
        frames = extract_neural_track(full_mp4, fps=fps)
        meta = save_sheet(frames, f"anim_{tid}.png")
        meta.update({"fps": fps, "loop": loop, "pingPong": pp, "heightScale": hs})
        anims[tid] = meta
        print(f"[OK] {tid}: {meta['frames']} frames ({meta['frameWidth']}x{meta['frameHeight']})", flush=True)

    for tid, vid_fn, fps, st, du, loop, pp, hs in V4_TRACKS:
        if tid == "walk":
            continue
        if only and tid not in only:
            continue
        frames = extract_neural_track(vid_fn, fps=fps, start=st, dur=du)
        meta = save_sheet(frames, f"anim_{tid}.png")
        meta.update({"fps": fps, "loop": loop, "pingPong": pp, "heightScale": hs})
        anims[tid] = meta
        print(f"[OK] {tid}: {meta['frames']} frames ({meta['frameWidth']}x{meta['frameHeight']})", flush=True)

    man["mode"] = "hybrid_video"
    man["displaySize"] = 195
    man["views"] = {"front": "front_uhd.png", "side_left": "side_left.png", "back": "back.png"}
    man["videoAnimations"] = anims
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print("[ALL V4 NEURAL TRACKS DONE!]", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
