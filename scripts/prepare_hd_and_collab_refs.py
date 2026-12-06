# -*- coding: utf-8 -*-
from __future__ import annotations

"""
1. 提取并超清锐化 Q 版哈基米初始立绘 (front_uhd.png, 680x680)，消除原小图放大模糊；
2. 从用户新上传的 5 张 AI 娘三视图中精准抠出正面立绘：
   - DeepSeek 蓝鲸女仆娘 (whale_maid)
   - DeepSeek 暗黑虎鲸女仆娘 (orca_maid)
   - DeepSeek IV 礼帽蓝鲸大小姐 (whale_iv)
   - ChatGPT 降智流口水棉袄白龙娘 (dragon_drool)
   - ChatGPT 满血高贵白礼服白龙娘 (dragon_noble)
3. 合成高清纯白底首帧参考图（单人高占比 1080x1080 + 双人/三人同框 1280x960 / 1440x960），
   供即梦生成绝不串色崩脸的联动视频！
"""

import os
import shutil
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

import sys
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
from core.hajimi_cutout import _find_three_columns, _smart_remove_white_bg

BRAIN_DIR = r"C:\Users\Administrator\.gemini\antigravity\brain\6635d182-2784-46e1-80af-a3aa51a77099"
UPLOAD_SRC = os.path.join(BRAIN_DIR, ".user_uploaded")
SCRATCH_REFS = os.path.join(BRAIN_DIR, "scratch", "collab_refs")
BROWSER_UPLOADS = os.path.join(BRAIN_DIR, "browser_sandbox", "uploads")
CHIBI_DIR = os.path.join(ROOT_DIR, "pets", "hajimi_chibi")
FRIENDS_DIR = os.path.join(ROOT_DIR, "assets", "ai_friends")


def enhance_anime_rgba(im: Image.Image, target_h: int) -> Image.Image:
    """二次元插画超采样清晰化：Lanczos 放大 + 色彩微提亮 + 双重精细边缘锐化（不产生白边噪点）。"""
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 15)
    if len(xs) > 0:
        im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    scale = target_h / float(im.height)
    tw = max(1, int(round(im.width * scale)))
    upscaled = im.resize((tw, target_h), Image.Resampling.LANCZOS)

    # 分离 RGB 与 Alpha 独立锐化，防止透明边缘产生黑/白毛刺
    r, g, b, a = upscaled.split()
    rgb = Image.merge("RGB", (r, g, b))
    rgb = ImageEnhance.Contrast(rgb).enhance(1.04)
    rgb = ImageEnhance.Color(rgb).enhance(1.05)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.15, percent=135, threshold=3))
    a_sharp = a.filter(ImageFilter.UnsharpMask(radius=0.8, percent=90, threshold=4))
    r2, g2, b2 = rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a_sharp))


def extract_front_cutout(jpg_path: str, target_h: int = 760) -> Image.Image:
    raw = Image.open(jpg_path).convert("RGB")
    arr = np.array(raw)
    (f0, f1), _s, _b = _find_three_columns(arr)
    # 先在 640x640 高分辨率画布上做精细无损抠图
    cut = _smart_remove_white_bg(arr[:, f0:f1, :], canvas_size=(640, 640))
    return enhance_anime_rgba(cut, target_h=target_h)


def make_white_stage(chars: list[Image.Image], canvas_size: tuple[int, int], gap: int = 26, bottom_margin: int = 68) -> Image.Image:
    cw, ch = canvas_size
    stage = Image.new("RGB", (cw, ch), (255, 255, 255))
    total_w = sum(c.width for c in chars) + gap * (len(chars) - 1)
    # 若总宽度超出安全区，等比微缩使两侧留足 8% 白边供挥手摇尾巴动作不裁切
    max_allowed_w = int(cw * 0.84)
    if total_w > max_allowed_w:
        shrink = max_allowed_w / float(total_w)
        chars = [
            c.resize((int(c.width * shrink), int(c.height * shrink)), Image.Resampling.LANCZOS)
            for c in chars
        ]
        total_w = sum(c.width for c in chars) + int(gap * shrink) * (len(chars) - 1)
        gap = int(gap * shrink)

    cur_x = (cw - total_w) // 2
    foot_y = ch - bottom_margin
    for c in chars:
        py = foot_y - c.height
        stage.paste(c, (cur_x, py), c)
        cur_x += c.width + gap
    return stage


