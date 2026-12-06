# -*- coding: utf-8 -*-
from __future__ import annotations

"""
【进阶扩展工具】图生视频（Image-to-Video）一键转连贯桌宠动作包脚本！
如果你以后用 可灵(Kling) / 即梦(Seedance) / Vidu / 万相 用哈基米三视图生成了白底或绿幕动作视频（.mp4 / .gif），
运行：
    python tools/video_to_pet.py 你的视频.mp4 --state dance --out pets/hajimi_video
即可自动抽帧、智能抠除纯白/绿幕背景，生成丝滑连贯的精灵图动作轨道！
"""

import argparse
import json
import os
import numpy as np
from PIL import Image
import imageio.v3 as iio

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.hajimi_cutout import _smart_remove_white_bg


def remove_green_or_white(frame_rgb: np.ndarray) -> Image.Image:
    # 检测四角判断是绿幕还是白底
    corners = np.vstack([
        frame_rgb[0:5, 0:5].reshape(-1, 3),
        frame_rgb[0:5, -5:].reshape(-1, 3),
    ])
    mean_c = corners.mean(axis=0)
    if mean_c[1] > mean_c[0] + 45 and mean_c[1] > mean_c[2] + 45:
        # 绿幕色度抠图 (Chroma Key)
        r = frame_rgb[:, :, 0].astype(np.float32)
        g = frame_rgb[:, :, 1].astype(np.float32)
        b = frame_rgb[:, :, 2].astype(np.float32)
        greenness = g - np.maximum(r, b)
        alpha = np.clip(255.0 - (greenness - 25.0) * 4.2, 0.0, 255.0)
        # 抑制边缘溢绿
        g_clean = np.minimum(g, np.maximum(r, b) + 12.0)
        rgba = np.dstack([r, g_clean, b, alpha]).astype(np.uint8)
        return Image.fromarray(rgba, "RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    return _smart_remove_white_bg(frame_rgb).resize((256, 256), Image.Resampling.LANCZOS)


def convert_video(video_path: str, out_dir: str, state_name: str = "idle", max_frames: int = 24, stride: int = 2):
    os.makedirs(out_dir, exist_ok=True)
    raw_frames = iio.imread(video_path)
    picked = raw_frames[::stride][:max_frames]
    processed = [remove_green_or_white(f[:, :, :3]) for f in picked]
    if not processed:
        raise RuntimeError("未能从视频中读取到有效帧")

    fw, fh = processed[0].size
    sheet = Image.new("RGBA", (fw * len(processed), fh), (0, 0, 0, 0))
    for idx, im in enumerate(processed):
        sheet.paste(im, (idx * fw, 0))

    sheet_name = f"{state_name}_sheet.png"
    sheet.save(os.path.join(out_dir, sheet_name), "PNG")

    manifest_path = os.path.join(out_dir, "pet.json")
    manifest = {
        "schemaVersion": 1,
        "id": os.path.basename(out_dir),
        "name": "哈基米 (视频动作版)",
        "mode": "spritesheet",
        "sprite": {"file": sheet_name, "frameWidth": fw, "frameHeight": fh},
        "animations": {
            state_name: {"row": 0, "frames": len(processed), "fps": 15, "loop": True},
            "idle": {"row": 0, "frames": len(processed), "fps": 15, "loop": True},
        },
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"转换完成！共导出 {len(processed)} 帧透明动画 -> {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="将白底/绿幕视频一键转换为桌宠连贯序列帧皮肤包")
    parser.add_argument("video", help="输入 mp4 或 gif 路径")
    parser.add_argument("--state", default="idle", help="动作状态名 (默认 idle)")
    parser.add_argument("--out", default="pets/hajimi_video", help="输出皮肤目录")
    parser.add_argument("--stride", type=int, default=2, help="抽帧间隔 (默认每2帧取1帧)")
    parser.add_argument("--max-frames", type=int, default=24, help="最大提取帧数")
    args = parser.parse_args()
    convert_video(args.video, args.out, args.state, args.max_frames, args.stride)
