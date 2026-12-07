# -*- coding: utf-8 -*-
from __future__ import annotations

"""
哈基米桌宠主窗口（v4 · dsh-pet 完整分级生活流版）：
- 1:1 对标 dsh-pet 分级右键菜单：待机与转向 / 移动与拖拽 / 小动作 / AI娘联动 / 吃什么 / 玩耍与变身 / 时节 / 换装 / 工作状态
- 『✨ 星芒少女变身』归入【玩耍与变身】子菜单内，只播一遍，结束后自动变回 Q 版小只
- 平时默认展示 1.5K / 680px 超清无损立绘，闲置时自动触发生活流小短剧与闺蜜串门整活！
"""

import math
import random
import time
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QPoint, QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from core.pet_pack import PetPack
from core.physics import PetPhysics
from ui.bubble import ChatInputPopup, SettingsDialog, SpeechBubble


# (菜单分类, 动作ID, 菜单标题, 触发台词, 气泡情绪, 音效)
ACTION_CATALOG: List[Tuple[str, str, str, str, str, str]] = [
    # 🐾 待机与转向
    ("idle_turn", "blink", "👀 眨眼歪头摇尾巴", "（歪头眨眨异色瞳）在看我吗喵✦", "normal", ""),
    ("idle_turn", "look_around", "🔍 东张西望扫大尾巴", "左看看右看看~ 桌面上有没有小鱼干喵✦", "normal", ""),
    ("idle_turn", "back", "🎀 转身展示背面长发", "看！我的蓝紫渐变长发和大尾巴蓬松吧喵✦", "normal", ""),
    # 🏃 移动与拖拽
    ("move_drag", "walk", "🚶 侧面轻快迈步走", "哒哒哒~ 迈开小短腿巡逻桌面喵！", "normal", ""),
    ("move_drag", "run_joy", "🏃 正面元气大步蹦跑", "冲鸭✦ 元气满满小猫奔跑中喵！", "normal", "pat"),
    ("move_drag", "drag", "🙌 拎后颈皮悬空扑腾", "喵哇——？！小短腿悬空乱蹬扑腾啦！", "normal", "drag"),
    # 😼 小动作（哈基米性格）
    ("quirks", "error", "💢 超雄弓背炸毛挠屏", "哈——？！💢 本猫娘炸毛了，吃我一记猫猫拳喵！！", "error", "angry"),
    ("quirks", "knock_screen", "🐾 趴玻璃敲你的屏幕", "咚咚咚！主人在里面吗？出来陪哈基米玩喵✦", "normal", "pat"),
    ("quirks", "stretch", "🙆‍♀️ 超大猫猫伸懒腰", "哈啊——伸个超长猫猫懒腰，骨头都酥啦喵~", "normal", ""),
    ("quirks", "sleep", "🥱 打瞌睡栽倒惊醒", "呼噜… 哎呀差点栽倒！我没睡我没睡喵💦", "normal", ""),
    ("quirks", "happy", "🎉 高举双手欢呼蹦跳", "好耶✦ 蹦起来给你加油打气喵💕！", "success", "pat"),
    # 🐟 猫欺负大肥鱼 & AI娘联动
    ("collab", "bully_bite_whale", "🐟 恶猫飞扑啃大肥鱼尾巴", "嗷呜！！逮到野生大肥鱼 DeepSeek，先啃一口鱼尾巴喵🐟！", "normal", "transform"),
    ("collab", "bully_pot_whale", "🍲 敲铁盆催炖大肥鱼", "当当当！铁盆大肥鱼快熟了没？本猫娘等不及开饭啦喵😂！", "normal", "pat"),
    ("collab", "bully_steal_rice", "🍚 猫鱼大战抢大白饭", "这碗大白饭是本猫娘的！大肥鱼不许跟我抢喵💢！", "error", "angry"),
    ("collab", "tease_drool_dragon", "🤤 逗猫棒戳流口水呆白龙", "喂——大白龙你怎么又翻白眼流口水降智啦？戳戳脑门喵😂！", "normal", "pat"),
    ("collab", "orca_lecture", "📚 黑鲸R1讲高数把猫讲晕", "呜哇… R1黑鲸姐姐别念推理公式了，猫脑要烧干转蚊香啦😵‍💫！", "working", ""),
    ("collab", "collab_whale", "💕 和蓝鲸女仆娘贴贴蹭脸", "不欺负你啦~ 和小蓝鲸手拉手贴贴蹭蹭喵💕", "normal", "pat"),
    ("collab", "collab_noble", "🐉 满血白龙姐姐摸猫耳", "白龙姐姐扇着龙翼给我顺毛… 哈特软软太舒服啦喵✦", "normal", "pat"),
    ("collab", "collab_trio", "🎵 鲸鱼三姐妹同步摇摆舞", "黑鲸、蓝鲸和本猫娘~ 三小只排排站打节拍摇起来喵🎵", "normal", "transform"),
    # 🍲 吃什么
    ("food", "eat_hotpot", "🍲 涮沸腾红油小火锅", "呼呼~ 红油小火锅涮肥牛太香啦！辣得直吐小舌头喵🌶️！", "normal", "pat"),
    ("food", "drink_boba", "🍵 猛吸超大杯波霸奶茶", "吨吨吨~ 珍珠奶茶甜度满分，腮帮子塞得鼓鼓的喵💕！", "normal", "pat"),
    ("food", "eat_dried_fish", "🐟 小鱼干猛嚼碎屑沾脸", "嘎嘣嘎嘣把小鱼干嚼碎，碎屑都沾到脸上啦喵✦", "normal", "pat"),
    ("food", "eat_cake_cream", "🍰 偷舔蛋糕奶油被抓包", "先偷舔一口奶油……被发现了赶紧缩回来喵💦", "normal", "pat"),
    ("food", "eat_icecream", "🍨 挖冰淇淋脑冻结住", "挖一大勺塞进嘴里，脑冻结住了，缓过来再挖一口喵✦", "normal", "pat"),
    ("food", "eat_yogurt_lid", "🥛 舔酸奶盖再倒过来确认", "把盖子舔干净，再翻过来给主人看，嘴边还留着一圈奶渍喵✦", "normal", "pat"),
    # 🎮 玩耍与变身
    ("play", "play_yarn", "🧶 飞扑打滚抓紫色毛线球", "喵呜！毛线球别跑——滚成一颗紫薯猫团子啦✦", "normal", "pat"),
    ("play", "play_box", "📦 钻进纸箱再弹出来", "钻进纸箱只露出大尾巴晃啊晃，再弹出来坐在箱子旁边喵✦", "normal", "pat"),
    ("play", "play_teaser", "🐾 被逗猫棒带着猛扑", "彩虹羽毛左右上下晃，左扑右扑跳起来抓，最后抱着羽毛坐下来喵✦", "normal", "pat"),
    ("play", "play_mirror", "🔍 和镜子里的自己对打", "对着镜子挥爪对打，越打越认真，镜子里的自己突然靠近，吓得后跳坐下喵💦", "normal", "pat"),
    ("play", "play_ghost_eye", "👁️ 鬼眼哈基米", "额头睁开红色第三只眼，红域展开——鬼眼哈基米出没喵✦", "success", "transform"),
    ("play", "play_monitor_perch", "🖥️ 爬上显示器顶端扫尾巴", "爬上显示器顶端蹲好，大尾巴左右扫来扫去喵✦", "normal", "pat"),
    ("play", "play_thanos_snap", "✨ 无限手套打响指", "左爪举起无限手套，六颗宝石亮起，用力打响指，紫色能量和灰化粒子飞散喵✦", "success", "transform"),
    # 🏮 时节与节日
    ("festival", "fest_lion", "🦁 醒狮头贺岁舞狮", "咚咚隆咚锵！哈基米小醒狮给你拜个早年招财进宝喵🧧！", "success", "transform"),
    ("festival", "fest_leaves", "🍂 被金黄秋叶淹没钻出", "噗哈——！落叶堆里长出一只猫耳朵哈基米喵🍂！", "normal", "pat"),
    ("festival", "daily_rain_window", "🌧️ 趴在窗边拍玻璃雨滴", "趴在窗边看着雨，伸出爪子啪嗒啪嗒拍玻璃上的雨滴喵🌧️", "normal", "pat"),
    ("festival", "daily_ice_cup", "❄️ 捞冰块冻得缩手再碰", "从杯子里捞冰块，冻得缩手，再伸出一根手指轻轻碰一下喵❄️", "normal", "pat"),
    # 👗 换装衣橱
    ("costume", "costume_maid", "👗 黑白猫耳女仆装屈膝礼", "欢迎回来，主人大人✦ 猫耳女仆哈基米为您效劳喵💕~", "success", "transform"),
    ("costume", "costume_pajama", "🛌 连体睡衣摔进被子", "穿着猫耳连体睡衣踩着拖鞋走，拖鞋掉了绊一跤，摔进被子再探出头笑喵✦", "normal", "pat"),
    ("costume", "costume_devil", "😈 小恶魔喷火", "顶着小黑角披着暗色蝠翼披风，鼓起脸喷出一小团火，自己也被吓到，再得意地眨眼喵✦", "success", "transform"),
    ("costume", "costume_angel", "😇 天使翅膀飞一圈", "戴着金色光环、长出小白翅膀，拍翅起飞在空中转一圈，再轻轻落地喵✦", "success", "pat"),
    ("costume", "costume_vampire", "🎭 吸血鬼甩披风又捂嘴", "先甩开暗色披风露出小尖牙吓唬人，再捂住嘴眯眼笑喵✦", "normal", "pat"),
    ("costume", "costume_mecha", "🤖 机甲展开再收回", "机械装甲零件咔咔组装到身上摆个姿势，再收回变回原来的衣服喵✦", "success", "transform"),
    ("costume", "costume_bachelor", "🎓 学士帽抛接", "穿着学士服把方帽抛到空中，抬头看着再伸手接住，抱着帽子笑喵✦", "success", "pat"),
]

