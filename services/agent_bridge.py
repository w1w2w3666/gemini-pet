# -*- coding: utf-8 -*-
from __future__ import annotations

"""
AI 助手状态桥接层（对标 dsh-pet 的 HarnessBridge）：
1. 本地超低延迟 UDP 监听 (127.0.0.1:17891) —— 供 Antigravity Hooks 毫秒级无感推送状态；
2. 本地标准 HTTP 接口 (127.0.0.1:17890) —— 供任意外部脚本、DSH 插件或浏览器通过 POST /state 控制桌宠；
3. HookManager —— 支持在桌宠右键菜单中一键开启/关闭全局 Antigravity 实时工作状态联动！
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import socket
import sys
import threading
from typing import Tuple
from PySide6.QtCore import QObject, Signal


UDP_PORT = 17891
HTTP_PORT = 17890


class AgentBridgeServer(QObject):
    event_received = Signal(str, str, bool)  # (state, bubble_text, speak)

    def __init__(self):
        super().__init__()
        self._running = True

    def start(self):
        threading.Thread(target=self._udp_loop, daemon=True).start()
        threading.Thread(target=self._http_loop, daemon=True).start()

    def _dispatch(self, payload: dict):
        state = str(payload.get("state", "idle"))
        text = str(payload.get("text", ""))
        speak = bool(payload.get("speak", False))
        self.event_received.emit(state, text, speak)

    def _udp_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("127.0.0.1", UDP_PORT))
        except OSError:
            return
        while self._running:
            try:
                data, _addr = sock.recvfrom(8192)
                payload = json.loads(data.decode("utf-8", errors="ignore"))
                if isinstance(payload, dict):
                    self._dispatch(payload)
            except Exception:
                continue

    def _http_loop(self):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return  # 静默日志

            def do_GET(self):
                if self.path.startswith("/health"):
                    body = json.dumps({"ok": True, "pet": "hajimi"}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    payload = json.loads(raw.decode("utf-8", errors="ignore"))
                    if isinstance(payload, dict):
                        bridge._dispatch(payload)
                    resp = b'{"ok":true}'
                    self.send_response(200)
                except Exception:
                    resp = b'{"ok":false}'
                    self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(resp)

        try:
            httpd = HTTPServer(("127.0.0.1", HTTP_PORT), Handler)
            httpd.serve_forever()
        except OSError:
            pass


class AntigravityHookManager:
    """管理 ~/.gemini/config/hooks.json 中的 `hajimi-pet` 状态同步钩子（仅监听 PreInvocation/PostToolUse/Stop，绝不干预权限检查）。"""

    HOOK_KEY = "hajimi-pet"

    def __init__(self, project_root: str):
        self.project_root = project_root
        self.script_path = os.path.join(project_root, "scripts", "agy_hook_notify.py")
        self.global_hooks_path = os.path.expanduser("~/.gemini/config/hooks.json")

    def build_hook_entry(self) -> dict:
        py_exe = sys.executable.replace("\\", "/")
        script = self.script_path.replace("\\", "/")
        cmd = f'"{py_exe}" "{script}"'
        return {
            "enabled": True,
            "PreInvocation": [{"type": "command", "command": cmd, "timeout": 3}],
            "PostToolUse": [
                {
                    "matcher": "*",
                    "hooks": [{"type": "command", "command": cmd, "timeout": 3}],
                }
            ],
            "Stop": [{"type": "command", "command": cmd, "timeout": 3}],
        }

    def is_installed(self) -> bool:
        if not os.path.exists(self.global_hooks_path):
            return False
        try:
            with open(self.global_hooks_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            entry = data.get(self.HOOK_KEY)
            return isinstance(entry, dict) and entry.get("enabled", True)
        except Exception:
            return False

    def set_enabled(self, enable: bool) -> Tuple[bool, str]:
        try:
            os.makedirs(os.path.dirname(self.global_hooks_path), exist_ok=True)
            data = {}
            if os.path.exists(self.global_hooks_path):
                with open(self.global_hooks_path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        data = json.loads(content)

            if enable:
                data[self.HOOK_KEY] = self.build_hook_entry()
                msg = "🔗 已开启全局 Antigravity 联动！以后 AI 思考、改代码或完成时，哈基米都会实时同步动作喵✦"
            else:
                if self.HOOK_KEY in data:
                    data[self.HOOK_KEY]["enabled"] = False
                msg = "已暂停 Antigravity 状态联动，哈基米切换为纯日常陪伴模式喵~"

            with open(self.global_hooks_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True, msg
        except Exception as e:
            return False, f"配置联动钩子失败：{e}"
