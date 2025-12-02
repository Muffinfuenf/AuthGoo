# path: authgoo_tray.py
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from typing import List
from pathlib import Path
import glob

import pyotp

# ---- Qt Binding (PySide6 bevorzugt, PyQt6 Fallback)
try:
    from PySide6.QtCore import Qt, QTimer, QRect, QPoint, QSize
    from PySide6.QtGui import QAction, QGuiApplication, QClipboard, QFont, QPainter, QColor, QIcon
    from PySide6.QtWidgets import (
        QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
        QSystemTrayIcon, QMenu, QMessageBox
    )
    QT_BINDING = "PySide6"
except ImportError:
    from PyQt6.QtCore import Qt, QTimer, QRect, QPoint, QSize
    from PyQt6.QtGui import QAction, QGuiApplication, QClipboard, QFont, QPainter, QColor, QIcon
    from PyQt6.QtWidgets import (
        QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
        QSystemTrayIcon, QMenu, QMessageBox
    )
    QT_BINDING = "PyQt6"

APP_NAME = "AuthGoo Overlay"
CONFIG_FILE = "totp_accounts.json"


@dataclass
class Account:
    name: str
    issuer: str
    secret: str


def build_app_icon() -> QIcon:
    """Sucht .ico und .png im Skriptordner und baut daraus ein QIcon."""
    icon = QIcon()
    base = Path(__file__).resolve().parent
    ico_candidates = [base / "authgoo.ico", base / "icon.ico"]
    png_candidates = [base / "authgoo.png", base / "icon.png"]
    if not any(p.exists() for p in ico_candidates):
        ico_glob = sorted(glob.glob(str(base / "*.ico")))
        if ico_glob:
            ico_candidates.append(Path(ico_glob[0]))
    if not any(p.exists() for p in png_candidates):
        png_glob = sorted(glob.glob(str(base / "*.png")))
        if png_glob:
            png_candidates.append(Path(png_glob[0]))
    for p in png_candidates:
        if p.exists():
            icon.addFile(str(p))
            break
    for p in ico_candidates:
        if p.exists():
            icon.addFile(str(p))
            break
    return icon


def load_accounts(path: str) -> List[Account]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        accounts: List[Account] = []
        seen = set()
        for d in data if isinstance(data, list) else []:
            sec = d.get("secret", "")
            if not sec or sec in seen:
                continue
            accounts.append(Account(name=d.get("name", "Unbekannt"),
                                    issuer=d.get("issuer", "Unbekannt"),
                                    secret=sec))
            seen.add(sec)
        return accounts
    except Exception as e:
        QMessageBox.critical(None, APP_NAME, f"Fehler beim Laden von {path}:\n{e}")
        return []


