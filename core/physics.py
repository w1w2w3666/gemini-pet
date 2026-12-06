# -*- coding: utf-8 -*-
from __future__ import annotations

"""
60 FPS 2D 物理与丝滑形变引擎（Squash & Stretch + 惯性钟摆 + 疯狂摇晃哈气检测）。
"""

import math
import time
from collections import deque
from typing import Deque, Tuple


class PetPhysics:
    def __init__(self, x: float = 900.0, y: float = 500.0):
        self.x: float = x
        self.y: float = y
        self.vx: float = 0.0
        self.vy: float = 0.0

        # 物理常量（像素/秒 基准，dt 自适应）
        self.gravity: float = 1650.0
        self.air_drag: float = 0.985
        self.floor_friction: float = 0.80
        self.bounce_restitution: float = 0.45

        # 丝滑视觉形变状态（果冻缩放 + 惯性倾斜角度）
        self.scale_x: float = 1.0
        self.scale_y: float = 1.0
        self.tilt_deg: float = 0.0
        self.smooth_vx: float = 0.0

        # 拖拽采样与摇晃检测（检测用户是不是在疯狂左右晃哈基米！）
        self.is_dragging: bool = False
        self._drag_samples: Deque[Tuple[float, float, float]] = deque(maxlen=10)
        self._shake_energy: float = 0.0
        self._last_dx_sign: int = 0

        self.on_ground: bool = False
        self.facing_right: bool = False

    def start_drag(self, px: float, py: float):
        self.is_dragging = True
        self.on_ground = False
        self.vx = 0.0
        self.vy = 0.0
        self._drag_samples.clear()
        self._drag_samples.append((time.perf_counter(), px, py))
        self._shake_energy = 0.0
        # 拎起瞬间轻微纵向拉长
        self.scale_x = 0.92
        self.scale_y = 1.09

    def update_drag(self, new_x: float, new_y: float) -> bool:
        """更新拖拽位置；若触发剧烈摇晃（哈气阈值），返回 True。"""
        now = time.perf_counter()
        dx = new_x - self.x
        self.x = new_x
        self.y = new_y
        self._drag_samples.append((now, new_x, new_y))

        # 平滑横向速度用于发丝与身体钟摆摇晃
        self.smooth_vx = self.smooth_vx * 0.7 + dx * 18.0 * 0.3
        target_tilt = max(-26.0, min(26.0, -dx * 1.35))
        self.tilt_deg += (target_tilt - self.tilt_deg) * 0.35

        # 检测左右快速反向摇晃
        if abs(dx) > 6.0:
            sign = 1 if dx > 0 else -1
            if self._last_dx_sign != 0 and sign != self._last_dx_sign:
                self._shake_energy += min(35.0, abs(dx))
            self._last_dx_sign = sign

        self._shake_energy *= 0.94
        if self._shake_energy > 105.0:
            self._shake_energy = 0.0
            return True
        return False

    def end_drag(self):
        self.is_dragging = False
        if len(self._drag_samples) >= 2:
            t0, x0, y0 = self._drag_samples[0]
            t1, x1, y1 = self._drag_samples[-1]
            dt = max(0.016, t1 - t0)
            self.vx = max(-1500.0, min(1500.0, (x1 - x0) / dt * 0.72))
            self.vy = max(-1300.0, min(1300.0, (y1 - y0) / dt * 0.72))
        self._drag_samples.clear()

    def trigger_boing(self, strength: float = 0.16):
        """摸头或点击时的 Q 弹果冻回弹"""
        self.scale_x = 1.0 + strength
        self.scale_y = 1.0 - strength * 0.85

    def step(
        self,
        dt: float,
        bounds: Tuple[int, int, int, int],
        pet_w: int,
        pet_h: int,
        gravity_enabled: bool = True,
    ) -> str:
        """
        推进一帧物理模拟。
        bounds: (left, top, right, bottom) 可活动屏幕区域。
        返回事件标记: "" | "landed" | "wall_hit"
        """
        dt = min(dt, 0.05)
        left, top, right, bottom = bounds
        min_x = float(left)
        max_x = float(max(left, right - pet_w))
        min_y = float(top)
        floor_y = float(max(top, bottom - pet_h))

        event = ""

        if not self.is_dragging:
            if gravity_enabled:
                if self.y < floor_y - 1.0 or abs(self.vy) > 15.0:
                    self.on_ground = False
                    self.vy += self.gravity * dt
                else:
                    self.y = floor_y
                    self.vy = 0.0
                    self.on_ground = True
            else:
                # 自由悬浮模式（若用户在菜单关闭重力，可停在屏幕任意高度）
                self.vx *= 0.90
                self.vy *= 0.90
                if abs(self.vx) < 8.0:
                    self.vx = 0.0
                if abs(self.vy) < 8.0:
                    self.vy = 0.0
                self.on_ground = True

            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vx *= self.air_drag

            # 左右屏幕边缘碰撞反弹
            if self.x < min_x:
                self.x = min_x
                if abs(self.vx) > 120.0:
                    self.vx = -self.vx * 0.65
                    self.scale_x, self.scale_y = 0.86, 1.12
                    event = "wall_hit"
                else:
                    self.vx = abs(self.vx)
                self.facing_right = True
            elif self.x > max_x:
                self.x = max_x
                if abs(self.vx) > 120.0:
                    self.vx = -self.vx * 0.65
                    self.scale_x, self.scale_y = 0.86, 1.12
                    event = "wall_hit"
                else:
                    self.vx = -abs(self.vx)
                self.facing_right = False

            # 顶部边界
            if self.y < min_y:
                self.y = min_y
                if self.vy < 0:
                    self.vy = -self.vy * 0.45

            # 地面碰撞与 Q 弹缓冲
            if self.y >= floor_y:
                impact = abs(self.vy)
                self.y = floor_y
                if impact > 240.0 and gravity_enabled:
                    self.vy = -self.vy * self.bounce_restitution
                    squash = min(0.24, impact / 3200.0)
                    self.scale_x = 1.0 + squash
                    self.scale_y = 1.0 - squash * 0.85
                    event = "landed"
                else:
                    if not self.on_ground and impact > 60.0:
                        self.scale_x, self.scale_y = 1.08, 0.93
                        event = "landed"
                    self.vy = 0.0
                    self.on_ground = True
                    self.vx *= self.floor_friction
                    if abs(self.vx) < 6.0:
                        self.vx = 0.0

            self.smooth_vx += (self.vx * 0.06 - self.smooth_vx) * 0.2
            self.tilt_deg += (0.0 - self.tilt_deg) * 0.18

        # 果冻缩放平滑弹性恢复到 (1.0, 1.0)
        self.scale_x += (1.0 - self.scale_x) * min(1.0, dt * 14.0)
        self.scale_y += (1.0 - self.scale_y) * min(1.0, dt * 14.0)
        if math.isnan(self.scale_x) or math.isnan(self.scale_y):
            self.scale_x, self.scale_y = 1.0, 1.0

        return event
