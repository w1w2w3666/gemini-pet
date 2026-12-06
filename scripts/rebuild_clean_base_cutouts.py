# -*- coding: utf-8 -*-
from __future__ import annotations

"""
用 `isnet-anime` 重新精细抠取哈基米（正/侧/背 + 少女协调形态）与 5 位 AI 娘闺蜜，
并生成一张纯黑桌面背景 (#121218) 验收图，确保：
1. 头发缝隙 0 白渣；
2. 猫耳白绒毛、白袖口、白袜子、白龙衣服 100% 完整不破洞；
3. 脚底浅紫色椭圆形阴影彻底剥离干净！
"""

import os
import sys
import numpy as np
from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from core.anime_matting import anime_cutout_rgba, sharpen_anime_rgba
from core.hajimi_cutout import _find_three_columns

BRAIN_DIR = r"C:\Users\Administrator\.gemini\antigravity\brain\6635d182-2784-46e1-80af-a3aa51a77099"
UPLOAD_SRC = os.path.join(BRAIN_DIR, ".user_uploaded")
CHIBI_DIR = os.path.join(ROOT_DIR, "pets", "hajimi_chibi")
FRIENDS_DIR = os.path.join(ROOT_DIR, "assets", "ai_friends")
SCRATCH_REFS = os.path.join(BRAIN_DIR, "scratch", "collab_refs")
BROWSER_UPLOADS = os.path.join(BRAIN_DIR, "browser_sandbox", "uploads")


def fit_on_transparent_canvas(im: Image.Image, cw: int = 680, ch: int = 680, bottom_pad: int = 12) -> Image.Image:
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    px = (cw - im.width) // 2
    py = ch - bottom_pad - im.height
    canvas.paste(im, (px, py), im)
    return canvas


def main():
    os.makedirs(CHIBI_DIR, exist_ok=True)
    os.makedirs(FRIENDS_DIR, exist_ok=True)
    os.makedirs(SCRATCH_REFS, exist_ok=True)
    os.makedirs(BROWSER_UPLOADS, exist_ok=True)

    # 1. 重抠 Q 版哈基米三视图
    q_jpg = os.path.join(UPLOAD_SRC, "media_1796310110852_1c7bf4f5.jpg")
    q_arr = np.array(Image.open(q_jpg).convert("RGB"))
    (f0, f1), (s0, s1), (b0, b1) = _find_three_columns(q_arr)

    q_front = sharpen_anime_rgba(anime_cutout_rgba(Image.fromarray(q_arr[:, f0:f1, :])), target_h=650)
    q_side = sharpen_anime_rgba(anime_cutout_rgba(Image.fromarray(q_arr[:, s0:s1, :])), target_h=650)
    q_back = sharpen_anime_rgba(anime_cutout_rgba(Image.fromarray(q_arr[:, b0:b1, :])), target_h=650)

    for fn, im in [("front_uhd.png", q_front), ("front.png", q_front), ("side_left.png", q_side), ("back.png", q_back)]:
        fit_on_transparent_canvas(im, 680, 680).save(os.path.join(CHIBI_DIR, fn), "PNG")

    # 2. 重抠大版少女哈基米并做腰腿比例协调微缩
    t_jpg = os.path.join(UPLOAD_SRC, "media_1796308453094_f98b442b.jpg")
    t_arr = np.array(Image.open(t_jpg).convert("RGB"))
    (tf0, tf1), _, _ = _find_three_columns(t_arr)
    tall_raw = sharpen_anime_rgba(anime_cutout_rgba(Image.fromarray(t_arr[:, tf0:tf1, :])), target_h=900)
    tw, th = tall_raw.size
    sp_y = int(th * 0.46)
    nw = int(round(tw * 1.05))
    up_part = tall_raw.crop((0, 0, tw, sp_y)).resize((nw, sp_y), Image.Resampling.LANCZOS)
    lo_h = int(round((th - sp_y) * 0.83))
    lo_part = tall_raw.crop((0, sp_y, tw, th)).resize((nw, lo_h), Image.Resampling.LANCZOS)
    tall_prop = Image.new("RGBA", (nw, sp_y + lo_h), (0, 0, 0, 0))
    tall_prop.paste(up_part, (0, 0))
    tall_prop.paste(lo_part, (0, sp_y))
    tall_prop_680 = sharpen_anime_rgba(tall_prop, target_h=780)
    tall_prop_680.save(os.path.join(CHIBI_DIR, "tall_proportional.png"), "PNG")

    # 3. 重抠 5 位 AI 娘闺蜜
    friends_map = {
        "whale_maid": "media_1796363981954_99de7e82.jpg",
        "orca_maid": "media_1796363994467_38cb83e3.jpg",
        "dragon_drool": "media_1796364004393_9ee8b61a.jpg",
        "dragon_noble": "media_1796364007665_e4f26877.jpg",
        "whale_iv": "media_1796364013815_e10752f3.jpg",
    }
    friend_cuts = {}
    for fid, fn in friends_map.items():
        arr = np.array(Image.open(os.path.join(UPLOAD_SRC, fn)).convert("RGB"))
        (c0, c1), _, _ = _find_three_columns(arr)
        cut = sharpen_anime_rgba(anime_cutout_rgba(Image.fromarray(arr[:, c0:c1, :])), target_h=650)
        cut.save(os.path.join(FRIENDS_DIR, f"{fid}_front.png"), "PNG")
        friend_cuts[fid] = cut

    # 4. 在纯黑桌面背景 (#12121A) 上合成一张高清质检图！
    check_list = [q_front, q_side, friend_cuts["whale_maid"], friend_cuts["orca_maid"], friend_cuts["dragon_drool"], friend_cuts["dragon_noble"]]
    dark_bg = Image.new("RGBA", (360 * len(check_list), 420), (16, 16, 24, 255))
    for i, c in enumerate(check_list):
        thumb = sharpen_anime_rgba(c, target_h=380)
        dark_bg.alpha_composite(thumb, (i * 360 + (360 - thumb.width) // 2, 405 - thumb.height))
    check_out = os.path.join(BRAIN_DIR, "scratch", "dark_bg_cutout_verify.png")
    dark_bg.convert("RGB").save(check_out, "PNG")
    print("Saved dark-bg verification:", check_out)

    # 5. 准备供即梦 Seedream 5.5 垫图的干净参考图并放入 browser_sandbox/uploads
    for name, im in [
        ("hajimi_q_clean.png", q_front),
        ("hajimi_side_clean.png", q_side),
        ("hajimi_tall_clean.png", tall_prop_680),
        ("whale_maid_clean.png", friend_cuts["whale_maid"]),
        ("orca_maid_clean.png", friend_cuts["orca_maid"]),
        ("dragon_drool_clean.png", friend_cuts["dragon_drool"]),
        ("dragon_noble_clean.png", friend_cuts["dragon_noble"]),
    ]:
        stage = Image.new("RGB", (1024, 1024), (255, 255, 255))
        scaled = sharpen_anime_rgba(im, target_h=860)
        stage.paste(scaled, ((1024 - scaled.width) // 2, 960 - scaled.height), scaled)
        stage.save(os.path.join(SCRATCH_REFS, name), "PNG")
        stage.save(os.path.join(BROWSER_UPLOADS, name), "PNG")
    print("Staged clean reference sheets for Seedream 5.5 + Seedance 2.0!")


if __name__ == "__main__":
    main()
