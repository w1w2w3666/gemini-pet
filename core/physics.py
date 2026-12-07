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
        # 四边统一弹性系数（落地 / 左右 / 顶）：要能看出弹几下，再收住
        self.bounce_restitution: float = 0.64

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
        bounce_enabled: bool = False,
    ) -> str:
        """
        推进一帧物理模拟。
        bounds: (left, top, right, bottom) 可活动屏幕区域。
        bounce_enabled: 碰到屏幕四边（含底边）时弹性反弹，与重力开关独立。
        gravity_enabled 只控制是否下落。关闭弹跳则贴边停下，可有轻微压扁。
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
                # Never snap-and-zero vy here: that ran before collision and
                # swallowed landing bounce. Gravity always integrates unless
                # she is firmly settled on the floor with almost no vertical speed.
                settled = self.on_ground and self.y >= floor_y - 0.5 and abs(self.vy) < 20.0
                if not settled:
                    self.on_ground = False
                    self.vy += self.gravity * dt
            else:
                # 自由悬浮：绝不再施加重力。高速抛掷只走空气阻力，保持飞得动。
                # 速度已经接近 0 时加大阻尼、提早刹停，缩短慢速飘尾。
                settle_speed = 90.0
                rest_cutoff = 22.0
                slow = abs(self.vx) <= settle_speed and abs(self.vy) <= settle_speed
                if slow:
                    self.vx *= 0.72
                    self.vy *= 0.72
                    if abs(self.vx) < rest_cutoff:
                        self.vx = 0.0
                    if abs(self.vy) < rest_cutoff:
                        self.vy = 0.0

            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vx *= self.air_drag
            if not gravity_enabled:
                self.vy *= self.air_drag

            # 左右屏幕边缘：bounce_enabled 时弹性反弹，否则贴边停下
            edge_speed = 50.0
            if self.x < min_x:
                self.x = min_x
                impact = abs(self.vx)
                if bounce_enabled and impact > edge_speed:
                    self.vx = -self.vx * self.bounce_restitution
                    squash = min(0.20, impact / 2800.0)
                    self.scale_x = 1.0 - squash * 0.85
                    self.scale_y = 1.0 + squash
                    event = "wall_hit"
                else:
                    if impact > 40.0:
                        self.scale_x, self.scale_y = 0.92, 1.06
                        event = "wall_hit"
                    self.vx = 0.0
                self.facing_right = True
            elif self.x > max_x:
                self.x = max_x
                impact = abs(self.vx)
                if bounce_enabled and impact > edge_speed:
                    self.vx = -self.vx * self.bounce_restitution
                    squash = min(0.20, impact / 2800.0)
                    self.scale_x = 1.0 - squash * 0.85
                    self.scale_y = 1.0 + squash
                    event = "wall_hit"
                else:
                    if impact > 40.0:
                        self.scale_x, self.scale_y = 0.92, 1.06
                        event = "wall_hit"
                    self.vx = 0.0
                self.facing_right = False

            # 顶部边界：同样受 bounce_enabled 控制（悬浮抛出也可弹）
            if self.y < min_y:
                self.y = min_y
                impact = abs(self.vy)
                if bounce_enabled and self.vy < 0 and impact > edge_speed:
                    self.vy = -self.vy * self.bounce_restitution
                    squash = min(0.20, impact / 2800.0)
                    self.scale_x = 1.0 + squash
                    self.scale_y = 1.0 - squash * 0.85
                elif self.vy < 0:
                    if impact > 40.0:
                        self.scale_x, self.scale_y = 1.06, 0.92
                    self.vy = 0.0

            # 地面碰撞：底边弹跳只看 bounce_enabled，不要求重力
            if self.y >= floor_y:
                impact = abs(self.vy)
                self.y = floor_y
                min_floor_bounce = 90.0
                if impact > min_floor_bounce and bounce_enabled:
                    self.vy = -abs(self.vy) * self.bounce_restitution
                    squash = min(0.28, impact / 2400.0)
                    self.scale_x = 1.0 + squash
                    self.scale_y = 1.0 - squash * 0.85
                    self.on_ground = False
                    event = "landed"
                else:
                    if not self.on_ground and impact > 60.0:
                        # 轻微落地压扁，不往上弹
                        squash = min(0.16, impact / 4000.0)
                        self.scale_x = 1.0 + max(0.08, squash)
                        self.scale_y = 1.0 - max(0.07, squash * 0.85)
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
