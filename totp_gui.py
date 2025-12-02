# path: totp_gui.py
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.parse
from dataclasses import dataclass
from typing import List, Dict, Tuple, Callable
from pathlib import Path
import glob

import pyotp
from PIL import Image
from pyzbar import pyzbar

# ---- Qt Binding (PySide6 bevorzugt, PyQt6 Fallback)
try:
    from PySide6.QtCore import (
        Qt, QTimer, QSortFilterProxyModel, QModelIndex, QObject, QRunnable,
        QThreadPool, Signal, Slot, QItemSelectionModel, QSize
    )
    from PySide6.QtGui import (
        QAction, QClipboard, QGuiApplication, QIcon, QPalette, QColor,
        QStandardItemModel, QStandardItem, QFont, QKeySequence, QShortcut
    )
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
        QTabWidget, QFileDialog, QMessageBox, QTableView, QHeaderView, QPlainTextEdit,
        QLabel, QMenu, QAbstractItemView, QScrollArea, QFrame, QStyleFactory, QToolBar
    )
    QT_BINDING = "PySide6"
except ImportError:  # PyQt6
    from PyQt6.QtCore import (
        Qt, QTimer, QSortFilterProxyModel, QModelIndex, QObject, QRunnable,
        QThreadPool, pyqtSignal as Signal, pyqtSlot as Slot, QItemSelectionModel, QSize
    )
    from PyQt6.QtGui import (
        QAction, QClipboard, QGuiApplication, QIcon, QPalette, QColor,
        QStandardItemModel, QStandardItem, QFont, QKeySequence, QShortcut
    )
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
        QTabWidget, QFileDialog, QMessageBox, QTableView, QHeaderView, QPlainTextEdit,
        QLabel, QMenu, QAbstractItemView, QScrollArea, QFrame, QStyleFactory, QToolBar
    )
    QT_BINDING = "PyQt6"

APP_TITLE = "AuthGoo"
CONFIG_FILE = "totp_accounts.json"


@dataclass
class Account:
    name: str
    issuer: str
    secret: str


def build_app_icon() -> QIcon:
    """Sucht .ico und .png im Skriptordner und baut daraus ein QIcon. Warum: OS/Tray nutzen passende Sizes."""
    icon = QIcon()
    base = Path(__file__).resolve().parent
    # Bevorzugt bekannte Namen, sonst erstes Match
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
            icon.addFile(str(p))  # mehrere Größen können intern enthalten sein
            break
    for p in ico_candidates:
        if p.exists():
            icon.addFile(str(p))
            break
    return icon


def install_dark_palette(app: QApplication) -> None:
    app.setStyle(QStyleFactory.create("Fusion"))
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(38, 38, 38))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(235, 235, 235))
    pal.setColor(QPalette.ColorRole.Base, QColor(26, 26, 26))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(38, 38, 38))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(45, 45, 45))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(235, 235, 235))
    pal.setColor(QPalette.ColorRole.Text, QColor(230, 230, 230))
    pal.setColor(QPalette.ColorRole.Button, QColor(55, 55, 55))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(220, 220, 220))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(85, 85, 85))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(pal)


def shorten(text: str, maxlen: int) -> str:
    return text if len(text) <= maxlen else (text[: maxlen - 3] + "...")


