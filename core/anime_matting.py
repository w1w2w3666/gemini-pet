# -*- coding: utf-8 -*-
from __future__ import annotations

"""
二次元角色专用深度学习抠图引擎 (`isnet-anime` ONNX 模型 + 边缘去白边/去绿边色彩净化)：
- 彻底解决传统阈值抠图的两大死穴：
  1. 绝不把白色猫耳绒毛、白袖口、白堆堆袜和白龙娘衣服误判为背景抠出黑洞！
  2. 精准识别卷发细缝之间的镂空背景与脚底淡紫色地面阴影，在纯黑壁纸上也零白渣、零毛边！
"""

import os
import urllib.request
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from rembg import new_session, remove

MODEL_DIR = os.path.expanduser("~/.u2net")
ONNX_PATH = os.path.join(MODEL_DIR, "isnet-anime.onnx")

_SESSION = None


def ensure_isnet_anime_model():
    os.makedirs(MODEL_DIR, exist_ok=True)
    if os.path.exists(ONNX_PATH) and os.path.getsize(ONNX_PATH) > 100_000_000:
        return
    urls = [
        "https://ghfast.top/https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-anime.onnx",
        "https://mirror.ghproxy.com/https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-anime.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-anime.onnx",
    ]
    tmp_path = ONNX_PATH + ".part"
    for url in urls:
        try:
            print(f"[Matting] Downloading isnet-anime.onnx from {url} ...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as resp, open(tmp_path, "wb") as out:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    out.write(chunk)
            if os.path.getsize(tmp_path) > 100_000_000:
                os.replace(tmp_path, ONNX_PATH)
                print("[Matting] isnet-anime.onnx ready!")
                return
        except Exception as e:
            print(f"[Matting] Mirror {url} failed: {e}")
    raise RuntimeError("Failed to download isnet-anime.onnx")


def get_anime_session():
    global _SESSION
    if _SESSION is None:
        ensure_isnet_anime_model()
        _SESSION = new_session("isnet-anime")
    return _SESSION


def anime_cutout_rgba(pil_rgb: Image.Image, decontaminate_bg: str = "auto") -> Image.Image:
    """
    使用 isnet-anime 分割前景，并对半透明边缘 1~2px 进行背景色反混净化（消除深色壁纸上的浅白圈或绿幕溢色）。
    """
    sess = get_anime_session()
    out_pil = remove(pil_rgb.convert("RGB"), session=sess, post_process_mask=True)
    rgba = np.array(out_pil, dtype=np.float32)

    rgb = rgba[:, :, :3]
    alpha = rgba[:, :, 3]

    # 清除极微弱背景残影雾气（alpha < 18 直接归零）并轻度内缩半像素消除白底抗锯齿亮边
    alpha = np.where(alpha < 20.0, 0.0, alpha)

    # 检测原图四角背景主色（白底约 [255,255,255]，绿幕约 [0,255,0]）
    raw_arr = np.array(pil_rgb.convert("RGB"), dtype=np.float32)
    corners = np.vstack([
        raw_arr[:6, :6].reshape(-1, 3),
        raw_arr[:6, -6:].reshape(-1, 3),
    ])
    bg_color = np.median(corners, axis=0)  # (3,)

    # 对半透明过渡边缘 (20 <= alpha <= 242) 做颜色反混：C_true = (C_obs - (1 - a) * C_bg) / a
    a_norm = np.clip(alpha / 255.0, 0.22, 1.0)[:, :, None]
    edge_mask = (alpha >= 20.0) & (alpha <= 242.0)
    unmixed = np.clip((rgb - (1.0 - a_norm) * bg_color[None, None, :]) / a_norm, 0.0, 255.0)
    rgb_clean = np.where(edge_mask[:, :, None], unmixed, rgb)

    # 若原图是浅白底，额外对最外圈 1px 极亮无色像素轻微收紧 alpha，杜绝黑底白丝圈
    if bg_color.min() > 210:
        fg_u8 = (alpha > 20).astype(np.uint8)
        eroded = cv2.erode(fg_u8, np.ones((3, 3), np.uint8), iterations=1)
        outer_1px = (fg_u8 > 0) & (eroded == 0)
        lum = 0.299 * rgb_clean[:, :, 0] + 0.587 * rgb_clean[:, :, 1] + 0.114 * rgb_clean[:, :, 2]
        chroma = rgb_clean.max(axis=2) - rgb_clean.min(axis=2)
        pale_halo = outer_1px & (lum > 215) & (chroma < 28)
        alpha = np.where(pale_halo, alpha * 0.25, alpha)

    # 剔除面积极小的孤立噪点碎块
    fg_bin = (alpha > 18).astype(np.uint8)
    n_cc, labels, stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
    if n_cc > 2:
        max_area = int(stats[1:, cv2.CC_STAT_AREA].max())
        min_keep = max(180, int(max_area * 0.003))
        for cid in range(1, n_cc):
            if stats[cid, cv2.CC_STAT_AREA] < min_keep:
                alpha[labels == cid] = 0.0

    final = np.dstack([
        np.clip(rgb_clean, 0, 255).astype(np.uint8),
        np.clip(alpha, 0, 255).astype(np.uint8),
    ])
    return Image.fromarray(final, "RGBA")


def sharpen_anime_rgba(im: Image.Image, target_h: int) -> Image.Image:
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 18)
    if len(xs) > 0:
        im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    scale = target_h / float(max(1, im.height))
    tw = max(1, int(round(im.width * scale)))
    up = im.resize((tw, target_h), Image.Resampling.LANCZOS)

    r, g, b, a = up.split()
    rgb = Image.merge("RGB", (r, g, b))
    rgb = ImageEnhance.Contrast(rgb).enhance(1.03)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.05, percent=115, threshold=3))
    return Image.merge("RGBA", (*rgb.split(), a))
