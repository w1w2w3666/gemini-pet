# -*- coding: utf-8 -*-
from __future__ import annotations

"""
生成高清 Q 版哈基米专属 .ico 图标，并在 Windows 桌面创建无黑框『哈基米桌宠.lnk』快捷方式。
"""

import os
import sys
from PIL import Image
import win32com.client


def make_hajimi_ico(png_path: str, ico_path: str):
    os.makedirs(os.path.dirname(ico_path), exist_ok=True)
    img = Image.open(png_path).convert("RGBA")
    # 截取上半身大头萌照作为桌面大图标，辨识度更高更可爱！
    w, h = img.size
    crop_box = (int(w * 0.06), int(h * 0.01), int(w * 0.94), int(h * 0.89))
    head = img.crop(crop_box)
    side = max(head.width, head.height)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(head, ((side - head.width) // 2, (side - head.height) // 2), head)
    square = square.resize((256, 256), Image.Resampling.LANCZOS)
    square.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )


def create_shortcut():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    png_path = os.path.join(root_dir, "pets", "hajimi_chibi", "front.png")
    ico_path = os.path.join(root_dir, "assets", "hajimi.ico")
    make_hajimi_ico(png_path, ico_path)

    shell = win32com.client.Dispatch("WScript.Shell")
    desktop_dir = shell.SpecialFolders("Desktop")
    shortcut_path = os.path.join(desktop_dir, "哈基米桌宠.lnk")

    py_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(py_dir, "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable

    main_py = os.path.join(root_dir, "main.py")

    shortcut = shell.CreateShortCut(shortcut_path)
    shortcut.TargetPath = pythonw
    shortcut.Arguments = f'"{main_py}"'
    shortcut.WorkingDirectory = root_dir
    shortcut.IconLocation = f"{ico_path},0"
    shortcut.Description = "双击召唤 Q 版哈基米小桌宠 ✦"
    shortcut.save()
    print(f"Created shortcut: {shortcut_path}")


if __name__ == "__main__":
    create_shortcut()
