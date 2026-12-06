# -*- coding: utf-8 -*-
from __future__ import annotations

"""
哈基米三视图（正面 / 侧面 / 背面）智能自动切分与边缘去白边抠图器。
支持 Q版二头身三视图 与 等身立绘三视图：
1. 利用纵向投影波谷精准切分出 Front（正面）、Side（朝左侧面）、Back（背面）三张全身图；
2. 外部边缘泛洪 + 底部浅色地面阴影剥离 + 闭合背景孔洞识别（完整保护白裙子、白袖口和白色堆堆袜！）；
3. 边缘 1~2px 柔和抗锯齿与去白边（Halo Decontamination），在深色壁纸上也干净清透。
"""

from collections import deque
import json
import os
import shutil
from typing import Dict, Optional, Tuple
import numpy as np
from PIL import Image, ImageFilter


def _find_three_columns(rgb: np.ndarray) -> Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int]]:
    h, w, _ = rgb.shape
    max_c = rgb.max(axis=2).astype(np.int16)
    min_c = rgb.min(axis=2).astype(np.int16)
    chroma = max_c - min_c
    fg_mask = (min_c < 242) | (chroma > 14)
    col_counts = fg_mask.sum(axis=0)

    s1_l, s1_r = int(w * 0.31), int(w * 0.44)
    split1 = s1_l + int(np.argmin(col_counts[s1_l:s1_r]))

    s2_l, s2_r = int(w * 0.57), int(w * 0.69)
    split2 = s2_l + int(np.argmin(col_counts[s2_l:s2_r]))

    return (0, split1), (split1, split2), (split2, w)


