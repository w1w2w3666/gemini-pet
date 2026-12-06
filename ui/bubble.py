# -*- coding: utf-8 -*-
from __future__ import annotations

"""
星空紫猫娘主题 UI 组件：
1. SpeechBubble：头顶半透明圆角星芒气泡框（自动跟随桌宠位置、自动换行与渐隐）
2. ChatInputPopup：双击桌宠唤出的快捷『喂饭聊天框』
3. SettingsDialog：支持『一键拉取账号下所有可用模型』并下拉点选的可视化 API 设置面板！
"""

import threading
from typing import Callable, List
import requests
from PySide6.QtCore import QPoint, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SpeechBubble(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._text: str = ""
        self._accent: QColor = QColor(180, 142, 255)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        self._font = QFont("Microsoft YaHei UI", 10)

    def show_message(self, text: str, duration_ms: int = 4800, mood: str = "normal"):
        if not text:
            self.hide()
            return
        self._text = text
        if mood == "error":
            self._accent = QColor(255, 105, 135)
        elif mood == "success":
            self._accent = QColor(110, 235, 185)
        elif mood == "working":
            self._accent = QColor(115, 195, 255)
        else:
            self._accent = QColor(186, 148, 255)

        fm = QFontMetrics(self._font)
        max_w = 248
        rect = fm.boundingRect(0, 0, max_w, 400, Qt.TextWordWrap, self._text)
        w = max(110, min(max_w + 32, rect.width() + 34))
        h = max(44, rect.height() + 26) + 10
        self.resize(w, h)
        self.update()
        self.show()
        self._hide_timer.start(duration_ms)

    def follow_pet(self, pet_global_x: int, pet_global_y: int, pet_w: int):
        if not self.isVisible():
            return
        bx = pet_global_x + (pet_w - self.width()) // 2
        by = pet_global_y - self.height() + 8
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen:
            bx = max(screen.left() + 6, min(screen.right() - self.width() - 6, bx))
            if by < screen.top() + 6:
                by = pet_global_y + 20
        self.move(bx, by)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        body_h = self.height() - 10
        body_rect = QRectF(2, 2, self.width() - 4, body_h - 2)

        path = QPainterPath()
        path.addRoundedRect(body_rect, 14, 14)

        cx = self.width() / 2.0
        tail = QPainterPath()
        tail.moveTo(cx - 8, body_h)
        tail.lineTo(cx, self.height() - 2)
        tail.lineTo(cx + 8, body_h)
        tail.closeSubpath()
        path = path.united(tail)

        grad = QLinearGradient(0, 0, 0, body_h)
        grad.setColorAt(0.0, QColor(36, 27, 64, 236))
        grad.setColorAt(1.0, QColor(24, 19, 46, 242))
        painter.fillPath(path, grad)

        painter.setPen(QPen(self._accent, 1.8))
        painter.drawPath(path)

        painter.setPen(QColor(255, 220, 120, 210))
        painter.setFont(QFont("Segoe UI Symbol", 9))
        painter.drawText(QRectF(self.width() - 22, 4, 16, 16), Qt.AlignCenter, "✦")

        painter.setPen(QColor(248, 245, 255))
        painter.setFont(self._font)
        text_rect = QRectF(15, 10, self.width() - 30, body_h - 14)
        painter.drawText(text_rect, Qt.TextWordWrap | Qt.AlignVCenter, self._text)


class ChatInputPopup(QWidget):
    def __init__(self, on_submit: Callable[[str], None]):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._on_submit = on_submit
        self.setFixedWidth(306)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QWidget(self)
        card.setObjectName("chatCard")
        card.setStyleSheet(
            """
            QWidget#chatCard {
                background-color: rgba(30, 22, 54, 245);
                border: 1.5px solid #A78BFA;
                border-radius: 14px;
            }
            QLineEdit {
                background-color: rgba(255, 255, 255, 22);
                color: #F8F5FF;
                border: 1px solid rgba(167, 139, 250, 120);
                border-radius: 8px;
                padding: 6px 10px;
                font-size: 13px;
                font-family: "Microsoft YaHei UI";
            }
            QPushButton#sendBtn {
                background-color: #8B5CF6;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 6px 12px;
                font-weight: bold;
                font-family: "Microsoft YaHei UI";
            }
            QPushButton#sendBtn:hover {
                background-color: #9F7AEA;
            }
            QPushButton[chip="true"] {
                background-color: rgba(167, 139, 250, 38);
                color: #E9D8FD;
                border: 1px solid rgba(167, 139, 250, 90);
                border-radius: 9px;
                padding: 2px 8px;
                font-size: 11px;
                font-family: "Microsoft YaHei UI";
            }
            QPushButton[chip="true"]:hover {
                background-color: rgba(167, 139, 250, 85);
            }
            QLabel {
                color: #DDD6FE;
                font-size: 12px;
                font-family: "Microsoft YaHei UI";
            }
            """
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        header = QHBoxLayout()
        title = QLabel("✦ 给哈基米喂句话吧~")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(
            "background: transparent; color: #C4B5FD; border: none; font-size: 13px;"
        )
        close_btn.clicked.connect(self.hide)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        row = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("输入想聊的话，回车发送...")
        self.input_edit.returnPressed.connect(self._submit)
        send_btn = QPushButton("发送")
        send_btn.setObjectName("sendBtn")
        send_btn.clicked.connect(self._submit)
        row.addWidget(self.input_edit, 1)
        row.addWidget(send_btn)
        layout.addLayout(row)

        chips = QHBoxLayout()
        chips.setSpacing(5)
        for text in ("摸摸猫耳~", "哈气一个看看！", "夸夸本主人", "你在想什么？"):
            b = QPushButton(text)
            b.setProperty("chip", "true")
            b.clicked.connect(lambda _checked=False, t=text: self._quick_send(t))
            chips.addWidget(b)
        layout.addLayout(chips)

        outer.addWidget(card)

    def _quick_send(self, text: str):
        self.hide()
        self._on_submit(text)

    def _submit(self):
        text = self.input_edit.text().strip()
        if not text:
            return
        self.input_edit.clear()
        self.hide()
        self._on_submit(text)

    def popup_near(self, pet_x: int, pet_y: int, pet_w: int, pet_h: int):
        self.adjustSize()
        px = pet_x + (pet_w - self.width()) // 2
        py = pet_y + pet_h + 6
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen:
            px = max(screen.left() + 8, min(screen.right() - self.width() - 8, px))
            if py + self.height() > screen.bottom() - 8:
                py = max(screen.top() + 8, pet_y - self.height() - 10)
        self.move(QPoint(px, py))
        self.show()
        self.activateWindow()
        self.input_edit.setFocus()


class SettingsDialog(QDialog):
    _models_fetched = Signal(list, str)

    PRESET_MODELS = {
        "DeepSeek": (
            "https://api.deepseek.com/v1",
            ["deepseek-chat", "deepseek-reasoner"],
        ),
        "Gemini官方": (
            "https://generativelanguage.googleapis.com/v1beta/openai",
            ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
        ),
        "硅基流动": (
            "https://api.siliconflow.cn/v1",
            [
                "Qwen/Qwen2.5-7B-Instruct",
                "deepseek-ai/DeepSeek-V3",
                "deepseek-ai/DeepSeek-R1",
                "THUDM/glm-4-9b-chat",
            ],
        ),
    }

    def __init__(self, config: dict, on_save: Callable[[dict], None], parent=None):
        super().__init__(parent)
        self.setWindowTitle("✦ 哈基米桌宠 · 大模型 API 与音效设置")
        self.setFixedWidth(470)
        self._config = dict(config)
        self._on_save = on_save
        self._models_fetched.connect(self._on_models_result)

        self.setStyleSheet(
            """
            QDialog {
                background-color: #1E1736;
                color: #F5F3FF;
                font-family: "Microsoft YaHei UI";
            }
            QLabel { color: #E9D8FD; font-size: 13px; }
            QLineEdit, QComboBox {
                background-color: #2D234E;
                color: #FFFFFF;
                border: 1px solid #7C5CFF;
                border-radius: 6px;
                padding: 5px 8px;
                font-size: 13px;
            }
            QComboBox QAbstractItemView {
                background-color: #261D45;
                color: #FFFFFF;
                selection-background-color: #6D28D9;
            }
            QCheckBox { color: #E9D8FD; font-size: 13px; }
            QPushButton {
                background-color: #6D28D9;
                color: white;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #7C3AED; }
            """
        )

        root = QVBoxLayout(self)
        tip = QLabel(
            "💡 填入 API Key 后点击『🔄 拉取模型列表』，即可在下拉菜单中直接点选该账号支持的所有模型！"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #C4B5FD; font-size: 12px; padding-bottom: 6px;")
        root.addWidget(tip)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("快捷平台预设："))
        for label, (url, models) in self.PRESET_MODELS.items():
            btn = QPushButton(label)
            btn.setStyleSheet("background-color: #3B2E63; font-weight: normal; padding: 4px 10px;")
            btn.clicked.connect(lambda _c=False, u=url, ms=models: self._apply_preset(u, ms))
            preset_row.addWidget(btn)
        preset_row.addStretch()
        root.addLayout(preset_row)

        form = QFormLayout()
        self.url_edit = QLineEdit(self._config.get("api_base", "https://api.deepseek.com/v1"))
        self.key_edit = QLineEdit(self._config.get("api_key", ""))
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("选填：粘贴 sk-... 或 AIza... 密钥")

        model_row = QHBoxLayout()
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        cur_model = self._config.get("model", "deepseek-chat")
        default_candidates = [
            cur_model,
            "deepseek-chat",
            "deepseek-reasoner",
            "gemini-2.5-flash",
            "Qwen/Qwen2.5-7B-Instruct",
        ]
        seen = set()
        for m in default_candidates:
            if m and m not in seen:
                seen.add(m)
                self.model_combo.addItem(m)
        self.model_combo.setCurrentText(cur_model)

        self.fetch_btn = QPushButton("🔄 拉取模型列表")
        self.fetch_btn.setStyleSheet("background-color: #2D6A4F; padding: 5px 10px;")
        self.fetch_btn.clicked.connect(self._fetch_models_async)
        model_row.addWidget(self.model_combo, 1)
        model_row.addWidget(self.fetch_btn)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #6EE7B7; font-size: 11.5px;")

        self.sfx_check = QCheckBox("开启清脆互动短音效（摸头、拎起、变身与哈气音效）")
        self.sfx_check.setChecked(bool(self._config.get("tts_enabled", True)))

        form.addRow("接口地址 (Base URL)：", self.url_edit)
        form.addRow("API Key (密钥)：", self.key_edit)
        form.addRow("选择模型 (Model)：", model_row)
        form.addRow("", self.status_lbl)
        form.addRow("", self.sfx_check)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("background-color: #4B5563;")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("💾 保存生效")
        save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        root.addLayout(btns)

    def _apply_preset(self, url: str, models: List[str]):
        self.url_edit.setText(url)
        self.model_combo.clear()
        for m in models:
            self.model_combo.addItem(m)
        if models:
            self.model_combo.setCurrentIndex(0)
        self.status_lbl.setText("已填入平台常用模型，填入 Key 后也可点击『🔄 拉取模型列表』获取完整列表。")

    def _fetch_models_async(self):
        base = self.url_edit.text().strip().rstrip("/")
        key = self.key_edit.text().strip()
        if not key:
            self.status_lbl.setStyleSheet("color: #FCA5A5; font-size: 11.5px;")
            self.status_lbl.setText("⚠️ 请先在上方粘贴 API Key 再拉取模型列表哦~")
            return
        self.fetch_btn.setEnabled(False)
        self.fetch_btn.setText("拉取中...")
        self.status_lbl.setStyleSheet("color: #FDE68A; font-size: 11.5px;")
        self.status_lbl.setText("正在向接口查询可用模型列表...")

        def worker():
            try:
                endpoint = base if base.endswith("/models") else f"{base}/models"
                resp = requests.get(
                    endpoint,
                    headers={"Authorization": f"Bearer {key}"},
                    timeout=10,
                )
                resp.raise_for_status()
                body = resp.json()
                items = body.get("data", [])
                ids = []
                for it in items:
                    mid = it.get("id", "") if isinstance(it, dict) else ""
                    if mid:
                        # Gemini OpenAI 兼容接口有时返回 models/gemini-... 前缀，自动清理方便直接调用
                        if mid.startswith("models/") and "generativelanguage.googleapis.com" in base:
                            mid = mid[len("models/") :]
                        ids.append(mid)
                if not ids:
                    self._models_fetched.emit([], "接口返回成功，但未列出模型名称，可直接手动输入。")
                else:
                    self._models_fetched.emit(ids, f"✅ 成功获取 {len(ids)} 个可用模型！请点开下拉框选择。")
            except Exception as e:
                self._models_fetched.emit([], f"⚠️ 拉取失败 ({type(e).__name__})，你仍可在框内直接选择或手动输入模型名。")

        threading.Thread(target=worker, daemon=True).start()

    def _on_models_result(self, models: List[str], msg: str):
        self.fetch_btn.setEnabled(True)
        self.fetch_btn.setText("🔄 拉取模型列表")
        ok = msg.startswith("✅")
        self.status_lbl.setStyleSheet(
            f"color: {'#6EE7B7' if ok else '#FCA5A5'}; font-size: 11.5px;"
        )
        self.status_lbl.setText(msg)
        if models:
            prev = self.model_combo.currentText().strip()
            self.model_combo.clear()
            for m in models:
                self.model_combo.addItem(m)
            if prev in models:
                self.model_combo.setCurrentText(prev)
            else:
                self.model_combo.setCurrentIndex(0)
            self.model_combo.showPopup()

    def _save(self):
        self._config["api_base"] = self.url_edit.text().strip()
        self._config["api_key"] = self.key_edit.text().strip()
        self._config["model"] = self.model_combo.currentText().strip()
        self._config["tts_enabled"] = self.sfx_check.isChecked()
        self._on_save(self._config)
        self.accept()
