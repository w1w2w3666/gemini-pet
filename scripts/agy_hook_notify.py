# -*- coding: utf-8 -*-
from __future__ import annotations

"""
Antigravity 生命周期轻量状态推送钩子脚本：
通过本地无连接 UDP 数据报 (127.0.0.1:17891) 在 <1 毫秒内将当前 AI 工作进度发给哈基米桌宠，
即使桌宠未打开也绝不报错、绝不阻塞 Agent 执行！
"""

import json
import socket
import sys


TOOL_BUBBLES = {
    "write_file": ("working", "✍️ 正在奋笔疾书创建新文件喵✦"),
    "edit_file": ("working", "🛠️ 正在精细修改代码逻辑喵✦"),
    "read_file": ("working", "📖 正在认真翻阅项目文件喵~"),
    "run_command": ("working", "⚡ 刚刚在终端执行了一条命令喵！"),
    "search_web": ("thinking", "🌐 正在上网冲浪搜集情报喵✦"),
    "ask_question": ("waiting", "🙋‍♀️ 主人快看！有选择题等你拍板喵~"),
    "invoke_subagent": ("working", "🐾 派出分身小助手协同干活啦✦"),
}


def send_udp(state: str, text: str = "", speak: bool = False):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        payload = json.dumps(
            {"state": state, "text": text, "speak": speak}, ensure_ascii=False
        ).encode("utf-8")
        sock.sendto(payload, ("127.0.0.1", 17891))
        sock.close()
    except Exception:
        pass


def main():
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}

    event = data.get("hookEventName", "")

    if event == "PreInvocation":
        send_udp("thinking", "✦ AI 正在高速运转脑筋思考中…")
        sys.stdout.write("{}\n")
    elif event == "PostToolUse":
        err = data.get("error", "")
        tool_name = (data.get("toolCall") or {}).get("name", "")
        if err:
            send_udp("error", f"哈——？！💢 工具 {tool_name} 遇到报错啦喵！")
        else:
            st, msg = TOOL_BUBBLES.get(tool_name, ("working", f"🐾 正在调用 {tool_name} 干活喵✦"))
            send_udp(st, msg)
        sys.stdout.write("{}\n")
    elif event == "Stop":
        reason = data.get("terminationReason", "")
        err = data.get("error", "")
        if reason == "ERROR" or err:
            send_udp("error", "💢 任务遇到错误停下来了，快去瞄一眼喵！", speak=False)
        else:
            send_udp("success", "🎉 本轮任务搞定收工啦✦ 快来看看成果喵~", speak=False)
        sys.stdout.write('{"decision": "stop"}\n')
    else:
        sys.stdout.write("{}\n")

    sys.stdout.flush()


if __name__ == "__main__":
    main()
