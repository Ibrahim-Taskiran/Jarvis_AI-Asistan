"""
ui/window.py - JARVIS PyQt6 Modern HUD Arayüzü
Sürekli üstte duran, modern neon yeşil-mavi renk şemasına sahip,
çerçevesiz, sürükleyebilir ve çift modlu (ses + metin) durum penceresi.
"""

import math
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMenu, QTextBrowser, QSystemTrayIcon
)
from PyQt6.QtCore import Qt, QPoint, QPointF, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QPainter, QColor, QPen, QBrush, QIcon, QShortcut, QKeySequence

try:
    from config import ICON_PATH
except ImportError:  # UI tek başına çalıştırılırsa
    ICON_PATH = None

# Durum → (animasyon, metin rengi, kenarlık rengi)
STATUS_STYLES = [
    (("dinleniyor",), "listening", "#00ff88", "#13382c"),
    (("işleniyor", "isleniyor"), "processing", "#00b0ff", "#132838"),
    (("konuşuyor", "konusuyor", "speaking"), "speaking", "#00ff88", "#13382c"),
    (("başlatılıyor", "baslatiliyor", "yükleniyor"), "processing", "#00b0ff", "#132838"),
    (("onay",), "processing", "#ffb300", "#3d3013"),
    (("hata",), "error", "#ff3333", "#3d1316"),
    (("uyku", "uykuda", "mikrofon kapalı"), "sleeping", "#5c6b73", "#222833"),
]

# Animasyon kare süresi (ms): 30 FPS yeterince akıcı, 60 FPS'in yarısı kadar CPU
FRAME_MS = {"sleeping": 66, "error": 66}
DEFAULT_FRAME_MS = 33


def button_style(color: str, bg: str, border: str, hover_bg: str, extra: str = "", font: int = 11) -> str:
    return (
        f"QPushButton {{ background-color: {bg}; border: 1px solid {border}; border-radius: 8px;"
        f" color: {color}; font-size: {font}px; font-weight: bold; min-height: 34px; {extra} }}"
        f"QPushButton:hover {{ background-color: {hover_bg}; border: 1px solid {color}; }}"
    )


RESULT_STYLE = (
    "QTextBrowser {{ background: transparent; border: none; color: {color}; font-size: 11px; }}"
    "QScrollBar:vertical {{ background: #0d1117; width: 6px; }}"
    "QScrollBar::handle:vertical {{ background: #1e2633; border-radius: 3px; }}"
    "QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}"
)

STYLE_ON = button_style("#00ff88", "#0f1917", "#133c30", "#132e26", "padding: 0 4px;", 10)
STYLE_OFF = button_style("#ff3333", "#1a1114", "#3c131a", "#2e1318", "padding: 0 4px;", 10)
STYLE_MUTED = button_style("#5c6b73", "#12151c", "#202633", "#161b24", "padding: 0 4px;", 10)
STYLE_SQUARE_RED = button_style("#ff3333", "#1a1114", "#3c131a", "#2e1318", "min-width: 34px; max-width: 34px;")
STYLE_SQUARE = button_style("#8da295", "#11141c", "#1e2633", "#19202e", "min-width: 34px; max-width: 34px;", 13)