def main():
    os.makedirs(SCRATCH_REFS, exist_ok=True)
    os.makedirs(BROWSER_UPLOADS, exist_ok=True)
    os.makedirs(FRIENDS_DIR, exist_ok=True)

    q_src = os.path.join(UPLOAD_SRC, "media_1796310110852_1c7bf4f5.jpg")
    hajimi_uhd = extract_front_cutout(q_src, target_h=660)

    # 保存 680x680 超清初始待机立绘 front_uhd.png 到皮肤目录！
    uhd_canvas = Image.new("RGBA", (680, 680), (0, 0, 0, 0))
    uhd_canvas.paste(
        hajimi_uhd,
        ((680 - hajimi_uhd.width) // 2, 670 - hajimi_uhd.height),
        hajimi_uhd,
    )
    uhd_canvas.save(os.path.join(CHIBI_DIR, "front_uhd.png"), "PNG")
    # 同时覆盖 front.png 为超清版本，让初始画质直接拉满！
    uhd_canvas.save(os.path.join(CHIBI_DIR, "front.png"), "PNG")

    # 同样超清化 side_left.png 和 back.png
    raw_q = np.array(Image.open(q_src).convert("RGB"))
    _f, (s0, s1), (b0, b1) = _find_three_columns(raw_q)
    for out_fn, col_slice in [("side_left.png", raw_q[:, s0:s1, :]), ("back.png", raw_q[:, b0:b1, :])]:
        c_im = enhance_anime_rgba(_smart_remove_white_bg(col_slice, canvas_size=(640, 640)), target_h=660)
        canv = Image.new("RGBA", (680, 680), (0, 0, 0, 0))
        canv.paste(c_im, ((680 - c_im.width) // 2, 670 - c_im.height), c_im)
        canv.save(os.path.join(CHIBI_DIR, out_fn), "PNG")

    # 1. 单人高占比高清首帧 (1080x1080，人物高 850px，留出头顶与脚下扑腾空间)
    hajimi_850 = enhance_anime_rgba(hajimi_uhd, target_h=840)
    solo_stage = make_white_stage([hajimi_850], (1080, 1080), bottom_margin=115)
    solo_stage.save(os.path.join(SCRATCH_REFS, "ref_solo_q.png"), "PNG")

    # 2. 协调微缩版修长少女哈基米首帧 (1080x1350 竖构图，画质极高！)
    tall_png = os.path.join(CHIBI_DIR, "tall_proportional.png")
    tall_im = enhance_anime_rgba(Image.open(tall_png).convert("RGBA"), target_h=1120)
    tall_stage = make_white_stage([tall_im], (1080, 1350), bottom_margin=95)
    tall_stage.save(os.path.join(SCRATCH_REFS, "ref_tall_solo.png"), "PNG")

    # 3. 提取 5 位 AI 娘闺蜜的超清正面立绘
    friends_map = {
        "whale_maid": "media_1796363981954_99de7e82.jpg",   # 蓝鲸女仆娘
        "orca_maid": "media_1796363994467_38cb83e3.jpg",    # R1 暗黑虎鲸女仆娘
        "dragon_drool": "media_1796364004393_9ee8b61a.jpg", # 降智流口水棉袄白龙娘
        "dragon_noble": "media_1796364007665_e4f26877.jpg", # 满血高贵白礼服白龙娘
        "whale_iv": "media_1796364013815_e10752f3.jpg",     # IV 礼帽哥特蓝鲸娘
    }
    friend_imgs = {}
    for fid, fname in friends_map.items():
        fp = os.path.join(UPLOAD_SRC, fname)
        shutil.copy2(fp, os.path.join(FRIENDS_DIR, f"{fid}_sheet.jpg"))
        cut = extract_front_cutout(fp, target_h=720)
        cut.save(os.path.join(FRIENDS_DIR, f"{fid}_front.png"), "PNG")
        friend_imgs[fid] = cut

    hajimi_720 = enhance_anime_rgba(hajimi_uhd, target_h=720)

    # 合成 4 张超清同框首帧参考图！
    # Collab 1: 哈基米(左) × 蓝鲸女仆娘(右) — 贴贴蹭脸
    c1 = make_white_stage([hajimi_720, friend_imgs["whale_maid"]], (1280, 960), gap=14, bottom_margin=95)
    c1.save(os.path.join(SCRATCH_REFS, "ref_collab_whale.png"), "PNG")

    # Collab 2: 暗黑虎鲸娘(左) + 哈基米(中) + 礼帽IV蓝鲸娘(右) — 三小只排排站打节拍
    hajimi_650 = enhance_anime_rgba(hajimi_uhd, target_h=650)
    orca_650 = enhance_anime_rgba(friend_imgs["orca_maid"], target_h=650)
    wiv_665 = enhance_anime_rgba(friend_imgs["whale_iv"], target_h=665)
    c2 = make_white_stage([orca_650, hajimi_650, wiv_665], (1440, 960), gap=12, bottom_margin=95)
    c2.save(os.path.join(SCRATCH_REFS, "ref_collab_trio.png"), "PNG")

    # Collab 3: 哈基米(左) × 降智流口水棉袄白龙娘(右) — 爆笑戳脸擦口水
    c3 = make_white_stage([hajimi_720, friend_imgs["dragon_drool"]], (1280, 960), gap=18, bottom_margin=95)
    c3.save(os.path.join(SCRATCH_REFS, "ref_collab_drool.png"), "PNG")

    # Collab 4: 哈基米(左) × 满血高贵白龙大小姐(右) — 温柔扇翼摸猫耳贴贴
    dragon_noble_750 = enhance_anime_rgba(friend_imgs["dragon_noble"], target_h=755)
    c4 = make_white_stage([hajimi_720, dragon_noble_750], (1280, 960), gap=14, bottom_margin=95)
    c4.save(os.path.join(SCRATCH_REFS, "ref_collab_noble.png"), "PNG")

    # 同步拷贝进 browser_sandbox/uploads
    for fn in os.listdir(SCRATCH_REFS):
        if fn.endswith(".png"):
            shutil.copy2(os.path.join(SCRATCH_REFS, fn), os.path.join(BROWSER_UPLOADS, fn))

    # 生成一张合集预览图方便检查所有同框抠图质量
    preview = Image.new("RGB", (640 * 2, 480 * 2), (242, 242, 248))
    for idx, im_stage in enumerate([c1, c2, c3, c4]):
        thumb = im_stage.resize((640, 480), Image.Resampling.LANCZOS)
        preview.paste(thumb, ((idx % 2) * 640, (idx // 2) * 480))
    preview.save(os.path.join(SCRATCH_REFS, "collab_stage_preview.jpg"), quality=90)
    print("Prepared all UHD assets and 6 Jimeng reference images successfully!")


if __name__ == "__main__":
    main()
