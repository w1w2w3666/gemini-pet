# -*- coding: utf-8 -*-
from __future__ import annotations

"""
皮肤包加载器（hybrid_video 模式）：
- 静置待机使用超清立绘 front_uhd.png（画质最高）
- 动作轨道按需懒加载（LRU 缓存 5 条），避免几百帧高清图同时占内存
"""

import json
import os
import random
from collections import OrderedDict
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTransform


class AnimationTrack:
    def __init__(self, frames: List[QPixmap], fps: int, loop: bool, ping_pong: bool, height_scale: float):
        self.frames = frames
        self._flipped: Optional[List[QPixmap]] = None
        self.fps = max(1, fps)
        self.loop = loop
        self.ping_pong = ping_pong
        self.height_scale = height_scale
        self.aspect = frames[0].width() / float(frames[0].height()) if frames else 1.0

    @property
    def length(self) -> int:
        n = len(self.frames)
        if self.ping_pong and n > 2:
            return 2 * n - 2
        return n

    def duration(self) -> float:
        return self.length / float(self.fps)

    def finished(self, idx: int) -> bool:
        return (not self.loop) and idx >= self.length - 1

    def get_frame(self, idx: int, flip: bool = False) -> QPixmap:
        n = len(self.frames)
        if n == 0:
            return QPixmap()
        if self.loop:
            pos = idx % self.length
        else:
            pos = min(idx, self.length - 1)
        real = pos if pos < n else (2 * n - 2 - pos)
        if flip:
            if self._flipped is None:
                tr = QTransform().scale(-1, 1)
                self._flipped = [f.transformed(tr, Qt.SmoothTransformation) for f in self.frames]
            return self._flipped[real]
        return self.frames[real]


class PetPack:
    def __init__(self, folder: str, manifest: dict):
        self.folder = folder
        self.manifest = manifest
        self.id: str = manifest.get("id", os.path.basename(folder))
        self.name: str = manifest.get("name", self.id)
        self.mode: str = manifest.get("mode", "hybrid_video")
        self.display_size: int = int(manifest.get("displaySize", 185))
        self.persona: str = manifest.get("persona", "")
        self.dialogues: Dict[str, List[str]] = manifest.get("dialogues", {})
        self._track_cfg: Dict[str, dict] = manifest.get("videoAnimations", {})
        self._cache: "OrderedDict[str, AnimationTrack]" = OrderedDict()

        views = manifest.get("views", {})

        def load(key, default):
            p = os.path.join(folder, views.get(key, default))
            return QPixmap(p) if os.path.exists(p) else QPixmap()

        self.front_pix = load("front", "front_uhd.png")
        if self.front_pix.isNull():
            self.front_pix = QPixmap(os.path.join(folder, "front.png"))
        self.back_pix = load("back", "back.png")
        self.tall_pix = load("tall", manifest.get("tallTransformFile", "tall_proportional.png"))

    def has_track(self, name: str) -> bool:
        return name in self._track_cfg

    def get_track(self, name: str) -> Optional[AnimationTrack]:
        if name not in self._track_cfg:
            return None
        if name in self._cache:
            self._cache.move_to_end(name)
            return self._cache[name]
        cfg = self._track_cfg[name]
        sheet = QPixmap(os.path.join(self.folder, cfg["sheet"]))
        if sheet.isNull():
            return None
        fw, fh, cols = int(cfg["frameWidth"]), int(cfg["frameHeight"]), int(cfg["cols"])
        frames = [sheet.copy((i % cols) * fw, (i // cols) * fh, fw, fh) for i in range(int(cfg["frames"]))]
        tr = AnimationTrack(
            frames,
            int(cfg.get("fps", 12)),
            bool(cfg.get("loop", True)),
            bool(cfg.get("pingPong", False)),
            float(cfg.get("heightScale", 1.0)),
        )
        self._cache[name] = tr
        while len(self._cache) > 5:
            self._cache.popitem(last=False)
        return tr

    def random_line(self, category: str, fallback: str = "") -> str:
        lines = self.dialogues.get(category, [])
        return random.choice(lines) if lines else fallback


def discover_pet_packs(pets_root: str) -> Dict[str, PetPack]:
    packs: Dict[str, PetPack] = {}
    if not os.path.isdir(pets_root):
        return packs
    for entry in sorted(os.listdir(pets_root)):
        mp = os.path.join(pets_root, entry, "pet.json")
        if os.path.isfile(mp):
            try:
                with open(mp, "r", encoding="utf-8") as f:
                    pk = PetPack(os.path.join(pets_root, entry), json.load(f))
                packs[pk.id] = pk
            except Exception as e:
                print(f"[PetPack] Failed to load {mp}: {e}")
    return packs