class Overlay(QWidget):
    def __init__(self, accounts: List[Account]):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(build_app_icon())  # optional: Fenster-Icon
        self._drag_pos = None

        self.opacity_levels = [1.0, 0.9, 0.8]
        self.opacity_idx = 1
        self.setWindowOpacity(self.opacity_levels[self.opacity_idx])

        self.theme_dark = True
        self.font_sizes = {"S": 11, "M": 13, "L": 16}
        self.font_key = "M"

        self.accounts = accounts
        self.filter_text = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter (Name)…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_filter)
        top.addWidget(self.search)
        root.addLayout(top)

        self.list_box = QWidget()
        self.list_layout = QVBoxLayout(self.list_box)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(4)
        root.addWidget(self.list_box)

        self.hint = QLabel("Klick auf Code kopiert · Rechtsklick → Kontextmenü")
        self.hint.setStyleSheet("opacity:0.7;")
        root.addWidget(self.hint)

        self._build_rows()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_codes)
        self.timer.start(1000)
        self.update_codes(force=True)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

        screen = QGuiApplication.primaryScreen().geometry()
        self.resize(360, 340)
        self.move(screen.right() - self.width() - 20, screen.bottom() - self.height() - 60)

    def _build_rows(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for acc in self._filtered_accounts():
            self.list_layout.addWidget(self._create_row(acc))
        self.list_layout.addStretch(1)

    def _create_row(self, acc: Account) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 6, 8, 6)
        h.setSpacing(8)

        name = QLabel(acc.name)
        code = QLabel("000000")
        countdown = QLabel("30s")

        name.setStyleSheet(self._css_label(muted=True))
        code.setStyleSheet(self._css_code())
        countdown.setStyleSheet(self._css_label(muted=True))
        f = QFont()
        f.setPointSize(self.font_sizes[self.font_key])
        code.setFont(f)

        h.addWidget(code, 0, Qt.AlignmentFlag.AlignLeft)
        h.addWidget(name, 1, Qt.AlignmentFlag.AlignLeft)
        h.addWidget(countdown, 0, Qt.AlignmentFlag.AlignRight)

        code.mousePressEvent = lambda e, a=acc, lab=code: self._copy_code(a, lab)  # noqa: E731

        acc._code_label = code
        acc._cd_label = countdown
        return w

    def _filtered_accounts(self) -> List[Account]:
        t = self.filter_text.lower().strip()
        return [a for a in self.accounts if not t or t in a.name.lower() or t in a.issuer.lower()]

    def _css_label(self, muted: bool = False) -> str:
        if self.theme_dark:
            return f"color: {'#BDC3C7' if muted else '#ECF0F1'};"
        return f"color: {'#4D5357' if muted else '#2C3E50'};"

    def _css_code(self) -> str:
        return "color:#FFFFFF; font-weight:600; letter-spacing:1px;" if self.theme_dark else \
               "color:#111111; font-weight:600; letter-spacing:1px;"

    def update_codes(self, force: bool = False):
        now = int(time.time())
        left = 30 - (now % 30)
        for acc in self._filtered_accounts():
            try:
                code = pyotp.TOTP(acc.secret).now()
                acc._code_label.setText(code)
                acc._cd_label.setText(f"{left}s")
            except Exception:
                acc._code_label.setText("ERR")
                acc._cd_label.setText("0s")

    def _context_menu(self, pos):
        m = QMenu(self)
        m.addAction("Opazität 100/90/80", self._cycle_opacity)
        m.addAction("Schrift: S/M/L", self._cycle_font)
        m.addAction("Theme: Hell/Dunkel", self._toggle_theme)
        m.addSeparator()
        m.addAction("Reload Konten", self._reload_accounts)
        m.addAction("Overlay verstecken", self.hide)
        m.exec(self.mapToGlobal(pos))

    def _copy_code(self, acc: Account, label: QLabel):
        code = label.text()
        if code and code.replace(" ", "").isdigit():
            QGuiApplication.clipboard().setText(code, mode=QClipboard.Mode.Clipboard)
            self.hint.setText(f"✓ Kopiert: {acc.name}")
            QTimer.singleShot(1200, lambda: self.hint.setText("Klick auf Code kopiert · Rechtsklick → Kontextmenü"))

    def _on_filter(self, text: str):
        self.filter_text = text
        self._build_rows()
        self.update_codes(force=True)

    def _cycle_opacity(self):
        self.opacity_idx = (self.opacity_idx + 1) % len(self.opacity_levels)
        self.setWindowOpacity(self.opacity_levels[self.opacity_idx])

    def _cycle_font(self):
        order = ["S", "M", "L"]
        self.font_key = order[(order.index(self.font_key) + 1) % len(order)]
        self._build_rows()
        self.update_codes(force=True)

    def _toggle_theme(self):
        self.theme_dark = not self.theme_dark
        self._build_rows()
        self.update_codes(force=True)

    def _reload_accounts(self):
        self.accounts = load_accounts(CONFIG_FILE)
        self._build_rows()
        self.update_codes(force=True)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QColor(20, 20, 20, 210) if self.theme_dark else QColor(245, 245, 245, 230)
        p.setBrush(bg)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(self.rect(), 14, 14)


class TrayApp(QSystemTrayIcon):
    def __init__(self, app: QApplication):
        icon = build_app_icon()
        super().__init__(icon)
        self.setToolTip(APP_NAME)

        self.overlay = Overlay(load_accounts(CONFIG_FILE))

        menu = QMenu()
        self.act_toggle = QAction("Overlay ein/aus")
        self.act_start = QAction("Start")
        self.act_stop = QAction("Stop")
        self.act_reload = QAction("Reload")
        self.act_quit = QAction("Beenden")

        self.act_toggle.triggered.connect(self._toggle_overlay)
        self.act_start.triggered.connect(self._start)
        self.act_stop.triggered.connect(self._stop)
        self.act_reload.triggered.connect(self.overlay._reload_accounts)
        self.act_quit.triggered.connect(self._quit)

        menu.addAction(self.act_toggle)
        menu.addSeparator()
        menu.addAction(self.act_start)
        menu.addAction(self.act_stop)
        menu.addSeparator()
        submenu = menu.addMenu("Ansicht")
        submenu.addAction("Opazität 100/90/80", self.overlay._cycle_opacity)
        submenu.addAction("Schrift S/M/L", self.overlay._cycle_font)
        submenu.addAction("Theme Hell/Dunkel", self.overlay._toggle_theme)
        menu.addSeparator()
        menu.addAction(self.act_reload)
        menu.addAction(self.act_quit)

        self.setContextMenu(menu)
        self.activated.connect(self._on_tray_activated)

        self.overlay.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_overlay()

    def _toggle_overlay(self):
        self.overlay.hide() if self.overlay.isVisible() else self.overlay.show()

    def _start(self):
        if not self.overlay.timer.isActive():
            self.overlay.timer.start(1000)

    def _stop(self):
        if self.overlay.timer.isActive():
            self.overlay.timer.stop()

    def _quit(self):
        self.overlay.close()
        QApplication.instance().quit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "Kein System-Tray verfügbar.")
        sys.exit(1)
    tray = TrayApp(app)
    tray.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