class JarvisAnimationWidget(QWidget):
    """JARVIS Dönen Neon Halka Animasyonu."""
    
    sig_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(130, 130)
        
        # Animasyon durumları: "listening", "processing", "speaking", "sleeping", "error"
        self.state = "listening"
        self.angle_inner = 0.0
        self.angle_outer = 0.0
        self.pulse_time = 0.0
        self.pulse_scale = 1.0
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(DEFAULT_FRAME_MS)

    def set_state(self, state: str):
        """Animasyon durumunu günceller; sakin durumlarda kare hızını düşürür."""
        state = state.lower()
        if state in ["listening", "processing", "speaking", "sleeping", "error"]:
            self.state = state
            self.timer.setInterval(FRAME_MS.get(state, DEFAULT_FRAME_MS))
            
    def update_animation(self):
        # Duruma göre dönüş hızları ve pulse güncellemeleri
        if self.state == "listening":
            self.angle_inner += 3.6   # Saat yönünde yavaş dönüş
            self.angle_outer -= 2.4   # Ters saat yönünde yavaş dönüş
            self.pulse_time += 0.10
            self.pulse_scale = 1.0 + 0.1 * math.sin(self.pulse_time) # Yavaş nefes alma efekti
        elif self.state == "processing":
            self.angle_inner += 11.0  # Hızlı dönüş
            self.angle_outer -= 8.4
            self.pulse_time += 0.44
            self.pulse_scale = 1.0 + 0.25 * abs(math.sin(self.pulse_time)) # Hızlı nabız efekti
        elif self.state == "speaking":
            self.angle_inner += 6.4
            self.angle_outer -= 4.4
            self.pulse_time += 0.32
            self.pulse_scale = 1.05 + 0.28 * abs(math.sin(self.pulse_time)) # Konuşurken dalgalanma efekti
        elif self.state == "sleeping":
            self.angle_inner += 1.2
            self.angle_outer -= 0.8
            self.pulse_time += 0.06
            self.pulse_scale = 0.95 + 0.04 * math.sin(self.pulse_time)
        elif self.state == "error":
            self.angle_inner += 0.5
            self.angle_outer -= 0.5
            self.pulse_scale = 1.0
            
        self.update() # Repaint tetikle

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center_x = self.width() / 2.0
        center_y = self.height() / 2.0
        
        # Renk paleti
        color_green = QColor("#00ff88")
        color_blue = QColor("#00b0ff")
        color_error = QColor("#ff3333")
        color_gray = QColor("#5c6b73")
        
        main_color = color_green
        if self.state == "sleeping":
            main_color = color_gray
        elif self.state == "error":
            main_color = color_error
        elif self.state == "processing":
            main_color = color_blue
            
        # 1. Merkez Noktası ve Glow Efekti
        # Dış Glow (Geniş ve şeffaf)
        glow_radius_outer = 13.0 * self.pulse_scale
        glow_color_outer = QColor(main_color)
        glow_color_outer.setAlpha(40)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow_color_outer))
        painter.drawEllipse(QPointF(center_x, center_y), glow_radius_outer + 8.0, glow_radius_outer + 8.0)
        
        # İç Glow (Dar ve yarı şeffaf)
        glow_radius_inner = 11.0 * self.pulse_scale
        glow_color_inner = QColor(main_color)
        glow_color_inner.setAlpha(90)
        painter.setBrush(QBrush(glow_color_inner))
        painter.drawEllipse(QPointF(center_x, center_y), glow_radius_inner + 3.0, glow_radius_inner + 3.0)
        
        # Merkez Daire (Opak çekirdek)
        painter.setBrush(QBrush(main_color))
        painter.drawEllipse(QPointF(center_x, center_y), glow_radius_inner, glow_radius_inner)
        
        # Uyku veya hata modunda halkaları sönük çiz
        if self.state == "sleeping":
            pen = QPen(QColor("#1f2733"), 2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(center_x, center_y), 32.0, 32.0)
            return
            
        # 2. İç Dönen Neon Halka (Mavi Arc)
        pen_inner = QPen(color_blue, 2.5)
        painter.setPen(pen_inner)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        inner_radius = 30.0
        rect_inner_f = QRectF(center_x - inner_radius, center_y - inner_radius, inner_radius * 2, inner_radius * 2)
        start_angle_inner = int(self.angle_inner * 16)
        span_angle_inner = int(90 * 16) # 90 derecelik yay
        painter.drawArc(rect_inner_f, start_angle_inner, span_angle_inner)
        
        # 3. Dış Dönen Neon Halka (Yeşil Arc)
        pen_outer = QPen(color_green, 2.5)
        painter.setPen(pen_outer)
        outer_radius = 42.0
        rect_outer_f = QRectF(center_x - outer_radius, center_y - outer_radius, outer_radius * 2, outer_radius * 2)
        start_angle_outer = int(self.angle_outer * 16)
        span_angle_outer = int(120 * 16) # 120 derecelik yay
        painter.drawArc(rect_outer_f, start_angle_outer, span_angle_outer)
        
        # 4. Halka Başlarındaki Parlak Öncü Noktalar (Lead Dots)
        # İç halka ucu
        rad_inner = math.radians(self.angle_inner + 90)
        dot_inner_x = center_x + inner_radius * math.cos(rad_inner)
        dot_inner_y = center_y - inner_radius * math.sin(rad_inner)
        painter.setBrush(QBrush(color_blue))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(dot_inner_x, dot_inner_y), 3.5, 3.5)
        
        # Dış halka ucu
        rad_outer = math.radians(self.angle_outer + 120)
        dot_outer_x = center_x + outer_radius * math.cos(rad_outer)
        dot_outer_y = center_y - outer_radius * math.sin(rad_outer)
        painter.setBrush(QBrush(color_green))
        painter.drawEllipse(QPointF(dot_outer_x, dot_outer_y), 4.2, 4.2)

    def mousePressEvent(self, event):
        """Merkez animasyona tıklanınca tıklama sinyalini tetikler."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.sig_clicked.emit()


class CommandInput(QLineEdit):
    """Yukarı / aşağı oklarla önceki komutları getiren giriş kutusu."""

    MAX_HISTORY = 50

    def __init__(self, parent=None):
        super().__init__(parent)
        self.history: list[str] = []
        self._index = 0

    def remember(self, text: str):
        if text and (not self.history or self.history[-1] != text):
            self.history.append(text)
            del self.history[:-self.MAX_HISTORY]
        self._index = len(self.history)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Up and self.history:
            self._index = max(0, self._index - 1)
            self.setText(self.history[self._index])
        elif event.key() == Qt.Key.Key_Down and self.history:
            self._index = min(len(self.history), self._index + 1)
            self.setText(self.history[self._index] if self._index < len(self.history) else "")
        else:
            super().keyPressEvent(event)


class JarvisWindow(QWidget):
    """JARVIS Modern Masaüstü HUD Arayüzü."""

    sig_sleep_requested = pyqtSignal()
    sig_clear_mem_requested = pyqtSignal()
    sig_stop_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.tray: QSystemTrayIcon | None = None
        self.init_ui()
        self._init_tray()

    def init_ui(self):
        self.setWindowTitle("JARVIS")
        if ICON_PATH and ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(340, 520)

        app = QApplication.instance()
        if app and app.primaryScreen():
            area = app.primaryScreen().availableGeometry()
            self.move(area.right() - 360, area.top() + 40)

        window_layout = QVBoxLayout()
        window_layout.setContentsMargins(0, 0, 0, 0)

        self.main_container = QWidget(self)
        self.main_container.setObjectName("mainContainer")
        self.update_border("#13382c")

        container_layout = QVBoxLayout(self.main_container)
        container_layout.setContentsMargins(20, 18, 20, 18)
        container_layout.setSpacing(12)

        # 1. Başlık
        header_layout = QHBoxLayout()
        lbl_title = QLabel("J A R V I S")
        lbl_title.setStyleSheet("font-family: 'Segoe UI', Arial; font-size: 16px; font-weight: bold;"
                                " color: #00ff88; letter-spacing: 5px;")
        lbl_version = QLabel("v2.1")
        lbl_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_version.setStyleSheet("border: 1px solid #1c2e26; border-radius: 8px; padding: 3px 12px;"
                                  " font-size: 10px; font-weight: bold; color: #8da295; background-color: #0e141a;")
        btn_hide = QPushButton("—")
        btn_hide.setToolTip("Gizle (tepsi simgesinden geri aç)")
        btn_hide.setStyleSheet("QPushButton { background: transparent; border: none; color: #5c6b73;"
                               " font-size: 13px; font-weight: bold; padding: 0 4px; }"
                               "QPushButton:hover { color: #00ff88; }")
        btn_hide.clicked.connect(self.hide_to_tray)
        header_layout.addWidget(lbl_title)
        header_layout.addStretch()
        header_layout.addWidget(lbl_version)
        header_layout.addWidget(btn_hide)

        # 2. Animasyon ve durum
        anim_container = QVBoxLayout()
        anim_container.setSpacing(6)
        anim_container.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.anim_widget = JarvisAnimationWidget(self)
        self.anim_widget.setToolTip("Tıkla: uyku modu aç/kapat")
        self.anim_widget.sig_clicked.connect(self.sig_sleep_requested.emit)
        self.lbl_status = QLabel("BAŞLATILIYOR")
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_status.setStyleSheet("font-size: 11px; font-weight: bold; color: #00b0ff; letter-spacing: 3px;")
        anim_container.addWidget(self.anim_widget, 0, Qt.AlignmentFlag.AlignCenter)
        anim_container.addWidget(self.lbl_status)

        # 3. Son komut / sonuç kartı
        self.card_widget = QWidget()
        self.card_widget.setObjectName("card")
        self.card_widget.setStyleSheet("QWidget#card { background-color: #0d1117; border: 1px solid #1a2332;"
                                       " border-radius: 12px; }")
        card_layout = QVBoxLayout(self.card_widget)
        card_layout.setContentsMargins(14, 10, 14, 10)
        card_layout.setSpacing(6)

        cmd_row = QHBoxLayout()
        lbl_cmd_title = QLabel("Son komut")
        lbl_cmd_title.setStyleSheet("font-size: 10px; color: #5c6b73; font-weight: bold;")
        self.lbl_last_command = QLabel("-")
        self.lbl_last_command.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_last_command.setStyleSheet("font-size: 11px; color: #ffffff; font-weight: bold;")
        cmd_row.addWidget(lbl_cmd_title)
        cmd_row.addStretch()
        cmd_row.addWidget(self.lbl_last_command)

        # Uzun cevaplar (sohbet, prompt, terminal çıktısı) için kaydırılabilir alan
        self.txt_result = QTextBrowser()
        self.txt_result.setOpenExternalLinks(True)
        self.txt_result.setFixedHeight(110)
        self.txt_result.setStyleSheet(RESULT_STYLE.format(color="#00ff88"))
        self.txt_result.setPlainText("-")

        self.lbl_model_info = QLabel("-")
        self.lbl_model_info.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_model_info.setStyleSheet("font-size: 9px; color: #4b5866; font-weight: bold;")

        card_layout.addLayout(cmd_row)
        card_layout.addWidget(self.txt_result)
        card_layout.addWidget(self.lbl_model_info)

        # 4. Yazılı komut girişi
        input_layout = QHBoxLayout()
        input_layout.setSpacing(8)
        self.input_command = CommandInput()
        self.input_command.setPlaceholderText("komut yaz...  (↑ önceki, Esc sesi durdur)")
        self.input_command.setStyleSheet(
            "QLineEdit { background-color: #11141c; border: 1px solid #1e2633; border-radius: 8px;"
            " color: #ffffff; padding: 8px 12px; font-size: 11px;"
            " selection-background-color: #00ff88; selection-color: #0b0d12; }"
            "QLineEdit:focus { border: 1px solid #00ff88; }")
        self.btn_send = QPushButton("↵")
        self.btn_send.setToolTip("Gönder")
        self.btn_send.setStyleSheet(button_style("#00ff88", "#11141c", "#1e2633", "#19202e",
                                                 "min-width: 36px; max-width: 36px;", 15))
        input_layout.addWidget(self.input_command)
        input_layout.addWidget(self.btn_send)

        # 5. Eylem çubuğu
        action_layout = QHBoxLayout()
        action_layout.setSpacing(8)
        self.btn_mic = QPushButton()
        self.btn_camera = QPushButton()
        self.set_mic_state(True)
        self.set_camera_state(False)
        self.btn_stop = QPushButton("⏹")
        self.btn_stop.setToolTip("Sesi durdur (Esc)")
        self.btn_stop.setStyleSheet(STYLE_SQUARE_RED)
        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setToolTip("Seçenekler")
        self.btn_settings.setStyleSheet(STYLE_SQUARE)
        action_layout.addWidget(self.btn_mic, 1)
        action_layout.addWidget(self.btn_camera, 1)
        action_layout.addWidget(self.btn_stop)
        action_layout.addWidget(self.btn_settings)

        container_layout.addLayout(header_layout)
        container_layout.addLayout(anim_container)
        container_layout.addWidget(self.card_widget)
        container_layout.addLayout(input_layout)
        container_layout.addLayout(action_layout)
        window_layout.addWidget(self.main_container)
        self.setLayout(window_layout)

        QShortcut(QKeySequence("Esc"), self, activated=self.sig_stop_requested.emit)

    # ── Tepsi simgesi ────────────────────────────────────────────────────────
    def _init_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = self.windowIcon()
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("JARVIS")
        menu = QMenu()
        act_show = QAction("Göster / Gizle", self)
        act_show.triggered.connect(self.toggle_visible)
        act_quit = QAction("Kapat", self)
        act_quit.triggered.connect(QApplication.quit)
        menu.addAction(act_show)
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.toggle_visible() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

    def toggle_visible(self):
        if self.isVisible():
            self.hide_to_tray()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def hide_to_tray(self):
        if self.tray:
            self.hide()
            self.tray.showMessage("JARVIS", "Arka planda çalışıyor. Tepsi simgesiyle geri aç.",
                                  QSystemTrayIcon.MessageIcon.Information, 2000)
        else:
            self.showMinimized()

    # ── Görünüm güncellemeleri ───────────────────────────────────────────────
    def update_border(self, border_color_hex: str):
        self.main_container.setStyleSheet(
            f"QWidget#mainContainer {{ background-color: #07090d; border: 1.5px solid {border_color_hex};"
            f" border-radius: 20px; }}")

    def set_mic_state(self, on: bool):
        self.btn_mic.setText("🎙 Mikrofon açık" if on else "🎙 Mikrofon kapalı")
        self.btn_mic.setToolTip("Mikrofonu kapat" if on else "Mikrofonu aç")
        self.btn_mic.setStyleSheet(STYLE_ON if on else STYLE_MUTED)

    def set_camera_state(self, on: bool):
        self.btn_camera.setText("📷 Kamera açık" if on else "📷 Kamera kapalı")
        self.btn_camera.setToolTip("Jest kontrolünü kapat" if on else "Jest kontrolünü aç (kamera)")
        self.btn_camera.setStyleSheet(STYLE_ON if on else STYLE_OFF)

    def set_clipboard(self, text: str):
        QApplication.clipboard().setText(text)

    def contextMenuEvent(self, event):
        self.show_settings_menu(event.globalPos())

    def show_settings_menu(self, position: QPoint):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #0d1117; color: #8da295; border: 1px solid #1a2332; border-radius: 6px;"
            " font-size: 11px; font-weight: bold; padding: 4px; }"
            "QMenu::item { padding: 6px 20px; border-radius: 4px; }"
            "QMenu::item:selected { background-color: #19202e; color: #00ff88; }")
        sleeping = self.anim_widget.state == "sleeping"
        sleep_action = QAction("☀️ Uykudan Uyandır" if sleeping else "🌙 Uyku Moduna Al", self)
        sleep_action.triggered.connect(self.sig_sleep_requested.emit)
        copy_action = QAction("📋 Sonucu Kopyala", self)
        copy_action.triggered.connect(lambda: self.set_clipboard(self.txt_result.toPlainText().lstrip("✓✗ ")))
        clear_mem_action = QAction("🧠 Hafızayı Temizle", self)
        clear_mem_action.triggered.connect(self.sig_clear_mem_requested.emit)
        hide_action = QAction("🗕 Gizle", self)
        hide_action.triggered.connect(self.hide_to_tray)
        close_action = QAction("❌ Sistemi Kapat", self)
        close_action.triggered.connect(QApplication.quit)
        for a in (sleep_action, copy_action, clear_mem_action, hide_action):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(close_action)
        menu.exec(position)

    def set_status(self, status: str):
        """Durum metni, renk ve animasyonu günceller."""
        s = status.lower()
        anim, color, border = "listening", "#ffffff", "#13382c"
        for keys, a, c, b in STATUS_STYLES:
            if any(k in s for k in keys):
                anim, color, border = a, c, b
                break
        self.anim_widget.set_state(anim)
        self.update_border(border)
        self.lbl_status.setText(status.upper().replace("...", "").strip())
        self.lbl_status.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {color}; letter-spacing: 3px;")

    def set_last_command(self, text: str):
        self.lbl_last_command.setToolTip(text)
        if len(text) > 32:
            text = text[:29] + "..."
        self.lbl_last_command.setText(f'"{text}"')

    def set_result(self, text: str, success: bool = True):
        self.txt_result.setStyleSheet(RESULT_STYLE.format(color="#00ff88" if success else "#ff3333"))
        self.txt_result.setPlainText(f"{'✓' if success else '✗'} {text}")

    def set_model_info(self, model_name: str, response_time: float):
        name = model_name.replace(":", " ").replace("llama3.2", "Llama").replace("mistral", "Mistral").title()
        self.lbl_model_info.setText(f"{name} · {response_time:.1f}sn")

    # ── Sürükleme ────────────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._old_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if hasattr(self, "_old_pos"):
            delta = event.globalPosition().toPoint() - self._old_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self._old_pos = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        if hasattr(self, "_old_pos"):
            del self._old_pos