CATEGORY_TITLES = [
    ("idle_turn", "🐾 待机与转向"),
    ("move_drag", "🏃 移动与拖拽"),
    ("quirks", "😼 小动作（性格）"),
    ("collab", "🐟 猫欺负肥鱼 & AI娘联动"),
    ("food", "🍲 吃什么"),
    ("play", "🎮 玩耍与变身"),
    ("festival", "🏮 时节与节日"),
    ("costume", "👗 换装衣橱"),
]



# 内置性格：id -> (菜单名, 碎碎念台词库)
# 碎碎念本地台词，不走 API，不配图
PERSONALITY_OPTIONS = [
    ("tsundere_scholar", "😤 傲娇学霸"),
    ("soft_clingy", "🥺 软萌粘人"),
    ("snarky", "😼 毒舌吐槽"),
    ("energetic", "✨ 元气开朗"),
]

MUTTER_LINES = {
    "tsundere_scholar": [
        "才、才不是特意陪你写作业的……只是路过喵。",
        "这题这么简单？哼，本学霸早就会了✦",
        "别盯着我看啦……耳朵会热热的。",
        "公式背完了。你呢，进度条走到几了？",
        "咳。夸一句也行……我、我允许你夸。",
        "错题本给我。别丢人，我帮你圈重点喵。",
        "哼，桌面这么乱，学渣现场。",
        "休息五分钟。再偷玩就罚你听我讲高数。",
        "我才没有偷偷看你有没有认真……大概。",
        "答对了？……勉、勉强及格啦。",
        "蓝紫笔记本是我的，不许乱翻。",
        "今晚加练三题。别叫苦，学霸陪练很贵的。",
    ],
    "soft_clingy": [
        "主人～再摸一下耳朵好不好嘛……",
        "我坐这里不吵你，就静静陪着喵。",
        "想你了……可以抱一下尾巴尖吗？",
        "桌上好冷，借你袖口暖暖爪子～",
        "你去哪？我也跟过去，贴贴的那种。",
        "眨眼眨眨眼，你在看我吗✦",
        "困了就靠过来，我当小靠垫。",
        "今天也要亲亲抱抱才有电量喵。",
        "尾巴卷你手腕一下……不重的。",
        "小声碎碎念：最喜欢你啦。",
        "你笑一下我就满血复活～",
        "别走太远，哈基米会小声叫你的。",
    ],
    "snarky": [
        "又在摸鱼？进度条笑出声了喵。",
        "桌面图标比你的计划整齐多了。",
        "喝口水吧，脑子冒烟我可不负责。",
        "这操作……猫都摇头。",
        "报错红成一片，节日气氛挺足。",
        "你点开第十个窗口了，要开窗葬吗？",
        "下班？假的。你只是换了个摸鱼姿势。",
        "夸你一句怕你飘，骂你一句你又脆。",
        "键盘敲那么响，在赶集？",
        "哈基米锐评：今天也是勤奋装忙的一天。",
        "别瞪我，镜子更适合瞪。",
        "行行行你最强，那把 bug 修了再强给我看。",
    ],
    "energetic": [
        "冲鸭✦ 今天也元气满满喵！",
        "哒哒哒～一起把待办清掉吧！",
        "加油加油！哈基米给你打气💕",
        "阳光！奶茶！还有你！完美三角！",
        "伸个懒腰——好！继续开干喵！",
        "任务清一条就蹦一下，算不算奖励？",
        "尾巴转圈圈，好运转过来咯✦",
        "今天笑容加载成功，要复制粘贴吗？",
        "嘿咻！小短腿也要跑出风了！",
        "完成一件事就喊一声『好耶』！",
        "星星都在给你打分，满分预备～",
        "哈基米电池 100%！你也充电一下！",
    ],
}


def _mutter_interval_for(personality: str) -> float:
    """碎碎念间隔：整体约 3 分钟，软萌略勤、傲娇略疏。"""
    if personality == "soft_clingy":
        return random.uniform(150.0, 190.0)
    if personality == "tsundere_scholar":
        return random.uniform(180.0, 230.0)
    if personality == "snarky":
        return random.uniform(170.0, 210.0)
    if personality == "energetic":
        return random.uniform(160.0, 200.0)
    return 180.0


class StarParticle:
    def __init__(self, x, y, vx, vy, size, color, kind="star"):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.size, self.color, self.kind = size, color, kind
        self.life = 1.0
        self.decay = random.uniform(0.65, 1.15)


