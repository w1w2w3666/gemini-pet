# -*- coding: utf-8 -*-
from __future__ import annotations

"""
清脆软萌短音效播放器（方案 A —— 彻底去除机械人机读屏朗读！）：
- 点击摸头、拎起、哈气炸毛、少女变身时播放清透可爱的游戏级短音效；
- 若用户在 `assets/sfx/` 放入同名自定义短语音（如 `pat.mp3`, `angry.mp3`, `transform.mp3`），优先播放用户自定义语音！
- 聊天对话只显示星空紫文字气泡，不强行用机器人读长句。
"""

import os
from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


class CuteSFXPlayer(QObject):
    def __init__(self, config: dict, sfx_dir: str):
        super().__init__()
        self.config = config
        self.sfx_dir = sfx_dir
        self._player = QMediaPlayer(self)
        self._audio_out = QAudioOutput(self)
        self._audio_out.setVolume(0.55)
        self._player.setAudioOutput(self._audio_out)

    def play_cue(self, kind: str = "pat"):
        """
        kind: "pat" | "drag" | "angry" | "transform"
        """
        if not self.config.get("tts_enabled", True):
            return

        # 优先查找用户自己放进来的 mp3 短音频，其次使用内置清脆 wav 音效
        candidates = [
            os.path.join(self.sfx_dir, f"{kind}.mp3"),
            os.path.join(self.sfx_dir, f"{kind}.wav"),
        ]
        target = None
        for p in candidates:
            if os.path.exists(p):
                target = p
                break
        if not target:
            return

        try:
            self._player.stop()
            self._player.setSource(QUrl.fromLocalFile(target))
            self._player.play()
        except Exception:
            pass
