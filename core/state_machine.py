# -*- coding: utf-8 -*-
from __future__ import annotations

"""
桌宠有限状态机（FSM）：
统一调度 鼠标交互状态 > AI 助手实时状态 > 情绪演出状态 > 自主漫游/睡眠待机。
"""

import random
import time
from typing import Optional


class PetStateMachine:
    def __init__(self):
        self.state: str = "idle"
        self.ai_state: Optional[str] = None
        self.ai_expire_at: float = 0.0

        self.temp_state: Optional[str] = None
        self.temp_expire_at: float = 0.0

        self.roam_enabled: bool = True
        self.walk_dir: int = -1  # -1 向左走（原图侧面朝向），+1 向右走
        self.walk_speed: float = 68.0
        self._next_autonomy_at: float = time.monotonic() + 6.0
        self._last_interaction_at: float = time.monotonic()

    def touch_interaction(self):
        self._last_interaction_at = time.monotonic()
        if self.state == "sleep":
            self.state = "idle"

    def set_temp_state(self, state: str, duration: float = 2.6):
        self.touch_interaction()
        self.temp_state = state
        self.temp_expire_at = time.monotonic() + duration

    def set_ai_state(self, state: Optional[str], ttl: float = 45.0):
        """
        设置来自 AI 编程助手（Antigravity / DSH / HTTP）的状态：
        thinking | working | waiting | success | error | idle/None
        """
        self._last_interaction_at = time.monotonic()
        if not state or state == "idle":
            self.ai_state = None
            self.ai_expire_at = 0.0
            return
        self.ai_state = state
        # success / error 展示几秒后自动恢复日常陪伴状态
        if state == "success":
            self.ai_expire_at = time.monotonic() + 5.5
        elif state == "error":
            self.ai_expire_at = time.monotonic() + 6.5
        else:
            self.ai_expire_at = time.monotonic() + ttl

    def update(self, is_dragging: bool, on_ground: bool, vy: float) -> Tuple_State:
        now = time.monotonic()

        # 清理过期的临时动作与 AI 状态
        if self.temp_state and now >= self.temp_expire_at:
            self.temp_state = None
        if self.ai_state and now >= self.ai_expire_at:
            self.ai_state = None

        # 1. 最高优先级：拖拽与空中下落
        if is_dragging:
            self.state = "drag"
            return self.state, 0.0
        if not on_ground and abs(vy) > 95.0:
            self.state = "fall"
            return self.state, 0.0

        # 2. 次高优先级：摸头开心 / 被摇晕哈气炸毛 等即时互动演出
        if self.temp_state:
            self.state = self.temp_state
            return self.state, 0.0

        # 3. 第三优先级：AI 助手实时工作状态
        if self.ai_state:
            self.state = self.ai_state
            return self.state, 0.0

        # 4. 日常自主行为：散步漫游 / 待机眨眼 / 久置打瞌睡
        idle_secs = now - self._last_interaction_at
        if idle_secs > 180.0 and self.state != "walk":
            self.state = "sleep"
            return self.state, 0.0

        if now >= self._next_autonomy_at:
            if self.roam_enabled and self.state == "idle" and random.random() < 0.45:
                self.state = "walk"
                self.walk_dir = random.choice([-1, 1])
                self._next_autonomy_at = now + random.uniform(3.2, 6.5)
            else:
                self.state = "idle"
                self._next_autonomy_at = now + random.uniform(5.0, 11.0)

        if self.state == "walk" and self.roam_enabled:
            return "walk", self.walk_dir * self.walk_speed

        if self.state == "walk" and not self.roam_enabled:
            self.state = "idle"

        return self.state, 0.0


# Python 3.8 类型别名兼容
from typing import Tuple
Tuple_State = Tuple[str, float]