class AccountsModel(QStandardItemModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(["#", "Name", "Issuer", "Secret"])

    def set_accounts(self, accounts: List[Account]) -> None:
        self.setRowCount(0)
        for i, acc in enumerate(accounts, start=1):
            nr = QStandardItem(str(i))
            name = QStandardItem(acc.name)
            issuer = QStandardItem(acc.issuer)
            secret = QStandardItem(shorten(acc.secret, 25))
            for it in (nr, name, issuer, secret):
                it.setEditable(False)
            self.appendRow([nr, name, issuer, secret])


class TotpModel(QStandardItemModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(["#", "Code", "Name", "Countdown"])

    def set_rows(self, rows: List[Tuple[int, str, str, str]]) -> None:
        self.setRowCount(0)
        for nr, code, name, countdown in rows:
            a = QStandardItem(str(nr))
            b = QStandardItem(code)
            c = QStandardItem(name)
            d = QStandardItem(countdown)
            for it in (a, b, c, d):
                it.setEditable(False)
            self.appendRow([a, b, c, d])


class ManualAssignDialog(QWidget):
    def __init__(self, secrets_info: List[Dict], apply_cb, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Manuelle Namenszuweisung")
        self.apply_cb = apply_cb
        self.inputs: List[QLineEdit] = []

        outer = QVBoxLayout(self)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        container = QWidget()
        v = QVBoxLayout(container)

        for i, info in enumerate(secrets_info, start=1):
            frame = QFrame()
            frame.setFrameShape(QFrame.Shape.StyledPanel)
            fv = QVBoxLayout(frame)

            title = QLabel(f"Konto {i}")
            title.setStyleSheet("font-weight: 600;")
            fv.addWidget(title)

            nearby = info.get("nearby_strings", {})
            for label, key in [("Format-Vorschläge:", "colon_format"),
                               ("E-Mail-Adressen:", "emails"),
                               ("Services:", "services")]:
                arr = nearby.get(key, [])
                if arr:
                    l = QLabel(label)
                    l.setStyleSheet("font-weight: 600;")
                    fv.addWidget(l)
                    row = QHBoxLayout()
                    for item in arr[:5]:
                        btn = QPushButton(shorten(item, 40))
                        btn.setCursor(Qt.CursorShape.PointingHandCursor)
                        btn.clicked.connect(lambda _, idx=len(self.inputs), text=item: self.inputs[idx].setText(text))  # noqa: E731
                        row.addWidget(btn)
                    fv.addLayout(row)

            inp = QLineEdit(f"Konto {i}")
            self.inputs.append(inp)
            fv.addWidget(inp)
            v.addWidget(frame)

        v.addStretch(1)
        scroll.setWidget(container)
        outer.addWidget(scroll)

        btn_row = QHBoxLayout()
        apply_btn = QPushButton("Namen übernehmen")
        cancel_btn = QPushButton("Abbrechen")
        apply_btn.clicked.connect(self.on_apply)
        cancel_btn.clicked.connect(self.close)
        btn_row.addWidget(apply_btn)
        btn_row.addWidget(cancel_btn)
        outer.addLayout(btn_row)

        self.resize(680, 520)

    def on_apply(self):
        names = [w.text().strip() or f"Konto {i+1}" for i, w in enumerate(self.inputs)]
        self.apply_cb(names)
        self.close()


class WorkerSignals(QObject):
    progress = Signal(str)
    error = Signal(str)
    result = Signal(object)


class QrExtractWorker(QRunnable):
    def __init__(self, file_path: str, parser: Callable[[str], List[Account]]):
        super().__init__()
        self.file_path = file_path
        self.parser = parser
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            self.signals.progress.emit(f"Bild laden: {self.file_path}")
            image = Image.open(self.file_path)
            self.signals.progress.emit("Bild geöffnet")
            decoded_objects = pyzbar.decode(image)
            self.signals.progress.emit(f"{len(decoded_objects)} QR-Code(s) gefunden")
            if not decoded_objects:
                self.signals.result.emit([])
                return
            url = decoded_objects[0].data.decode("utf-8")
            self.signals.progress.emit(f"URL: {shorten(url, 120)}")
            accounts = self.parser(url)
            self.signals.result.emit(accounts)
        except Exception as e:
            self.signals.error.emit(f"Extraktion fehlgeschlagen: {e}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1160, 780)
        self.setMinimumSize(900, 620)

        self.accounts: List[Account] = []
        self.raw_secrets: List[Dict] = []
        self.running: bool = False

        self.threadpool = QThreadPool.globalInstance()

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.accounts_tab = QWidget()
        self.tabs.addTab(self.accounts_tab, "Konten")
        self._init_accounts_tab()

        self.totp_tab = QWidget()
        self.tabs.addTab(self.totp_tab, "Vollbild TOTP")
        self._init_totp_tab()

        self.log_tab = QWidget()
        self.tabs.addTab(self.log_tab, "Debug Log")
        self._init_log_tab()

        self._init_toolbar()
        self.statusBar().showMessage("Bereit")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_totp)

        self._apply_compact_styles()

        self.load_accounts()
        self.refresh_accounts()
        if self.accounts:
            self.statusBar().showMessage(f"{len(self.accounts)} Konten geladen")
            self.start_totp_automatic()

    # ------ UI
    def _init_toolbar(self):
        tb: QToolBar = self.addToolBar("Main")
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        def act(text, slot, tip="", shortcut: QKeySequence | None = None):
            a = QAction(text, self)
            if shortcut:
                a.setShortcut(shortcut)
            if tip:
                a.setStatusTip(tip)
            a.triggered.connect(slot)
            tb.addAction(a)
            return a

        act("📂 Öffnen", self.browse_file, "QR-Code Bild öffnen", QKeySequence("Ctrl+O"))
        act("🧭 Extrahieren", self.extract_accounts, "Konten extrahieren")
        act("✏️ Manuell", self.manual_name_assignment, "Namen zuweisen")
        tb.addSeparator()
        act("📥 Import", self.import_accounts, "JSON importieren")
        act("💾 Export", self.export_accounts, "JSON exportieren")
        tb.addSeparator()
        self.start_action = act("▶ Start", self.start_totp, "Live starten")
        self.stop_action = act("⏸ Stop", self.stop_totp, "Live stoppen")
        self.stop_action.setEnabled(False)
        tb.addSeparator()
        act("💾 Speichern", self.save_accounts, "Konten speichern", QKeySequence("Ctrl+S"))
        act("🗑 Leeren", self.clear_accounts, "Alle Konten löschen")
        tb.addSeparator()
        act("↔ Vollbild", self.toggle_fullscreen, "Vollbild umschalten", QKeySequence("F11"))

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_current_search)

    def _init_accounts_tab(self):
        layout = QVBoxLayout(self.accounts_tab)
        top = QHBoxLayout()
        self.account_search = QLineEdit()
        self.account_search.setPlaceholderText("Suche Name/Issuer …  (Ctrl+F)")
        self.account_search.setClearButtonEnabled(True)
        self.account_search.textChanged.connect(self.search_accounts)
        top.addWidget(self.account_search)
        layout.addLayout(top)

        self.accounts_model = AccountsModel(self)
        self.accounts_proxy = QSortFilterProxyModel(self)
        self.accounts_proxy.setSourceModel(self.accounts_model)
        self.accounts_proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.accounts_proxy.setFilterKeyColumn(-1)

        self.accounts_view = QTableView()
        self._configure_table(self.accounts_view, compact=True)
        self.accounts_view.setModel(self.accounts_proxy)
        self.accounts_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.accounts_view.customContextMenuRequested.connect(self._accounts_context_menu)

        hh = self.accounts_view.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.accounts_view)

    def _init_totp_tab(self):
        layout = QVBoxLayout(self.totp_tab)
        top = QHBoxLayout()
        self.live_search = QLineEdit()
        self.live_search.setPlaceholderText("Konten filtern …  (Ctrl+F)")
        self.live_search.setClearButtonEnabled(True)
        self.live_search.textChanged.connect(self.search_live_totp)
        top.addWidget(self.live_search)
        layout.addLayout(top)

        self.totp_model = TotpModel(self)
        self.totp_view = QTableView()
        self._configure_table(self.totp_view, compact=True, monospace_code=True)
        self.totp_view.setModel(self.totp_model)
        self.totp_view.doubleClicked.connect(self.copy_code_from_index)

        hh = self.totp_view.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.totp_view)

    def _init_log_tab(self):
        layout = QVBoxLayout(self.log_tab)
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

    # ------ Table helpers
    def _configure_table(self, view: QTableView, *, compact: bool, monospace_code: bool = False) -> None:
        view.setAlternatingRowColors(True)
        view.setShowGrid(False)
        view.verticalHeader().setVisible(False)
        view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        view.horizontalHeader().setStretchLastSection(False)
        density = 28 if compact else 34
        view.verticalHeader().setDefaultSectionSize(density)
        view.setWordWrap(False)
        view.setStyleSheet("QTableView::item { padding: 4px 6px; } QHeaderView::section { padding: 6px 8px; }")
        if monospace_code:
            f = QFont("Monospace")
            f.setStyleHint(QFont.StyleHint.Monospace)
            f.setPointSizeF(view.font().pointSizeF() + 1.0)
            view.setFont(view.font())

    # ------ Context menu
    def _accounts_context_menu(self, pos):
        index: QModelIndex = self.accounts_view.indexAt(pos)
        if not index.isValid():
            return
        menu = QMenu(self)
        menu.addAction("Namen bearbeiten", self.edit_account_name)
        menu.addAction("Secret kopieren", self.copy_secret)
        menu.addSeparator()
        menu.addAction("Konto löschen", self.delete_account)
        menu.addAction("Alle löschen", self.clear_accounts)
        menu.exec(self.accounts_view.viewport().mapToGlobal(pos))

    # ------ Actions
    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _focus_current_search(self):
        if self.tabs.currentWidget() is self.totp_tab:
            self.live_search.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.live_search.selectAll()
        else:
            self.account_search.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.account_search.selectAll()

    def browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "QR-Code Bild auswählen",
            filter="Bilddateien (*.png *.jpg *.jpeg *.bmp *.gif);;Alle Dateien (*.*)"
        )
        if not file_path:
            return
        self.statusBar().showMessage("Extrahiere Konten …")
        worker = QrExtractWorker(file_path, self.extract_accounts_from_url)
        worker.signals.progress.connect(self.log)
        worker.signals.error.connect(self._on_worker_error)
        worker.signals.result.connect(self._on_worker_result)
        self.threadpool.start(worker)

    def extract_accounts(self):
        self.browse_file()

    @Slot(object)
    def _on_worker_result(self, new_accounts_obj):
        new_accounts: List[Account] = list(new_accounts_obj or [])
        if not new_accounts:
            self._post_status("Keine neuen Konten gefunden")
            return
        existing = len(self.accounts)
        for acc in new_accounts:
            if not any(a.secret == acc.secret for a in self.accounts):
                self.accounts.append(acc)
        added = len(self.accounts) - existing

        self._invoke_main(self.refresh_accounts)
        self._post_status(f"{added} neue Konten hinzugefügt")
        self._invoke_main(self.save_accounts)
        if added > 0:
            self._invoke_main(self.start_totp_automatic)

    @Slot(str)
    def _on_worker_error(self, msg: str):
        self.log(msg)
        self._post_status("Fehler bei Extraktion")

    def edit_account_name(self):
        sel = self.accounts_view.selectionModel()
        if not sel or not sel.hasSelection():
            return
        proxy_idx = sel.selectedRows(0)[0]
        src_idx = self.accounts_proxy.mapToSource(proxy_idx)
        row = src_idx.row()
        acc = self.accounts[row]
        text, ok = QInputDialog.getText(self, "Namen bearbeiten", "Name:", text=acc.name)
        if ok and text.strip():
            acc.name = text.strip()
            self.refresh_accounts()
            self.save_accounts()

    def delete_account(self):
        sel = self.accounts_view.selectionModel()
        if not sel or not sel.hasSelection():
            return
        proxy_idx = sel.selectedRows(0)[0]
        src_idx = self.accounts_proxy.mapToSource(proxy_idx)
        row = src_idx.row()
        del self.accounts[row]
        self.refresh_accounts()
        self.save_accounts()

    def copy_secret(self):
        sel = self.accounts_view.selectionModel()
        if not sel or not sel.hasSelection():
            return
        proxy_idx = sel.selectedRows(0)[0]
        src_idx = self.accounts_proxy.mapToSource(proxy_idx)
        row = src_idx.row()
        secret = self.accounts[row].secret
        QGuiApplication.clipboard().setText(secret, mode=QClipboard.Mode.Clipboard)
        self.statusBar().showMessage("Secret kopiert", 1500)

    def manual_name_assignment(self):
        if not self.raw_secrets:
            QMessageBox.information(self, "Info", "Bitte extrahiere zuerst die Konten aus einem QR-Code!")
            return

        def apply_names(names: List[str]):
            new_accounts: List[Account] = []
            for name, info in zip(names, self.raw_secrets):
                new_accounts.append(Account(name=name, issuer="Manuell", secret=info["secret"]))
            self._on_worker_result(new_accounts)

        dlg = ManualAssignDialog(self.raw_secrets, apply_names, self)
        dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
        dlg.show()

    def import_accounts(self):
        path, _ = QFileDialog.getOpenFileName(self, "Konten importieren", filter="JSON-Dateien (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            added = 0
            for item in data if isinstance(data, list) else []:
                if {"secret", "name"} <= set(item.keys()):
                    acc = Account(
                        name=item.get("name", "Unbekannt"),
                        issuer=item.get("issuer", "Unbekannt"),
                        secret=item["secret"],
                    )
                    if not any(a.secret == acc.secret for a in self.accounts):
                        self.accounts.append(acc)
                        added += 1
            self.refresh_accounts()
            self.save_accounts()
            self.statusBar().showMessage(f"{added} Konten importiert")
            if added:
                QMessageBox.information(self, "Erfolg", f"{added} Konten importiert.")
                self.start_totp_automatic()
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Importieren: {e}")

    def export_accounts(self):
        if not self.accounts:
            QMessageBox.information(self, "Info", "Keine Konten zum Exportieren!")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Konten exportieren", filter="JSON-Dateien (*.json)")
        if not path:
            return
        try:
            data = [a.__dict__ for a in self.accounts]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            QMessageBox.information(self, "Erfolg", "Konten exportiert.")
            self.log(f"Export: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Export fehlgeschlagen: {e}")

    def save_accounts(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump([a.__dict__ for a in self.accounts], f, indent=2, ensure_ascii=False)
            self.log("Gespeichert")
        except Exception as e:
            self.log(f"Speicherfehler: {e}")

    def load_accounts(self):
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.accounts = [
                    Account(name=item.get("name", "Unbekannt"),
                            issuer=item.get("issuer", "Unbekannt"),
                            secret=item.get("secret", ""))
                    for item in (data if isinstance(data, list) else [])
                ]
                self.log(f"{len(self.accounts)} Konten geladen")
            else:
                self.accounts = []
        except Exception as e:
            self.log(f"Ladefehler: {e}")
            self.accounts = []

    def clear_accounts(self):
        if not self.accounts:
            return
        if QMessageBox.question(self, "Bestätigung", "Alle Konten löschen?") == QMessageBox.StandardButton.Yes:
            self.accounts.clear()
            self.refresh_accounts()
            self.save_accounts()
            self.start_action.setEnabled(True)
            self.stop_action.setEnabled(False)
            self.statusBar().showMessage("Alle Konten gelöscht")

    # ------ Search/Refresh/Update
    def refresh_accounts(self):
        self.accounts_model.set_accounts(self.accounts)
        self.search_accounts()
        self.search_live_totp()

    def search_accounts(self):
        term = self.account_search.text().strip()
        self.accounts_proxy.setFilterFixedString(term)
        self.statusBar().showMessage(f"{self.accounts_proxy.rowCount()} Konten sichtbar")

    def search_live_totp(self):
        self._update_totp(force=True)

    # ------ Live TOTP
    def start_totp_automatic(self):
        if not self.accounts:
            return
        self.running = True
        self.stop_action.setEnabled(True)
        self.start_action.setEnabled(False
        )
        self.statusBar().showMessage("Live-Codes aktiv")
        if not self.timer.isActive():
            self.timer.start(1000)

    def start_totp(self):
        self.start_totp_automatic()

    def stop_totp(self):
        self.running = False
        self.start_action.setEnabled(True)
        self.stop_action.setEnabled(False)
        self.statusBar().showMessage("Bereit")
        self.timer.stop()

    def _update_totp(self, force: bool = False):
        if not self.running and not force:
            return
        now = int(time.time())
        seconds_remaining = 30 - (now % 30)
        term = self.live_search.text().strip().lower()
        rows = []
        for i, acc in enumerate(self.accounts, start=1):
            try:
                totp = pyotp.TOTP(acc.secret)
                code = totp.now()
                name = shorten(acc.name, 48)
                if not term or term in name.lower():
                    rows.append((i, code, name, f"{seconds_remaining}s"))
                if i == 1 and seconds_remaining == 29:
                    QGuiApplication.clipboard().setText(code, mode=QClipboard.Mode.Clipboard)
            except Exception:
                if not term or term in acc.name.lower():
                    rows.append((i, "FEHLER", acc.name, "0"))
        self.totp_model.set_rows(rows)
        for r in range(self.totp_model.rowCount()):
            self.totp_model.item(r, 1).setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
            self.totp_model.item(r, 3).setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def copy_code_from_index(self, index: QModelIndex):
        if not index.isValid():
            return
        code_idx = self.totp_model.index(index.row(), 1)
        code = self.totp_model.data(code_idx)
        if code and code.replace(" ", "").isdigit():
            QGuiApplication.clipboard().setText(code, mode=QClipboard.Mode.Clipboard)
            self.statusBar().showMessage("Code kopiert", 1500)

    # ------ Logging & dispatch
    def log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.log_text.appendPlainText(f"[{ts}] {msg}")

    def _post_status(self, text: str):
        QTimer.singleShot(0, lambda: self.statusBar().showMessage(text))

    def _invoke_main(self, fn):
        QTimer.singleShot(0, fn)

    # ------ Extraction / Parsing
    def extract_accounts_from_url(self, url: str) -> List[Account]:
        try:
            if url.startswith("otpauth://"):
                parsed = urllib.parse.urlparse(url)
                query = urllib.parse.parse_qs(parsed.query)
                secret = (query.get("secret", [None])[0]) or ""
                issuer = (query.get("issuer", [None])[0]) or "Unbekannt"
                name = urllib.parse.unquote(parsed.path.lstrip("/")) or "Importiert"
                if not secret:
                    return []
                secret_b32 = self.decode_secret(secret.encode("ascii"))
                if secret_b32:
                    return [Account(name=name, issuer=issuer, secret=secret_b32)]
                return []
            if url.startswith("otpauth-migration://"):
                parsed = urllib.parse.urlparse(url)
                query = urllib.parse.parse_qs(parsed.query)
                data_b64 = query.get("data", [None])[0]
                if not data_b64:
                    return []
                decoded_data = urllib.parse.unquote(data_b64)
                data_bytes = base64.b64decode(decoded_data)
                self.raw_secrets = self.find_all_secrets_with_info(data_bytes)
                accounts: List[Account] = []
                for i, info in enumerate(self.raw_secrets):
                    secret_b32 = info["secret"]
                    if secret_b32:
                        accounts.append(Account(name=f"Konto {i+1}", issuer="Google Auth", secret=secret_b32))
                return accounts[:9]
        except Exception as e:
            self.log(f"URL-Verarbeitung fehlgeschlagen: {e}")
        return []

    def decode_secret(self, secret_bytes: bytes | str) -> str:
        if not secret_bytes:
            return ""
        try:
            if isinstance(secret_bytes, str):
                secret_bytes = secret_bytes.encode("ascii")
            decoded = base64.b64decode(secret_bytes, validate=False)
            secret_b32 = base64.b32encode(decoded).decode("ascii").rstrip("=")
            if len(secret_b32) > 10 and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in secret_b32):
                return secret_b32
        except Exception:
            pass
        try:
            secret_b32 = base64.b32encode(secret_bytes).decode("ascii").rstrip("=")
            if len(secret_b32) > 10:
                return secret_b32
        except Exception:
            pass
        return ""

    def test_secret_validity(self, secret_b32: str) -> bool:
        try:
            code = pyotp.TOTP(secret_b32).now()
            return len(code) == 6 and code.isdigit()
        except Exception:
            return False

    def find_all_secrets_with_info(self, data_bytes: bytes) -> List[Dict]:
        secrets = []
        i = 0
        counter = 1
        n = len(data_bytes)
        while i < n - 10:
            if data_bytes[i] == 0x0A:
                try:
                    length = data_bytes[i + 1]
                    if 8 < length < 60 and i + 2 + length <= n:
                        secret_data = data_bytes[i + 2 : i + 2 + length]
                        secret_b32 = self.decode_secret(secret_data)
                        if secret_b32 and self.test_secret_validity(secret_b32):
                            nearby_strings = self.find_nearby_strings(data_bytes, i)
                            secrets.append(
                                {
                                    "secret": secret_b32,
                                    "position": i,
                                    "length": length,
                                    "nearby_strings": nearby_strings,
                                    "counter": counter,
                                }
                            )
                            counter += 1
                        i += length + 2
                        continue
                except Exception:
                    pass
            i += 1
        return secrets

    def find_nearby_strings(self, data_bytes: bytes, position: int) -> Dict[str, List[str]]:
        search_start = max(0, position - 100)
        search_end = min(len(data_bytes), position + 150)
        search_data = data_bytes[search_start:search_end]
        strings = self.extract_all_strings(search_data)
        colon_strings = [s for s in strings if ":" in s and 3 < len(s) < 50]
        email_strings = [s for s in strings if "@" in s and "." in s and len(s) > 5]
        service_strings = [s for s in strings if len(s) > 3 and not s.replace("@", "").replace(".", "").replace("-", "").isdigit()]
        return {"colon_format": colon_strings[:3], "emails": email_strings[:3], "services": service_strings[:5]}

    def extract_all_strings(self, data_bytes: bytes) -> List[str]:
        strings: List[str] = []
        cur = ""
        for b in data_bytes:
            if 32 <= b <= 126 or b in [195, 196, 197, 228, 246, 252, 223]:
                cur += chr(b)
            else:
                if len(cur) >= 2:
                    cleaned = "".join(c for c in cur if 32 <= ord(c) <= 126 or c in "äöüÄÖÜß@.+-_= ")
                    cleaned = cleaned.strip()
                    if len(cleaned) >= 2:
                        strings.append(cleaned)
                cur = ""
        if len(cur) >= 2:
            cleaned = "".join(c for c in cur if 32 <= ord(c) <= 126 or c in "äöüÄÖÜß@.+-_= ")
            cleaned = cleaned.strip()
            if len(cleaned) >= 2:
                strings.append(cleaned)
        return strings

    # ------ Style tweaks
    def _apply_compact_styles(self):
        self.setStyleSheet("""
            QLineEdit { padding: 6px 8px; }
            QToolBar { spacing: 6px; }
            QStatusBar { padding-left: 8px; }
            QTabBar::tab { padding: 6px 10px; }
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    install_dark_palette(app)
    icon = build_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    w = MainWindow()
    if not icon.isNull():
        w.setWindowIcon(icon)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
