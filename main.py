# -*- coding: utf-8 -*-
from __future__ import annotations

"""
✦ 哈基米桌宠 (My-DSH-Pet) 主程序入口 ✦
- 融合即梦图生视频真动作序列帧 + 动态放大协调少女变身形态 + 清脆非人机短音效 + 模型下拉选择；
- 单实例守护：重复双击启动图标会唤醒桌面上的哈基米打招呼，绝不重开多只；
- 自动拉起本地 UDP(17891) / HTTP(17890) AI 状态桥接服务。
"""

import argparse
import json
import os
import socket
import sys
import urllib.request

def _app_root() -> str:
    """源码运行用 __file__；PyInstaller 冻结后用 exe 所在目录（pets/assets 放在旁边）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


ROOT_DIR = _app_root()
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

CONFIG_PATH = os.path.join(ROOT_DIR, "config.json")
PETS_DIR = os.path.join(ROOT_DIR, "pets")
SFX_DIR = os.path.join(ROOT_DIR, "assets", "sfx")


DEFAULT_CONFIG = {
    "current_pet": "hajimi_chibi",
    "pet_size": 185,
    "roam_enabled": True,
    "gravity_enabled": True,
    "bounce_enabled": False,
    "life_stream_enabled": True,
    "mutter_enabled": False,
    "personality": "soft_clingy",
    "tts_enabled": True,
    "api_base": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg: dict):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Config] Failed to save config: {e}")


def is_already_running() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:17890/health", timeout=0.35) as resp:
            if resp.status == 200:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                msg = json.dumps(
                    {
                        "state": "happy",
                        "text": "喵呜✦ 我已经在桌面上陪着你啦！看右下角哦~",
                        "speak": True,
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                sock.sendto(msg, ("127.0.0.1", 17891))
                sock.close()
                return True
    except Exception:
        return False
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="检查配置与皮肤包状态")
    args = parser.parse_args()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication
    from core.pet_pack import discover_pet_packs

    # 高分屏：按真实缩放比例(125%/150%)渲染，不取整，画面更清晰
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    from services.agent_bridge import AgentBridgeServer, AntigravityHookManager
    from services.llm_chat import LLMChatService
    from services.tts_speaker import CuteSFXPlayer
    from ui.pet_window import DesktopPetWindow

    if args.check:
        app = QApplication(sys.argv)
        packs = discover_pet_packs(PETS_DIR)
        print(f"[Check] Loaded packs: {list(packs.keys())}")
        for k, pk in packs.items():
            print(f"  - {k}: tracks={list(pk._track_cfg.keys())}, front={pk.front_pix.width()}x{pk.front_pix.height()}")
        return

    if is_already_running():
        print("[Info] 哈基米桌宠已在运行中，已发送唤醒通知。")
        return

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    cfg = load_config()
    save_config(cfg)

    packs = discover_pet_packs(PETS_DIR)
    if not packs:
        raise RuntimeError(f"未能在 {PETS_DIR} 找到任何可用皮肤包！")

    sfx = CuteSFXPlayer(cfg, SFX_DIR)
    llm = LLMChatService(cfg)
    bridge = AgentBridgeServer()
    hook_mgr = AntigravityHookManager(ROOT_DIR)

    win = DesktopPetWindow(
        packs=packs,
        config=cfg,
        on_config_change=save_config,
        on_user_chat=llm.ask_async,
        on_sfx=sfx.play_cue,
        hook_manager=hook_mgr,
    )

    llm.reply_ready.connect(win.on_llm_reply)
    bridge.event_received.connect(win.apply_external_event)
    bridge.start()

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