class DesktopPetWindow(QWidget):
    def __init__(
        self,
        packs: Dict[str, PetPack],
        config: dict,
        on_config_change: Callable[[dict], None],
        on_user_chat: Callable[[str, PetPack], None],
        on_sfx: Callable[[str], None],
        hook_manager,
    ):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.packs, self.config = packs, config
        self.on_config_change, self.on_user_chat = on_config_change, on_user_chat
        self.on_sfx, self.hook_manager = on_sfx, hook_manager

        pid = config.get("current_pet", "hajimi_chibi")
        self.pack: PetPack = packs.get(pid) or next(iter(packs.values()))

        self.base: int = int(config.get("pet_size", 195))
        self.margin: int = 34
        self.box_w = self.box_h = self.base
        self.setFixedSize(self.base + 2 * self.margin, self.base + 2 * self.margin)

        geo = QApplication.primaryScreen().availableGeometry()
        sx, sy = geo.right() - self.width() - 48, geo.bottom() - self.height()
        self.physics = PetPhysics(float(sx), float(sy))
        self.move(int(sx), int(sy))

        self.roam_enabled = bool(config.get("roam_enabled", True))
        self.gravity_enabled = bool(config.get("gravity_enabled", True))
        self.bounce_enabled = bool(config.get("bounce_enabled", False))
        self.life_stream_enabled = bool(config.get("life_stream_enabled", True))
        self.mutter_enabled = bool(config.get("mutter_enabled", False))
        self.personality = str(config.get("personality", "soft_clingy") or "soft_clingy")

        self.auto_state = "idle"
        self.walk_dir = -1
        self._next_auto = time.monotonic() + 7.0
        self._last_touch = time.monotonic()
        self.perf: Optional[str] = None
        self._perf_until = 0.0
        self.tall_locked = False
        self.ai_state: Optional[str] = None
        self._fx: Optional[str] = None
        self._fx_until = 0.0
        self._ai_until = 0.0

        self._next_life_event = time.monotonic() + 180.0
        self._next_talk = time.monotonic() + _mutter_interval_for(self.personality)

        self.visual = "idle"
        self.frame_idx = 0
        self._accum = 0.0
        self._t0 = self._last = time.perf_counter()
        self._particles: List[StarParticle] = []

        self._press: Optional[QPoint] = None
        self._drag_offset = QPoint()
        self._dragging_moved = False

        self.bubble = SpeechBubble()
        self.chat_popup = ChatInputPopup(self._handle_chat_submit)
        self._tray: Optional[QSystemTrayIcon] = None
        self._setup_tray()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        QTimer.singleShot(450, self._greet)

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(self.pack.front_pix.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("哈基米桌宠陪伴中")
        self._tray.setContextMenu(self._build_menu())
        self._tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and self._pat())
        self._tray.show()

    def _greet(self):
        if self.pack.has_track("happy"):
            self.play("happy")
        self._burst("star", 8)
        self.say(self.pack.random_line("greet", "喵呜✦ 超清满血版哈基米来陪你啦！"), 5200, sfx="pat")

    def say(self, text: str, ms: int = 5000, mood: str = "normal", sfx: str = ""):
        self.bubble.show_message(text, duration_ms=ms, mood=mood)
        self.bubble.follow_pet(self.x(), self.y(), self.width())
        if sfx:
            self.on_sfx(sfx)

    def _clear_ai_overlay(self):
        """Immediately tear down thinking / working / waiting overlays."""
        self.ai_state = None
        self._ai_until = 0.0

    def _stop_performance(self):
        """Stop the current sheet and theme FX so only one action remains."""
        self.perf = None
        self._perf_until = 0.0
        self._fx = None
        self._fx_until = 0.0
        self.auto_state = "idle"

    def _toggle_work_overlay(self, state: str, line: str):
        """工作状态 menu: exclusive overlay; second click on the same item turns it off."""
        now = time.monotonic()
        if self.ai_state == state and now < self._ai_until:
            self._reset_to_calm_idle()
            return
        self.apply_external_event(state, line)

    def play(self, name: str, seconds: float = 0.0, exclusive: bool = True):
        self._last_touch = time.monotonic()
        if exclusive:
            self._clear_ai_overlay()
        tr = self.pack.get_track(name)
        if seconds <= 0:
            seconds = max(3.5, tr.duration()) if (tr and not tr.loop) else 6.0
        self.perf = name
        self._perf_until = time.monotonic() + seconds
        self.auto_state = "idle"

    def _touch(self):
        self._last_touch = time.monotonic()
        if self.auto_state == "sleep":
            self.auto_state = "idle"

    def _resolve_visual(self) -> str:
        now = time.monotonic()
        if self.perf and now >= self._perf_until:
            self.perf = None
        if self.ai_state and now >= self._ai_until:
            self.ai_state = None
        if self._fx and now >= self._fx_until:
            self._fx = None

        # 旧版会把 tall_locked 常驻成少女形态并循环播放；现已改为只播一遍
        if self.tall_locked:
            self.tall_locked = False

        if self.physics.is_dragging or (not self.physics.on_ground and abs(self.physics.vy) > 130):
            return "drag" if self.pack.has_track("drag") else "idle"

        if self.perf:
            return self.perf

        if self.ai_state in ("thinking", "working", "waiting"):
            return "idle"

        if now - self._last_touch > 240 and self.pack.has_track("sleep"):
            self.auto_state = "sleep"

        if self.auto_state != "sleep" and now >= self._next_auto:
            move_candidates = [k for k in ("walk", "sneak") if self.pack.has_track(k)]
            if self.roam_enabled and self.auto_state == "idle" and move_candidates and random.random() < 0.42:
                self.auto_state = random.choice(move_candidates)
                self.walk_dir = random.choice([-1, 1])
                self._next_auto = now + random.uniform(3.8, 6.8)
            else:
                self.auto_state = "idle"
                self._next_auto = now + random.uniform(7.0, 14.0)

        if self.auto_state in ("walk", "sneak") and not self.roam_enabled:
            self.auto_state = "idle"

        # 生活流自主随机小剧场演出！
        if self.auto_state == "idle" and self.life_stream_enabled and now >= self._next_life_event:
            self._next_life_event = now + 180.0
            available = [
                row for row in ACTION_CATALOG
                if row[0] in ("idle_turn", "quirks", "collab", "food", "play", "festival", "costume")
                and (row[1] == "back" or self.pack.has_track(row[1]))
            ]
            if available and not (self.ai_state in ("thinking", "working", "waiting") and now < self._ai_until):
                _cat, act_id, _title, line, mood, _sfx = random.choice(available)
                self.play(act_id, 5.5 if act_id == "back" else 0.0)
                if line and not self.bubble.isVisible():
                    self.say(line, 4800, mood)
                return act_id

        return self.auto_state

    def _box_for(self, visual: str) -> Tuple[int, int]:
        if visual == "tall_static" and not self.pack.tall_pix.isNull():
            h = int(round(self.base * 1.62))
            w = int(round(h * self.pack.tall_pix.width() / float(max(1, self.pack.tall_pix.height()))))
            return w, h
        if visual in ("idle", "back") or not self.pack.has_track(visual):
            pix = self.pack.back_pix if visual == "back" else self.pack.front_pix
            if not pix.isNull():
                return int(round(self.base * pix.width() / float(max(1, pix.height())))), self.base
            return self.base, self.base
        tr = self.pack.get_track(visual)
        h = int(round(self.base * tr.height_scale))
        return int(round(h * tr.aspect)), h

    def _apply_geometry(self, bw: int, bh: int):
        if (bw, bh) == (self.box_w, self.box_h):
            return
        old_bottom = self.y() + self.height()
        old_cx = self.x() + self.width() / 2.0
        old_w, old_h = self.width(), self.height()
        self.box_w, self.box_h = bw, bh
        self.setFixedSize(bw + 2 * self.margin, bh + 2 * self.margin)
        nx, ny = old_cx - self.width() / 2.0, float(old_bottom - self.height())
        self.physics.x, self.physics.y = nx, ny
        self.move(int(round(nx)), int(round(ny)))
        if self._press is not None:
            self._drag_offset += QPoint((self.width() - old_w) // 2, self.height() - old_h)

    def _tick(self):
        now = time.perf_counter()
        dt = max(0.001, min(0.05, now - self._last))
        self._last = now

        visual = self._resolve_visual()
        if visual != self.visual:
            self.visual = visual
            self.frame_idx, self._accum = 0, 0.0
        self._apply_geometry(*self._box_for(visual))

        if visual in ("walk", "sneak") and not self.physics.is_dragging and self.physics.on_ground:
            spd = 42.0 if visual == "sneak" else 68.0
            self.physics.vx = self.walk_dir * spd
            self.physics.facing_right = self.walk_dir > 0

        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        bounds = (
            geo.left() - self.margin + 6,
            geo.top() - self.margin + 6,
            geo.right() + self.margin - 6,
            geo.bottom() + self.margin - 4,
        )
        ev = self.physics.step(
            dt,
            bounds,
            self.width(),
            self.height(),
            gravity_enabled=self.gravity_enabled,
            bounce_enabled=self.bounce_enabled,
        )
        if ev == "wall_hit" and visual in ("walk", "sneak"):
            self.walk_dir *= -1

        ix, iy = int(round(self.physics.x)), int(round(self.physics.y))
        if (ix, iy) != (self.x(), self.y()):
            self.move(ix, iy)
        self.bubble.follow_pet(self.x(), self.y(), self.width())

        tr = self.pack.get_track(visual) if visual not in ("idle", "back", "tall_static") else None
        if tr:
            self._accum += dt * tr.fps
            if self._accum >= 1.0:
                k = int(self._accum)
                self._accum -= k
                self.frame_idx += k

        if random.random() < 0.055 and visual not in ("sleep", "error"):
            cx = self.width() / 2 + random.uniform(-self.box_w * 0.34, self.box_w * 0.34)
            cy = self.height() * 0.55 + random.uniform(-self.box_h * 0.3, self.box_h * 0.2)
            col = QColor(255, 218, 105) if random.random() < 0.5 else QColor(195, 155, 255)
            self._particles.append(StarParticle(cx, cy, 0, -18, random.uniform(5, 8), col))
        elif visual == "sleep" and random.random() < 0.04:
            p = StarParticle(self.width() * 0.62, self.height() * 0.3, 12, -22, 11, QColor(180, 195, 255), "zzz")
            p.decay = 0.45
            self._particles.append(p)

        alive = []
        for p in self._particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.life -= p.decay * dt
            if p.life > 0.02:
                alive.append(p)
        self._particles = alive[-40:]

        m = time.monotonic()
        if m >= self._next_talk:
            self._next_talk = m + _mutter_interval_for(self.personality)
            busy = bool(self.perf) or bool(self._fx) or (
                self.ai_state in ("thinking", "working", "waiting") and m < self._ai_until
            )
            if (
                self.mutter_enabled
                and not busy
                and visual in ("idle", "walk", "sneak")
                and not self.bubble.isVisible()
            ):
                bank = MUTTER_LINES.get(self.personality) or MUTTER_LINES["soft_clingy"]
                line = random.choice(bank)
                if line:
                    self.say(line, 4800)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        t = time.perf_counter() - self._t0
        cx = self.width() / 2.0
        foot = self.height() - self.margin

        if not self.physics.is_dragging and self.physics.on_ground:
            sw = min(self.box_w, self.base) * 0.40 * self.physics.scale_x
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(18, 12, 36, 75))
            p.drawEllipse(QPointF(cx, foot - 3), sw * 0.5, 5.5)

        p.save()
        if self.physics.is_dragging:
            pivot = foot - self.box_h * 0.78
            p.translate(cx, pivot)
            p.rotate(self.physics.tilt_deg * 0.55)
            p.scale(self.physics.scale_x, self.physics.scale_y)
            p.translate(0, foot - pivot)
        else:
            p.translate(cx, foot)
            p.rotate(self.physics.tilt_deg * 0.28)
            p.scale(self.physics.scale_x, self.physics.scale_y)

        if self.visual in ("idle", "back", "tall_static"):
            pix = (
                self.pack.tall_pix
                if self.visual == "tall_static"
                else (self.pack.back_pix if self.visual == "back" else self.pack.front_pix)
            )
            self._draw_static(p, t, pix)
        else:
            tr = self.pack.get_track(self.visual)
            if tr:
                flip = self.physics.facing_right if self.visual in ("walk", "sneak") else False
                pix = tr.get_frame(self.frame_idx, flip)
                p.drawPixmap(
                    QRectF(-self.box_w / 2.0, -self.box_h, self.box_w, self.box_h),
                    pix,
                    QRectF(0, 0, pix.width(), pix.height()),
                )
        p.restore()

        self._draw_overlays(p, t, cx)
        for q in self._particles:
            c = QColor(q.color)
            c.setAlpha(int(255 * max(0.0, min(1.0, q.life))))
            if q.kind == "heart":
                self._heart(p, q.x, q.y, q.size, c)
            elif q.kind == "zzz":
                p.setPen(c)
                p.setFont(QFont("Segoe UI", int(q.size), QFont.Bold))
                p.drawText(QPointF(q.x, q.y), "Z")
            else:
                self._star(p, q.x, q.y, q.size, c, t * 1.4)

    def _draw_static(self, p: QPainter, t: float, pix: QPixmap):
        if pix.isNull():
            return
        breath = math.sin(t * 2.2)
        sy = 1.0 + 0.011 * breath
        sx = 1.0 - 0.005 * breath
        h = self.box_h * sy
        w = h * pix.width() / float(max(1, pix.height())) * (sx / sy)
        p.drawPixmap(QRectF(-w / 2.0, -h, w, h), pix, QRectF(0, 0, pix.width(), pix.height()))

    def _draw_overlays(self, p: QPainter, t: float, cx: float):
        top = self.margin + 8
        st = self.ai_state
        if st == "thinking":
            orbit_cx, orbit_cy = cx, top + 26
            rx, ry = max(46.0, self.box_w * 0.34), 32.0
            p.setPen(QPen(QColor(255, 210, 120, 90), 1.6, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(orbit_cx, orbit_cy), rx, ry)
            colors = (
                QColor(255, 110, 170, 245),
                QColor(255, 215, 85, 245),
                QColor(180, 140, 255, 245),
                QColor(125, 220, 255, 245),
                QColor(255, 160, 90, 245),
            )
            n = len(colors)
            for i, col in enumerate(colors):
                a = t * 6.2 + i * (math.tau / n)
                r = 9 + 5 * (0.5 + 0.5 * math.sin(t * 7.4 + i))
                for k in range(1, 4):
                    ta = a - k * 0.28
                    ghost = QColor(col)
                    ghost.setAlpha(90 - k * 22)
                    self._star(
                        p,
                        orbit_cx + math.cos(ta) * rx,
                        orbit_cy + math.sin(ta) * ry,
                        r * (1.0 - k * 0.2),
                        ghost,
                        t * 3.4 + i,
                    )
                self._star(
                    p,
                    orbit_cx + math.cos(a) * rx,
                    orbit_cy + math.sin(a) * ry,
                    r,
                    col,
                    t * 3.6 + i,
                )
            self._star(
                p,
                orbit_cx,
                orbit_cy,
                7 + 3 * math.sin(t * 8.5),
                QColor(255, 245, 190, 220),
                t * 7,
            )
        elif st == "working":
            pw, ph = self.box_w * 0.82, self.box_h * 0.50
            px = cx - pw / 2
            py = self.height() - self.margin - self.box_h * 0.62 + math.sin(t * 3.2) * 2
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(80, 180, 255, 42))
            p.drawRoundedRect(QRectF(px - 7, py - 7, pw + 14, ph + 14), 11, 11)
            p.setPen(QPen(QColor(120, 210, 255, 235), 2.1))
            p.setBrush(QColor(10, 18, 46, 220))
            p.drawRoundedRect(QRectF(px, py, pw, ph), 8, 8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(40, 70, 130, 180))
            p.drawRoundedRect(QRectF(px, py, pw, 16), 8, 8)
            p.fillRect(QRectF(px, py + 8, pw, 8), QColor(40, 70, 130, 180))
            p.setPen(QColor(170, 235, 255))
            p.setFont(QFont("Microsoft YaHei UI", 7, QFont.Bold))
            p.drawText(QRectF(px + 8, py + 1, pw - 16, 14), Qt.AlignVCenter | Qt.AlignLeft, "Hajimi IDE  ● LIVE")
            scan_y = py + 18 + (ph - 24) * ((t * 0.42) % 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(120, 220, 255, 40))
            p.drawRect(QRectF(px + 2, scan_y, pw - 4, 7))
            snippets = (
                "def chase_yarn():",
                "    while True:",
                "        think()",
                "        pounce()",
                "        nyan += 1",
                "return '喵'",
            )
            rows = len(snippets)
            typed = int((t * 16) % (rows * 16 + 8))
            active = min(rows - 1, typed // 4)
            for row, text in enumerate(snippets):
                ly = py + 24 + row * ((ph - 32) / max(1, rows - 1))
                p.setPen(QColor(90, 130, 175, 200))
                p.setFont(QFont("Microsoft YaHei UI", 6))
                p.drawText(QPointF(px + 6, ly), f"{row + 1:02d}")
                shown = min(len(text), max(0, typed - row * 3))
                col = QColor(120, 245, 195, 235) if row % 2 == 0 else QColor(205, 175, 255, 235)
                p.setPen(col)
                p.setFont(QFont("Microsoft YaHei UI", 7))
                p.drawText(QPointF(px + 22, ly), text[:shown])
                if row == active and int(t * 3.2) % 2 == 0:
                    fm = p.fontMetrics()
                    cw = fm.horizontalAdvance(text[:shown])
                    p.setPen(QPen(QColor(255, 230, 120), 2))
                    p.drawLine(QPointF(px + 23 + cw, ly - 8), QPointF(px + 23 + cw, ly + 2))
            p.setPen(QPen(QColor(90, 230, 255, 230), 2))
            for ox, oy, dx, dy in (
                (px + 3, py + 3, 8, 8),
                (px + pw - 3, py + 3, -8, 8),
                (px + 3, py + ph - 3, 8, -8),
                (px + pw - 3, py + ph - 3, -8, -8),
            ):
                p.drawLine(QPointF(ox, oy), QPointF(ox + dx, oy))
                p.drawLine(QPointF(ox, oy), QPointF(ox, oy + dy))
            spark_x = px + 10 + (pw - 20) * ((t * 1.8) % 1.0)
            self._star(p, spark_x, py + ph + 3, 5.5 + 1.5 * math.sin(t * 14), QColor(255, 210, 90, 210), t * 5)
        elif st == "waiting":
            by = top + math.sin(t * 5.5) * 4.5
            badge = QRectF(cx + self.box_w * 0.22, by - 6, 28, 28)
            p.setPen(QPen(QColor(255, 215, 90), 2.0))
            p.setBrush(QColor(42, 28, 74, 235))
            p.drawEllipse(badge)
            p.setPen(QColor(255, 225, 110))
            p.setFont(QFont("Microsoft YaHei UI", 12, QFont.Bold))
            p.drawText(badge, Qt.AlignCenter, "?")
        self._draw_theme_fx(p, t, cx)

    def _play_theme(self, kind: str, line: str, mood: str = "normal", sfx: str = "", seconds: float = 6.5):
        """只播该主题自己的轨道；没有独立素材时用专属特效，绝不借用欢呼/睡觉等其它动作。"""
        self.tall_locked = False
        self._clear_ai_overlay()
        self.perf = None
        self._touch()
        self._fx = kind
        self._fx_until = time.monotonic() + seconds
        if self.pack.has_track(kind):
            self.play(kind, seconds)
        burst = "heart" if kind in ("mood_shy", "fest_birthday", "fest_spring") else "star"
        self._burst(burst, 12 if kind in ("balance_rich", "fest_birthday") else 8)
        if hasattr(self.physics, "trigger_boing"):
            if kind in ("balance_low", "mood_sad"):
                self.physics.trigger_boing(0.08)
            elif kind in ("fest_birthday", "balance_rich", "fest_spring"):
                self.physics.trigger_boing(0.16)
        self.say(line, 5000, mood, sfx)

    def _draw_theme_fx(self, p: QPainter, t: float, cx: float):
        if not self._fx or time.monotonic() >= self._fx_until:
            return
        kind = self._fx
        foot = self.height() - self.margin
        if kind in ("fest_spring", "fest_christmas", "fest_moon", "fest_birthday", "balance_low", "balance_ok", "balance_rich"):
            n = 10
            for i in range(n):
                x = cx + ((i / max(1, n - 1)) - 0.5) * self.box_w * 1.15
                y = (self.margin + 8 + (t * (28 + i * 7) + i * 17) % (self.box_h + 36))
                if kind == "fest_spring":
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(220, 40, 50, 220))
                    p.drawEllipse(QPointF(x, y), 5, 7)
                    p.setBrush(QColor(255, 210, 80, 230))
                    p.drawEllipse(QPointF(x, y - 4), 2.2, 2.2)
                elif kind == "fest_christmas":
                    p.setPen(QColor(220, 245, 255, 210))
                    p.setFont(QFont("Microsoft YaHei UI", 8))
                    p.drawText(QPointF(x - 4, y), "*")
                elif kind == "fest_moon":
                    if i == 0:
                        p.setPen(QPen(QColor(255, 230, 150, 200), 2))
                        p.setBrush(QColor(255, 236, 170, 230))
                        p.drawEllipse(QPointF(cx + self.box_w * 0.28, self.margin + 22), 16, 16)
                        p.setBrush(QColor(18, 16, 40, 230))
                        p.drawEllipse(QPointF(cx + self.box_w * 0.28 + 6, self.margin + 18), 11, 11)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(255, 230, 160, 160))
                    p.drawEllipse(QPointF(x, y), 2.4, 2.4)
                elif kind == "fest_birthday":
                    pal = (QColor(255, 110, 170, 230), QColor(120, 210, 255, 230), QColor(255, 215, 90, 230), QColor(160, 255, 170, 230))
                    p.setPen(Qt.NoPen)
                    p.setBrush(pal[i % 4])
                    p.drawRoundedRect(QRectF(x - 3, y - 2, 6, 4), 1, 1)
                else:
                    pal = (QColor(255, 215, 90, 230), QColor(255, 180, 60, 230), QColor(230, 50, 50, 220))
                    col = pal[0] if kind == "balance_ok" else (pal[2] if kind == "balance_low" else pal[i % 2])
                    p.setPen(QPen(QColor(180, 140, 40, 230), 1))
                    p.setBrush(col)
                    p.drawEllipse(QPointF(x, y), 5.5, 5.5)
                    p.setPen(QColor(80, 50, 10, 230))
                    p.setFont(QFont("Microsoft YaHei UI", 6, QFont.Bold))
                    p.drawText(QRectF(x - 6, y - 5, 12, 10), Qt.AlignCenter, "¥")
            if kind == "balance_low":
                p.setPen(QPen(QColor(255, 80, 80, 230), 2))
                p.setBrush(QColor(60, 16, 24, 220))
                badge = QRectF(cx - 28, self.margin + 4 + math.sin(t * 8) * 3, 56, 20)
                p.drawRoundedRect(badge, 6, 6)
                p.setPen(QColor(255, 210, 210))
                p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Bold))
                p.drawText(badge, Qt.AlignCenter, "余额告急")
            elif kind == "balance_ok":
                p.setPen(QPen(QColor(120, 210, 160, 230), 2))
                p.setBrush(QColor(20, 48, 36, 220))
                badge = QRectF(cx - 28, self.margin + 4, 56, 20)
                p.drawRoundedRect(badge, 6, 6)
                p.setPen(QColor(200, 255, 220))
                p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Bold))
                p.drawText(badge, Qt.AlignCenter, "刚好够花")
            elif kind == "balance_rich":
                p.setPen(QColor(255, 230, 120))
                p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
                p.drawText(QRectF(cx - 50, self.margin + 2, 100, 18), Qt.AlignCenter, "暴富啦✦")
        elif kind == "mood_shy":
            blush = QColor(255, 110, 150, int(140 + 50 * math.sin(t * 5)))
            p.setPen(Qt.NoPen)
            p.setBrush(blush)
            cheek_y = foot - self.box_h * 0.42
            p.drawEllipse(QPointF(cx - self.box_w * 0.22, cheek_y), 10, 6)
            p.drawEllipse(QPointF(cx + self.box_w * 0.22, cheek_y), 10, 6)
            paw = QColor(255, 180, 200, 220)
            p.setBrush(paw)
            cover_y = foot - self.box_h * 0.36 + math.sin(t * 3) * 2
            p.drawEllipse(QPointF(cx - 8, cover_y), 11, 8)
            p.drawEllipse(QPointF(cx + 8, cover_y), 11, 8)
            p.setPen(QColor(255, 140, 170, 230))
            p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Bold))
            p.drawText(QPointF(cx + self.box_w * 0.20, self.margin + 18), "///")
        elif kind == "mood_tsundere":
            p.setPen(QColor(255, 170, 200, 230))
            p.setFont(QFont("Microsoft YaHei UI", 11, QFont.Bold))
            p.drawText(QPointF(cx + self.box_w * 0.22, self.margin + 22 + math.sin(t * 4) * 3), "哼!")
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 200, 210, int(120 + 80 * abs(math.sin(t * 6)))))
            for i in range(3):
                p.drawEllipse(QPointF(cx + self.box_w * 0.16 + i * 6, self.margin + 10 - (t * 20 + i * 8) % 16), 3 + i, 3 + i)
        elif kind == "mood_sad":
            for i in range(3):
                x = cx + (-10 + i * 10)
                y = foot - self.box_h * 0.55 + (t * 30 + i * 12) % 36
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(140, 200, 255, 220))
                p.drawEllipse(QPointF(x, y), 2.6, 4.2)
            p.setPen(QColor(160, 190, 230, 230))
            p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Bold))
            p.drawText(QRectF(cx - 40, self.margin + 4, 80, 16), Qt.AlignCenter, "……")
        elif kind == "mood_sleepy":
            p.setPen(QColor(180, 195, 255, 230))
            p.setFont(QFont("Microsoft YaHei UI", 11, QFont.Bold))
            for i, ch in enumerate("ZzZ"):
                p.drawText(QPointF(cx + self.box_w * 0.18 + i * 8, self.margin + 16 + i * 7 - math.sin(t * 3 + i) * 4), ch)
            p.setPen(QColor(200, 210, 255, 200))
            p.setFont(QFont("Microsoft YaHei UI", 8))
            p.drawText(QRectF(cx - 36, foot - 16, 72, 14), Qt.AlignCenter, "哈啊…")

    @staticmethod
    def _star(p, cx, cy, r, color, rot=0.0):

        path = QPainterPath()
        for i in range(8):
            a = rot + i * math.pi / 4 - math.pi / 2
            rr = r if i % 2 == 0 else r * 0.28
            pt = QPointF(cx + math.cos(a) * rr, cy + math.sin(a) * rr)
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        path.closeSubpath()
        p.fillPath(path, color)

    @staticmethod
    def _heart(p, cx, cy, s, color):
        path = QPainterPath()
        for d in range(0, 360, 15):
            r = math.radians(d)
            x = 16 * math.sin(r) ** 3
            y = -(13 * math.cos(r) - 5 * math.cos(2 * r) - 2 * math.cos(3 * r) - 2 * math.cos(4 * r))
            pt = QPointF(cx + x * s / 18, cy + y * s / 18)
            path.moveTo(pt) if d == 0 else path.lineTo(pt)
        path.closeSubpath()
        p.fillPath(path, color)

    def _burst(self, kind="star", n=6):
        cx, cy = self.width() / 2.0, self.height() * 0.42
        pal = [QColor(255, 218, 95), QColor(255, 118, 175), QColor(182, 145, 255), QColor(125, 205, 255)]
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(28, 82)
            col = QColor(255, 115, 160) if kind == "heart" else random.choice(pal)
            self._particles.append(
                StarParticle(
                    cx + random.uniform(-24, 24),
                    cy + random.uniform(-20, 20),
                    math.cos(a) * v,
                    math.sin(a) * v - 32,
                    random.uniform(7.5, 13),
                    col,
                    kind,
                )
            )

    def apply_external_event(self, state: str, text: str = "", speak: bool = False):
        self._touch()
        mood, sfx = "normal", ""
        if state == "error":
            if not self.tall_locked and self.pack.has_track("error"):
                self.play("error")
            mood, sfx = "error", ("angry" if speak else "")
        elif state == "success":
            if not self.tall_locked and self.pack.has_track("happy"):
                self.play("happy")
            self._burst("star", 9)
            mood, sfx = "success", ("pat" if speak else "")
        elif state in ("thinking", "working", "waiting"):
            self.tall_locked = False
            self._stop_performance()
            self.ai_state = state
            self._ai_until = time.monotonic() + 45
            mood = "working"
        elif self.pack.has_track(state):
            self.tall_locked = False
            self.play(state)
        else:
            self.ai_state = None
        if text:
            self.say(text, 4600, mood, sfx)

    def _handle_chat_submit(self, text: str):
        self.tall_locked = False
        self._stop_performance()
        self.ai_state = "thinking"
        self._ai_until = time.monotonic() + 25
        self.say("✦ 正在开动小猫脑筋思考中…", 10000, "working")
        self.on_user_chat(text, self.pack)

    def on_llm_reply(self, reply: str, angry: bool = False):
        self.ai_state = None
        if angry:
            if not self.tall_locked and self.pack.has_track("error"):
                self.play("error")
            self.say(reply, 6500, "error", "angry")
        else:
            if not self.tall_locked:
                if any(k in reply for k in ("火锅", "饭", "吃")) and self.pack.has_track("eat_hotpot"):
                    self.play("eat_hotpot")
                elif self.pack.has_track("happy"):
                    self.play("happy")
            self._burst("heart", 6)
            self.say(reply, 6500, "normal", "pat")

    def trigger_catalog_action(self, act_id: str, line: str, mood: str, sfx: str):
        self.tall_locked = False
        self._clear_ai_overlay()
        if act_id in ("walk", "sneak"):
            self.roam_enabled = True
            self.auto_state = act_id
            self._next_auto = time.monotonic() + 8.0
            self.perf = None
        elif act_id == "back":
            self.play("back", 6.0)
        else:
            self.play(act_id)
        if mood == "success" or act_id.startswith("collab"):
            self._burst("star", 9)
        self.say(line, 5000, mood, sfx)

    def _pat(self):
        self._touch()
        self.physics.trigger_boing(0.14)
        self._burst("heart", 6)
        if not self.tall_locked and not (self.perf or "").startswith(("bully", "collab", "fest", "costume")):
            if self.pack.has_track("happy"):
                self.play("happy")
        self.say(self.pack.random_line("pat", "呼噜噜~ 最喜欢被摸头啦喵✦"), 4200, sfx="pat")

    def mousePressEvent(self, e):
        self._touch()
        if e.button() == Qt.LeftButton:
            self._press = e.globalPosition().toPoint()
            self._drag_offset = self._press - self.frameGeometry().topLeft()
            self._dragging_moved = False
        elif e.button() == Qt.RightButton:
            self._build_menu().exec(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton) or self._press is None:
            return
        cur = e.globalPosition().toPoint()
        if not self._dragging_moved and (cur - self._press).manhattanLength() > 6:
            self._dragging_moved = True
            if not self.tall_locked:
                self.perf = None
            self.physics.start_drag(float(self.x()), float(self.y()))
            self.say(self.pack.random_line("drag", "喵哇——飞起来啦！"), 3000, sfx="drag")
        if self._dragging_moved:
            tgt = cur - self._drag_offset
            shook = self.physics.update_drag(float(tgt.x()), float(tgt.y()))
            self.move(tgt)
            self.bubble.follow_pet(self.x(), self.y(), self.width())
            if shook:
                self.say(self.pack.random_line("shake_angry", "哈——！！！💢 别晃啦喵！！"), 4500, "error", "angry")
                self._shaken = True

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press is None:
            return
        if self._dragging_moved:
            self.physics.end_drag()
            if getattr(self, "_shaken", False):
                self._shaken = False
                if not self.tall_locked and self.pack.has_track("error"):
                    self.play("error")
        else:
            self._pat()
        self._press = None
        self._dragging_moved = False

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._touch()
            self.chat_popup.popup_near(self.x(), self.y(), self.width(), self.height())

    # ---------------- dsh-pet 同款分级右键菜单 ----------------
    def _build_menu(self) -> QMenu:
        menu_font = QFont("Microsoft YaHei UI")
        menu_font.setFamilies(["Microsoft YaHei UI", "Segoe UI Emoji", "Segoe UI Symbol"])
        menu_font.setPixelSize(13)

        m = QMenu(self)
        m.setFont(menu_font)
        m.setStyleSheet(
            """
            QMenu {
                background-color: #21193B;
                color: #F5F3FF;
                border: 1.5px solid #8B5CF6;
                border-radius: 10px;
                padding: 6px;
                font-size: 13px;
            }
            QMenu::item {
                padding: 6px 24px 6px 14px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background-color: #6D28D9;
            }
            QMenu::separator {
                height: 1px;
                background: rgba(167, 139, 250, 70);
                margin: 4px 8px;
            }
            """
        )

        m.addAction("💬 喂话聊天（双击桌宠）").triggered.connect(
            lambda: self.chat_popup.popup_near(self.x(), self.y(), self.width(), self.height())
        )
        m.addSeparator()

        # 按 dsh-pet 的各大分类生成二级菜单（自动隐藏暂未生成素材的空分类）
        for cat_id, cat_title in CATEGORY_TITLES:
            cat_rows = [
                (act_id, title, line, mood, sfx)
                for r_cat, act_id, title, line, mood, sfx in ACTION_CATALOG
                if r_cat == cat_id and (act_id == "back" or self.pack.has_track(act_id))
            ]
            has_special = cat_id in ("idle_turn", "play")
            if not cat_rows and not has_special:
                continue

            sub = m.addMenu(cat_title)
            sub.setFont(menu_font)
            if cat_id == "idle_turn":
                idle_act = sub.addAction("✦ 1.5K 超清呼吸待机（默认）")
                idle_act.triggered.connect(self._reset_to_calm_idle)

            if cat_id == "play":
                sub.addAction("✨ 星芒变身：少女形态（播完自动变回小只）").triggered.connect(self._play_tall_once)
                if cat_rows:
                    sub.addSeparator()

            for act_id, title, line, mood, sfx in cat_rows:
                a = sub.addAction(title)
                a.triggered.connect(
                    lambda _c=False, i=act_id, ln=line, md=mood, sf=sfx: self.trigger_catalog_action(i, ln, md, sf)
                )

            if cat_id == "festival":
                # 春节是作揖发红包，和「醒狮舞」不是同一个动作
                extras = [
                    ("fest_spring", "🧧 春节作揖发红包", "作个揖，红包拿来！哈基米给你拜年啦喵🧧！", "success", "transform"),
                    ("fest_christmas", "🎄 圣诞堆雪花转圈", "叮叮当~ 下雪啦！哈基米给你踩出一圈小脚印喵🎄！", "success", "pat"),
                    ("fest_moon", "🥮 中秋抱月饼望月", "月儿圆圆，这块蛋黄酥月饼先给主人咬一口喵🥮！", "normal", "pat"),
                    ("fest_birthday", "🎂 生日吹蜡烛许愿", "许个愿吧主人✦ 哈基米唱得可能跑调但很认真喵🎂！", "success", "pat"),
                ]
                have = {row[0] for row in cat_rows}
                for kind, title, line, mood, sfx in extras:
                    if kind in have:
                        continue
                    sub.addAction(title).triggered.connect(
                        lambda _c=False, k=kind, ln=line, md=mood, sf=sfx: self._play_theme(k, ln, md, sf)
                    )

        mood_menu = m.addMenu("💕 心情")
        mood_menu.setFont(menu_font)
        # 不再放「开心欢呼」，以免和「高举双手欢呼蹦跳」重复
        for kind, title, line, mood, sfx in (
            ("mood_tsundere", "😤 傲娇哼一声", "才、才不是特意来陪你的呢……哼！", "normal", ""),
            ("mood_shy", "😳 害羞捂脸", "呜哇被看光了啦……耳朵都热热的喵///", "normal", ""),
            ("mood_sad", "🥺 委屈掉小珍珠", "主人是不是把哈基米忘掉了呀……咕哝咕哝。", "normal", ""),
            ("mood_sleepy", "😴 犯困打哈欠", "哈啊——再让我眯五分钟就好……还不栽倒。", "normal", ""),
            ("mood_jealous", "😾 吃醋按住鼠标把脸扭开", "哼！不准点别人……爪子按住鼠标，脸扭到一边继续鼓着嘴喵💢", "normal", ""),
            ("mood_nuzzle", "🥺 头顶屏幕求关注再四脚朝天", "用头轻轻顶屏幕求关注……没反应就四脚朝天等摸喵🥺", "normal", "pat"),
            ("mood_startle", "🙀 被响声吓到躲起来再探头", "咚？！吓得躲到一边，再偷偷探出半个脑袋喵💦", "normal", ""),
        ):
            mood_menu.addAction(title).triggered.connect(
                lambda _c=False, k=kind, ln=line, md=mood, sf=sfx: self._play_theme(k, ln, md, sf)
            )

        bal_menu = m.addMenu("💰 余额档位")
        bal_menu.setFont(menu_font)
        for kind, title, line, mood, sfx in (
            ("balance_low", "🚨 余额告急", "钱包灯在闪！小鱼干库存告急，该开饭了喵💦！", "error", "angry"),
            ("balance_ok", "🐟 余额够花", "嗯哼，这个月小鱼干刚刚好，安心摸鱼喵✦", "normal", "pat"),
            ("balance_rich", "💎 余额暴富", "发财啦！！金币雨砸下来，本猫要去买超大杯奶茶喵✦", "success", "transform"),
            ("balance_piggybank", "🏦 塞进存钱罐摇一摇抱紧", "把硬币一枚枚塞进猫咪存钱罐，装满后抱起来摇一摇，再紧紧抱着蹭一下喵✦", "success", "pat"),
            ("balance_kline", "📈 对着K线先捂脸再指着回升", "对着红K线双手捂脸很难过，曲线突然拉升变绿，眼睛睁大指着屏幕：涨了喵✦", "success", "pat"),
            ("balance_gold_chain", "💰 大金链滑掉再尴尬捡起", "先把大金链戴在胸口炫耀，链子滑下来砸到地上，再跪下去尴尬地捡起来喵💦", "normal", "pat"),
        ):
            bal_menu.addAction(title).triggered.connect(
                lambda _c=False, k=kind, ln=line, md=mood, sf=sfx: self._play_theme(k, ln, md, sf)
            )

        work_menu = m.addMenu("💻 工作状态")
        work_menu.setFont(menu_font)
        work_menu.addAction("🧠 思考星芒旋转").triggered.connect(
            lambda: self._toggle_work_overlay("thinking", "✦ 正在高速运转猫猫大脑思考中…")
        )
        work_menu.addAction("✍️ 全息面板敲代码").triggered.connect(
            lambda: self._toggle_work_overlay("working", "✍️ 本天才学霸猫娘正在狂飙代码喵！")
        )
        for kind, title, line, mood, sfx in (
            ("work_code_fix", "🛠️ 报错修好再举手成功", "报错红红的……修好啦！举手宣布成功喵✦", "success", "pat"),
            ("work_progress_bar", "📊 进度条卡在99%再拍屏", "卡在百分之九十九了！拍拍屏幕催它动一动喵💢", "normal", ""),
            ("work_window_pile", "🗂️ 窗口堆成小山再钻出来", "窗口堆成小山把猫埋住……再从缝里钻出来喵💦", "normal", "pat"),
            ("work_overtime_nap", "⌨️ 加班磕到键盘再装没事", "加班加点……诶磕到键盘了，咳咳我没事我没事喵", "normal", ""),
            ("work_slacking", "🐟 开会装乖人走就摸鱼", "开会时装乖巧……人一走立刻摸鱼喵🐟", "normal", "pat"),
        ):
            work_menu.addAction(title).triggered.connect(
                lambda _c=False, k=kind, ln=line, md=mood, sf=sfx: self._play_theme(k, ln, md, sf)
            )
        work_menu.addSeparator()
        hk = work_menu.addAction("🔗 联动 Antigravity 实时工作状态")
        hk.setCheckable(True)
        hk.setChecked(self.hook_manager.is_installed())
        hk.triggered.connect(self._toggle_hook)

        m.addSeparator()

        size_menu = m.addMenu("📏 宠物尺寸档位")
        size_menu.setFont(menu_font)
        for label, sz in [("小巧 (155)", 155), ("标准超清 (195)", 195), ("大只超清 (240)", 240), ("超大展示 (290)", 290)]:
            a = size_menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(abs(self.base - sz) < 16)
            a.triggered.connect(lambda _c=False, s=sz: self._set_size(s))

        life_act = m.addAction("🎭 自动随机演生活流小短剧")
        life_act.setCheckable(True)
        life_act.setChecked(self.life_stream_enabled)
        life_act.triggered.connect(lambda c: self._set_cfg("life_stream_enabled", c))

        roam_act = m.addAction("🚶 允许自动左右散步")
        roam_act.setCheckable(True)
        roam_act.setChecked(self.roam_enabled)
        roam_act.triggered.connect(lambda c: self._set_cfg("roam_enabled", c))

        grav_act = m.addAction("🍎 开启重力下落（关闭可任意悬停）")
        grav_act.setCheckable(True)
        grav_act.setChecked(self.gravity_enabled)
        grav_act.triggered.connect(lambda c: self._set_cfg("gravity_enabled", c))

        bounce_act = m.addAction("🎾 碰到边缘弹跳")
        bounce_act.setCheckable(True)
        bounce_act.setChecked(self.bounce_enabled)
        bounce_act.triggered.connect(lambda c: self._set_cfg("bounce_enabled", c))

        mutter_menu = m.addMenu("💬 碎碎念")
        mutter_menu.setFont(menu_font)
        mutter_act = mutter_menu.addAction("开启碎碎念（本地台词，不配图）")
        mutter_act.setCheckable(True)
        mutter_act.setChecked(self.mutter_enabled)
        mutter_act.triggered.connect(lambda c: self._set_cfg("mutter_enabled", c))
        mutter_menu.addSeparator()
        for pid, title in PERSONALITY_OPTIONS:
            a = mutter_menu.addAction(title)
            a.setCheckable(True)
            a.setChecked(self.personality == pid)
            a.triggered.connect(lambda _c=False, p=pid: self._set_personality(p))

        sfx_act = m.addAction("🔔 开启互动短音效")
        sfx_act.setCheckable(True)
        sfx_act.setChecked(bool(self.config.get("tts_enabled", True)))
        sfx_act.triggered.connect(lambda c: self._set_cfg("tts_enabled", c))

        m.addSeparator()
        m.addAction("⚙️ 大模型 API 与模型设置...").triggered.connect(self._open_settings)
        m.addAction("❌ 先去休息（退出）").triggered.connect(QApplication.instance().quit)
        return m

    def _reset_to_calm_idle(self):
        self.tall_locked = False
        self._stop_performance()
        self._clear_ai_overlay()
        self.say("✦ 乖巧站好陪着你喵~", 3800)

    def _play_tall_once(self):
        self.tall_locked = False
        self._clear_ai_overlay()
        self._touch()
        if self.pack.has_track("tall"):
            self.play("tall")
        self._burst("star", 16)
        self.say("✦ 星芒变身！看完这一下就变回小只喵~", 5200, "success", "transform")

    def _set_cfg(self, key: str, val):
        self.config[key] = val
        if hasattr(self, key):
            setattr(self, key, val)
        if key == "gravity_enabled" and not val:
            # 关掉重力时清掉残余下落速度，停在当前高度，而不是继续滑到桌底
            self.physics.vy = 0.0
        self.on_config_change(self.config)

    def _set_personality(self, personality: str):
        if personality not in MUTTER_LINES:
            personality = "soft_clingy"
        self.personality = personality
        self.config["personality"] = personality
        self._next_talk = time.monotonic() + _mutter_interval_for(personality)
        self.on_config_change(self.config)
        label = next((t for pid, t in PERSONALITY_OPTIONS if pid == personality), personality)
        self.say("✦ 切换性格：" + label + " 喵~", 3800, "success")

    def _set_size(self, sz: int):
        self.base = sz
        self.box_w = self.box_h = -1
        self._set_cfg("pet_size", sz)

    def _toggle_hook(self, checked: bool):
        ok, msg = self.hook_manager.set_enabled(checked)
        self.say(msg, 5200, "success" if ok else "error")

    def _open_settings(self):
        SettingsDialog(self.config, self._save_settings, self).exec()

    def _save_settings(self, cfg: dict):
        self.config.update(cfg)
        self.on_config_change(self.config)
        self.say("✦ 设置已保存生效喵~", mood="success", sfx="pat")