def _smart_remove_white_bg(sub_rgb: np.ndarray, canvas_size: Tuple[int, int] = (340, 360)) -> Image.Image:
    h, w, _ = sub_rgb.shape
    r = sub_rgb[:, :, 0].astype(np.int16)
    g = sub_rgb[:, :, 1].astype(np.int16)
    b = sub_rgb[:, :, 2].astype(np.int16)
    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    chroma = max_c - min_c
    lum = (r * 299 + g * 587 + b * 114) // 1000

    # 1. 四周边界向内泛洪：主区域只走纯白背景；最底部 9% 额外允许穿过浅淡紫灰地面阴影 (#E0E0F8)
    walkable = (min_c >= 242) & (chroma <= 14)
    bottom_band = np.zeros((h, w), dtype=bool)
    bottom_band[int(h * 0.90):, :] = True
    ground_shadow_walkable = bottom_band & (lum >= 214) & (min_c >= 205) & (chroma <= 32)
    walkable = walkable | ground_shadow_walkable

    bg = np.zeros((h, w), dtype=bool)
    q: deque[Tuple[int, int]] = deque()

    for x in range(w):
        if walkable[0, x]:
            bg[0, x] = True
            q.append((0, x))
        if walkable[h - 1, x] and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if walkable[y, 0] and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if walkable[y, w - 1] and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and walkable[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    # 2. 清理发丝、手臂、飘带与双腿之间闭合的纯白背景孔洞（保护深色线稿内的白色衣物细节）
    pure_hole_cand = (~bg) & ((min_c >= 250) & (chroma <= 7) | ground_shadow_walkable)
    visited = np.zeros((h, w), dtype=bool)
    strong_border_pixel = (lum < 178) | (chroma > 30)

    ys, xs = np.where(pure_hole_cand)
    for sy, sx in zip(ys, xs):
        if visited[sy, sx]:
            continue
        comp = []
        border_total = 0
        border_strong = 0
        cq: deque[Tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        while cq:
            cy, cx = cq.popleft()
            comp.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w:
                    if pure_hole_cand[ny, nx]:
                        if not visited[ny, nx]:
                            visited[ny, nx] = True
                            cq.append((ny, nx))
                    elif not bg[ny, nx]:
                        border_total += 1
                        if strong_border_pixel[ny, nx]:
                            border_strong += 1
        if len(comp) >= 55 and border_total > 0 and (border_strong / float(border_total)) >= 0.60:
            for py, px in comp:
                bg[py, px] = True

    # 3. 边缘 1~2px 柔和抗锯齿与去白边（Halo Decontamination）
    alpha = np.where(bg, 0, 255).astype(np.float32)

    bg_dilated = bg.copy()
    bg_dilated[1:, :] |= bg[:-1, :]
    bg_dilated[:-1, :] |= bg[1:, :]
    bg_dilated[:, 1:] |= bg[:, :-1]
    bg_dilated[:, :-1] |= bg[:, 1:]
    edge_ring = bg_dilated & (~bg)

    whitish_edge = edge_ring & (min_c > 202) & (chroma < 28)
    fade = np.clip((252.0 - lum.astype(np.float32)) / 48.0, 0.08, 1.0)
    alpha = np.where(whitish_edge, alpha * fade, alpha)

    alpha_img = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8), mode="L")
    blurred_alpha = alpha_img.filter(ImageFilter.GaussianBlur(radius=0.65))
    blur_arr = np.array(blurred_alpha, dtype=np.float32)
    final_alpha = np.where(bg, 0.0, np.where(edge_ring, blur_arr, alpha))

    out_rgb = sub_rgb.astype(np.float32).copy()
    decontam_mask = edge_ring & (final_alpha > 5) & (final_alpha < 245)
    a_norm = np.clip(final_alpha / 255.0, 0.25, 1.0)[:, :, None]
    cleaned_rgb = np.clip((out_rgb - (1.0 - a_norm) * 255.0) / a_norm, 0.0, 255.0)
    out_rgb = np.where(decontam_mask[:, :, None], cleaned_rgb, out_rgb)

    rgba = np.dstack([out_rgb.astype(np.uint8), np.clip(final_alpha, 0, 255).astype(np.uint8)])

    # 4. 紧密裁剪并底部水平线对齐放入统一高清画布
    fg_y, fg_x = np.where(rgba[:, :, 3] > 12)
    if len(fg_x) == 0:
        return Image.fromarray(rgba, "RGBA")

    pad = 10
    x0, x1 = max(0, int(fg_x.min()) - pad), min(w, int(fg_x.max()) + pad + 1)
    y0, y1 = max(0, int(fg_y.min()) - pad), min(h, int(fg_y.max()) + pad + 1)
    cropped = Image.fromarray(rgba[y0:y1, x0:x1], "RGBA")

    cw, ch = canvas_size
    max_h = ch - 18
    max_w = cw - 18
    scale = min(max_h / float(cropped.height), max_w / float(cropped.width))
    target_w = max(1, int(round(cropped.width * scale)))
    target_h = max(1, int(round(cropped.height * scale)))
    resized = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    paste_x = (cw - target_w) // 2
    paste_y = ch - 10 - target_h
    canvas.paste(resized, (paste_x, paste_y), resized)
    return canvas


DEFAULT_HAJIMI_DIALOGUES = {
    "greet": [
        "喵呜✦ 小只Q版哈基米跳到你桌面上啦！今天要给我做什么好吃的『饭』呀？",
        "左眼看代码，右眼看你~ 双击我可以聊天，别乱拎我头顶呆毛哦喵！",
        "星芒充能完毕✦ 本天才小猫娘随时待命喵~",
    ],
    "pat": [
        "呼噜噜… 摸头手法不错嘛，勉强奖励你蹭一下手心喵~ 💕",
        "耳、耳朵根不能乱挠啦！变成软乎乎一团了喵… ✨",
        "再多摸两下，今天写代码和写文章给你开双倍智商buff哦✦",
        "喵嘿嘿~ 最喜欢待在你桌面右下角啦！",
    ],
    "drag": [
        "喵哇——？！别拎我后颈皮，小短腿都悬空啦！",
        "哈——？！放本天才下来！大猫尾巴都要甩成螺旋桨了喵！",
        "飞、飞起来了✦ 要带我去屏幕那边巡逻吗？",
    ],
    "shake_angry": [
        "哈——！！！💢 别晃啦别晃啦！异色瞳都要摇成蚊香眼了喵！",
        "哈气警告！！再摇我就要抱住你鼠标指针咬一口了喵💢！",
        "救命啊——今天不是哈基米疯了，是主人疯了喵！！💢",
    ],
    "idle_random": [
        "盯屏幕太久啦，快眨眨眼喝口水，不然小哈基米要替你合上电脑了喵~",
        "（晃晃蓬松蓝紫大尾巴）今天有没有什么好玩的脑洞喂给我呀✦",
        "双击我就能直接聊天，右键还能点播动作或者调大小喵！",
        "哈……（伸个圆滚滚的猫猫懒腰）双丸子头上的四芒星今天也在闪闪发光呢✦",
    ],
    "sleep": [
        "呼噜… 蜷起大尾巴稍微眯一小会儿… 有事叫我喵 Zzz",
        "梦里全是香喷喷的小鱼干和满分的Prompt… 喵呜 Zzz",
    ],
}

