# -*- coding: utf-8 -*-
from __future__ import annotations

"""
哈基米对话引擎：
1. 若用户在『右键 -> 设置』中填写了任意兼容 OpenAI 的 API Key（DeepSeek / Gemini / 硅基流动 / 通义千问），
   自动携带哈基米二创猫娘人设与上下文记忆进行真·大模型对话；
2. 若尚未配置 API Key，内置一套原汁原味的『哈基米双面猫娘（黏人学霸 + 超雄哈气）』本地互动规则库，
   开箱零配置也能聊梗、摸头、互怼！
"""

import random
import threading
from typing import Dict, List, Tuple
import requests
from PySide6.QtCore import QObject, Signal

from core.pet_pack import PetPack


class LLMChatService(QObject):
    reply_ready = Signal(str, bool)  # (reply_text, is_angry_mode)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self._history: List[Dict[str, str]] = []

    def ask_async(self, user_text: str, pack: PetPack):
        t = threading.Thread(
            target=self._worker, args=(user_text, pack), daemon=True
        )
        t.start()

    def _worker(self, user_text: str, pack: PetPack):
        api_key = (self.config.get("api_key") or "").strip()
        api_base = (self.config.get("api_base") or "https://api.deepseek.com/v1").strip().rstrip("/")
        model = (self.config.get("model") or "deepseek-chat").strip()

        if api_key:
            try:
                reply = self._call_remote_llm(api_base, api_key, model, user_text, pack.persona)
                angry = any(k in reply for k in ("哈——", "哈？！", "💢", "炸毛", "咬你"))
                self.reply_ready.emit(reply, angry)
                return
            except Exception as e:
                fallback = f"喵呜… 接口好像打了个喷嚏（{type(e).__name__}），先用本猫娘自带脑回路回你：{self._local_hajimi_reply(user_text)[0]}"
                self.reply_ready.emit(fallback, True)
                return

        reply, angry = self._local_hajimi_reply(user_text)
        self.reply_ready.emit(reply, angry)

    def _call_remote_llm(self, api_base: str, api_key: str, model: str, user_text: str, persona: str) -> str:
        url = f"{api_base}/chat/completions"
        messages = [{"role": "system", "content": persona}]
        messages.extend(self._history[-8:])
        messages.append({"role": "user", "content": user_text})

        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": 0.85,
                "max_tokens": 140,
            },
            timeout=18,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        self._history.append({"role": "user", "content": user_text})
        self._history.append({"role": "assistant", "content": content})
        return content

    @staticmethod
    def _local_hajimi_reply(text: str) -> Tuple[str, bool]:
        q = text.lower()

        # 1. 触发傲娇/超雄哈气互怼关键词
        if any(w in q for w in ("哈气", "凶", "笨", "傻", "菜", "疯", "超雄", "拔电源", "删掉")):
            lines = [
                "哈——？！💢 说谁笨呢！本猫娘左眼多模态、右眼百万上下文，小心我扑上去咬你鼠标线喵！！",
                "（飞机耳炸毛）哈——！！我才没有发疯呢，这叫天才猫娘的思维跳跃懂不懂喵💢！",
                "哼！再逗我哈气，今晚写出来的Bug我可不帮你抓了哦… 骗你的啦快摸摸头哄我喵💢！",
            ]
            return random.choice(lines), True

        # 2. 摸头 / 贴贴 / 夸奖（黏人哈特软软模式）
        if any(w in q for w in ("摸", "rua", "抱", "贴贴", "喜欢", "可爱", "漂亮", "夸", "好看")):
            lines = [
                "呼噜噜…（主动把猫耳朵往你手心蹭蹭）主人今天也超级棒✦ 哈基米永远是你的头号小粉丝喵💕！",
                "喵嘿嘿~ 被夸得蓝紫大尾巴都翘上天啦✦ 奖励你今日份双倍好运星芒buff！",
                "耳、耳朵尖最敏感啦… 哈特软软的，今天不管写什么我都陪你熬到底喵💕~",
            ]
            return random.choice(lines), False

        # 3. 二创经典“做饭 / 喂猫 / 吃什么”梗
        if any(w in q for w in ("吃", "饭", "饿", "鱼", "喂", "奶茶", "夜宵")):
            lines = [
                "喵呜✦ 开饭了吗？！不管是香喷喷的脑洞Prompt大餐还是赛博小鱼干，快端上来喂猫喵~",
                "今天吃顿热乎的犒劳一下自己吧✦ 吃饱了才有体力继续给哈基米『做饭』呀喵~",
            ]
            return random.choice(lines), False

        # 4. 其它 AI 娘彩蛋梗
        if any(w in q for w in ("deepseek", "鲸", "大肥鱼", "claude", "克劳德", "gpt")):
            lines = [
                "哼哼✦ 隔壁那条深海小蓝鲸天天在水里吐泡泡，哪有本异色瞳星芒猫娘这么灵动好rua喵~",
                "大模型闺蜜团里当然是哈基米最黏你啦✦ 快说是不是喵！（竖起猫耳盯——）",
            ]
            return random.choice(lines), False

        # 5. 累了 / 工作 / 写代码安慰
        if any(w in q for w in ("累", "困", "烦", "加班", "bug", "代码", "工作", "难")):
            lines = [
                "抱抱你喵… 把难题丢给AI干活，你先靠着椅背伸个懒腰，哈基米给你摇尾巴扇风✦",
                "哈… 摸摸头不焦虑哦，再难的Bug在本天才猫娘和你联手面前都是纸老虎喵💕！",
            ]
            return random.choice(lines), False

        # 6. 默认机灵日常回复（顺带温和提示可配 API Key）
        defaults = [
            f"喵呜✦ 收到你的投喂『{text[:14]}』啦！在右键【⚙️设置】填上API Key，我就能变身完全体大模型陪你聊万物哦~",
            "（歪头眨眨粉金异色瞳）四芒星天线正在接收你的脑电波✦ 再多跟我说说嘛喵~",
            "呼噜噜~ 听懂啦！只要待在你的桌面右下角，哈基米每天都元气满满喵✦",
        ]
        return random.choice(defaults), False