DEFAULT_HAJIMI_PERSONA = (
    "你是桌面上的拟人化AI猫娘『哈基米』（原型是Google Gemini二创猫娘形象：蓝紫渐变双丸子长发、头顶呆毛与猫耳、"
    "左粉红右琥珀金异色瞳、四芒星发饰与蓬松大尾巴，现在是超可爱的二头身Q版小豆丁形态）。\n"
    "你的性格特点：\n"
    "1. 【黏人学霸小猫模式（默认）】：极度聪明机灵、文笔细腻温柔、很黏主人，喜欢被摸头和夸奖，管主人的提问和设定叫『做饭/喂猫』；\n"
    "2. 【傲娇哈气模式（被调侃/吐槽/催促时）】：会轻微炸毛飞机耳，嘴硬傲娇地『哈——？！』一声互怼两句，但马上又心软帮主人解决问题；\n"
    "3. 说话简短灵动（控制在55字以内，方便气泡展示和语音朗读），自然穿插一点猫咪小动作描写或『喵~』『哈…』等口癖，不要长篇说教。"
)


def build_hajimi_pack(
    source_jpg: str,
    pack_dir: str,
    pack_id: str = "hajimi_chibi",
    pack_name: str = "哈基米 (Q版小豆丁)",
    display_size: int = 170,
    voice_pitch: str = "+10Hz",
    canvas_size: Tuple[int, int] = (340, 340),
    custom_dialogues: Optional[dict] = None,
) -> Dict[str, str]:
    os.makedirs(pack_dir, exist_ok=True)
    backup_path = os.path.join(pack_dir, "reference_three_view.jpg")
    if os.path.abspath(source_jpg) != os.path.abspath(backup_path) and os.path.exists(source_jpg):
        shutil.copy2(source_jpg, backup_path)

    src_file = backup_path if os.path.exists(backup_path) else source_jpg
    img = Image.open(src_file).convert("RGB")
    arr = np.array(img)

    (f0, f1), (s0, s1), (b0, b1) = _find_three_columns(arr)
    front_img = _smart_remove_white_bg(arr[:, f0:f1, :], canvas_size=canvas_size)
    side_img = _smart_remove_white_bg(arr[:, s0:s1, :], canvas_size=canvas_size)
    back_img = _smart_remove_white_bg(arr[:, b0:b1, :], canvas_size=canvas_size)

    front_path = os.path.join(pack_dir, "front.png")
    side_path = os.path.join(pack_dir, "side_left.png")
    back_path = os.path.join(pack_dir, "back.png")

    front_img.save(front_path, "PNG")
    side_img.save(side_path, "PNG")
    back_img.save(back_path, "PNG")

    manifest = {
        "schemaVersion": 2,
        "id": pack_id,
        "name": pack_name,
        "mode": "live_puppet",
        "author": "Custom 3-View Pack",
        "description": f"蓝紫星芒异色瞳猫娘『{pack_name}』——平时黏人学霸，摇晃或报错会傲娇哈气炸毛！",
        "voice": "zh-CN-XiaoyiNeural",
        "voiceRate": "+8%",
        "voicePitch": voice_pitch,
        "displaySize": display_size,
        "views": {
            "front": "front.png",
            "side_left": "side_left.png",
            "back": "back.png",
        },
        "persona": DEFAULT_HAJIMI_PERSONA,
        "dialogues": custom_dialogues or DEFAULT_HAJIMI_DIALOGUES,
    }

    with open(os.path.join(pack_dir, "pet.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return {
        "front": front_path,
        "side_left": side_path,
        "back": back_path,
    }
