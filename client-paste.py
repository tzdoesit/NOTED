"""
Notes App - PyQt6 Desktop Client
Features: auth, create/edit/delete notes, tags, search, markdown preview, sync.
"""

import sys
import json
import uuid
import re
import os
from datetime import datetime
from typing import Optional, List, Dict

import requests
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QTextEdit, QSplitter, QDialog, QFormLayout, QMessageBox,
    QScrollArea, QFrame, QSizePolicy, QInputDialog, QColorDialog,
    QTabWidget, QStatusBar, QToolBar, QMenu, QSystemTrayIcon,
    QStyledItemDelegate, QStyleOptionViewItem
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QTimer, QSize, QRect, QPoint,
    QSettings, pyqtSlot
)
from PyQt6.QtGui import (
    QFont, QColor, QPalette, QIcon, QAction, QPainter, QBrush,
    QPen, QFontDatabase, QTextCharFormat, QSyntaxHighlighter,
    QKeySequence, QShortcut, QPixmap
)

# ── Config ────────────────────────────────────────────────────────────────────
DEFAULT_SERVER = "http://localhost:8000"
SETTINGS_ORG = "NotesApp"
SETTINGS_APP = "NotesApp"

# ── Color Palette ─────────────────────────────────────────────────────────────
COLORS = {
    "bg":           "#0f0f13",
    "bg_panel":     "#17171f",
    "bg_card":      "#1e1e2a",
    "bg_input":     "#252532",
    "accent":       "#7c6af7",
    "accent_hover": "#9d8fff",
    "accent_dim":   "#3d3670",
    "text":         "#e8e8f0",
    "text_muted":   "#6b6b85",
    "text_dim":     "#9090ab",
    "border":       "#2a2a3d",
    "danger":       "#f06292",
    "success":      "#50fa7b",
    "tag_bg":       "#2a2040",
}

STYLESHEET = f"""
QMainWindow, QWidget {{
    background: {COLORS['bg']};
    color: {COLORS['text']};
    font-family: 'Segoe UI', 'SF Pro Display', Helvetica, sans-serif;
    font-size: 13px;
}}
QSplitter::handle {{
    background: {COLORS['border']};
    width: 1px;
}}
QLineEdit, QTextEdit {{
    background: {COLORS['bg_input']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    color: {COLORS['text']};
    padding: 6px 10px;
    selection-background-color: {COLORS['accent_dim']};
}}
QLineEdit:focus, QTextEdit:focus {{
    border-color: {COLORS['accent']};
}}
QPushButton {{
    background: {COLORS['bg_card']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    color: {COLORS['text']};
    padding: 6px 14px;
    font-weight: 500;
}}
QPushButton:hover {{
    background: {COLORS['bg_input']};
    border-color: {COLORS['accent']};
}}
QPushButton#accent {{
    background: {COLORS['accent']};
    border-color: {COLORS['accent']};
    color: white;
}}
QPushButton#accent:hover {{
    background: {COLORS['accent_hover']};
}}
QPushButton#danger {{
    background: transparent;
    border-color: {COLORS['danger']};
    color: {COLORS['danger']};
}}
QPushButton#danger:hover {{
    background: {COLORS['danger']};
    color: white;
}}
QListWidget {{
    background: {COLORS['bg_panel']};
    border: none;
    border-right: 1px solid {COLORS['border']};
    outline: none;
}}
QListWidget::item {{
    border-bottom: 1px solid {COLORS['border']};
    padding: 0;
}}
QListWidget::item:selected {{
    background: {COLORS['bg_card']};
}}
QListWidget::item:hover {{
    background: {COLORS['bg_card']};
}}
QLabel#heading {{
    font-size: 18px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QLabel#muted {{
    color: {COLORS['text_muted']};
    font-size: 11px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['border']};
    border-radius: 3px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QTabWidget::pane {{
    border: none;
    background: {COLORS['bg']};
}}
QTabBar::tab {{
    background: transparent;
    color: {COLORS['text_muted']};
    padding: 6px 16px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {COLORS['accent']};
    border-bottom: 2px solid {COLORS['accent']};
}}
QStatusBar {{
    background: {COLORS['bg_panel']};
    color: {COLORS['text_muted']};
    border-top: 1px solid {COLORS['border']};
    font-size: 11px;
}}
QMenu {{
    background: {COLORS['bg_card']};
    border: 1px solid {COLORS['border']};
    color: {COLORS['text']};
    padding: 4px;
}}
QMenu::item:selected {{
    background: {COLORS['accent_dim']};
    border-radius: 4px;
}}
QDialog {{
    background: {COLORS['bg_panel']};
}}
"""

# ── Markdown Highlighter ───────────────────────────────────────────────────────
class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.rules = []
        def rule(pattern, fmt):
            self.rules.append((re.compile(pattern, re.MULTILINE), fmt))

        def fmt(color=None, bold=False, italic=False, size=None):
            f = QTextCharFormat()
            if color: f.setForeground(QColor(color))
            if bold: f.setFontWeight(700)
            if italic: f.setFontItalic(True)
            if size: f.setFontPointSize(size)
            return f

        rule(r'^#{1}\s.+$',    fmt(COLORS['accent'], bold=True, size=16))
        rule(r'^#{2}\s.+$',    fmt(COLORS['accent'], bold=True, size=14))
        rule(r'^#{3,}\s.+$',   fmt(COLORS['accent'], bold=True, size=13))
        rule(r'\*\*(.+?)\*\*', fmt(COLORS['text'], bold=True))
        rule(r'\*(.+?)\*',     fmt(COLORS['text_dim'], italic=True))
        rule(r'`[^`]+`',       fmt("#f8f8f2"))
        rule(r'^\s*[-*+]\s',   fmt(COLORS['accent']))
        rule(r'^\s*\d+\.\s',   fmt(COLORS['accent']))
        rule(r'\[.+?\]\(.+?\)',fmt(COLORS['accent_hover']))
        rule(r'^>.*$',         fmt(COLORS['text_muted'], italic=True))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for m in pattern.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)

# ── API Client ────────────────────────────────────────────────────────────────
class APIClient:
    def __init__(self, base_url: str = DEFAULT_SERVER):
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None

    @property
    def headers(self):
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _url(self, path): return f"{self.base_url}{path}"

    def register(self, username, email, password):
        r = requests.post(self._url("/auth/register"),
                          json={"username": username, "email": email, "password": password},
                          timeout=10)
        r.raise_for_status()
        return r.json()

    def login(self, username, password):
        r = requests.post(self._url("/auth/login"),
                          data={"username": username, "password": password},
                          timeout=10)
        r.raise_for_status()
        data = r.json()
        self.token = data["access_token"]
        return data

    def me(self):
        r = requests.get(self._url("/auth/me"), headers=self.headers, timeout=10)
        r.raise_for_status()
        return r.json()

    def get_notes(self, search=None, tag=None):
        params = {}
        if search: params["search"] = search
        if tag: params["tag"] = tag
        r = requests.get(self._url("/notes"), headers=self.headers,
                         params=params, timeout=10)
        r.raise_for_status()
        return r.json()

    def create_note(self, note: dict):
        r = requests.post(self._url("/notes"), headers=self.headers,
                          json=note, timeout=10)
        r.raise_for_status()
        return r.json()

    def update_note(self, note_id: str, note: dict):
        r = requests.put(self._url(f"/notes/{note_id}"), headers=self.headers,
                         json=note, timeout=10)
        r.raise_for_status()
        return r.json()

    def delete_note(self, note_id: str):
        r = requests.delete(self._url(f"/notes/{note_id}"), headers=self.headers, timeout=10)
        r.raise_for_status()

    def get_tags(self):
        r = requests.get(self._url("/tags"), headers=self.headers, timeout=10)
        r.raise_for_status()
        return r.json()

    def create_tag(self, name, color):
        r = requests.post(self._url("/tags"), headers=self.headers,
                          json={"name": name, "color": color}, timeout=10)
        r.raise_for_status()
        return r.json()

    def delete_tag(self, tag_id):
        r = requests.delete(self._url(f"/tags/{tag_id}"), headers=self.headers, timeout=10)
        r.raise_for_status()

    def sync(self, last_sync=None, notes=None):
        payload = {"last_sync": last_sync, "notes": notes or []}
        r = requests.post(self._url("/sync"), headers=self.headers,
                          json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

# ── Sync Worker ───────────────────────────────────────────────────────────────
class SyncWorker(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, client: APIClient, last_sync=None, pending=None):
        super().__init__()
        self.client = client
        self.last_sync = last_sync
        self.pending = pending or []

    def run(self):
        try:
            result = self.client.sync(self.last_sync, self.pending)
            self.done.emit(result)
        except Exception as e:
            self.error.emit(str(e))

# ── Note Card Widget ───────────────────────────────────────────────────────────
class NoteCard(QWidget):
    def __init__(self, note: dict, parent=None):
        super().__init__(parent)
        self.note = note
        self._build()

    def _build(self):
        self.setFixedHeight(86)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)

        title = self.note.get("title", "Untitled") or "Untitled"
        title_lbl = QLabel(title)
        title_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.DemiBold))
        title_lbl.setStyleSheet(f"color: {COLORS['text']}; background: transparent;")
        title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        preview = re.sub(r'[#*`>_\[\]()]', '', self.note.get("content", ""))
        preview = preview.replace("\n", " ").strip()[:80]
        preview_lbl = QLabel(preview or "No content")
        preview_lbl.setStyleSheet(f"color: {COLORS['text_muted']}; background: transparent;")
        preview_lbl.setFont(QFont("Segoe UI", 11))

        # Tags + date row
        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        for tag in self.note.get("tags", [])[:3]:
            tag_lbl = QLabel(tag)
            tag_lbl.setStyleSheet(f"""
                background: {COLORS['tag_bg']}; color: {COLORS['accent']};
                border-radius: 3px; padding: 1px 6px; font-size: 10px;
            """)
            bottom.addWidget(tag_lbl)
        bottom.addStretch()
        ts = self.note.get("updated_at", "")[:10]
        date_lbl = QLabel(ts)
        date_lbl.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10px; background: transparent;")
        bottom.addWidget(date_lbl)

        layout.addWidget(title_lbl)
        layout.addWidget(preview_lbl)
        layout.addLayout(bottom)

# ── Tag Chip ──────────────────────────────────────────────────────────────────
class TagChip(QWidget):
    removed = pyqtSignal(str)

    def __init__(self, name: str, color: str = COLORS['accent'], removable=True):
        super().__init__()
        self.name = name
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(4)
        lbl = QLabel(name)
        lbl.setStyleSheet(f"color: {color}; font-size: 11px; background: transparent;")
        layout.addWidget(lbl)
        if removable:
            btn = QPushButton("×")
            btn.setFixedSize(14, 14)
            btn.setStyleSheet("background: transparent; border: none; color: #888; font-size: 12px;")
            btn.clicked.connect(lambda: self.removed.emit(name))
            layout.addWidget(btn)
        self.setStyleSheet(f"background: {COLORS['tag_bg']}; border-radius: 4px;")

# ── Auth Dialog ───────────────────────────────────────────────────────────────
class AuthDialog(QDialog):
    def __init__(self, client: APIClient, parent=None):
        super().__init__(parent)
        self.client = client
        self.setWindowTitle("Sign In — Notes")
        self.setFixedSize(380, 420)
        self.setStyleSheet(STYLESHEET)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        title = QLabel("Notes")
        title.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {COLORS['accent']};")
        layout.addWidget(title)

        sub = QLabel("Sign in to sync across devices")
        sub.setStyleSheet(f"color: {COLORS['text_muted']};")
        layout.addWidget(sub)
        layout.addSpacing(8)

        self.server_input = QLineEdit(self.client.base_url)
        self.server_input.setPlaceholderText("Server URL")
        layout.addWidget(QLabel("Server"))
        layout.addWidget(self.server_input)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Username")
        layout.addWidget(QLabel("Username"))
        layout.addWidget(self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(QLabel("Password"))
        layout.addWidget(self.password_input)

        btn_row = QHBoxLayout()
        login_btn = QPushButton("Sign In")
        login_btn.setObjectName("accent")
        login_btn.clicked.connect(self._login)
        reg_btn = QPushButton("Register")
        reg_btn.clicked.connect(self._register)
        btn_row.addWidget(login_btn)
        btn_row.addWidget(reg_btn)
        layout.addLayout(btn_row)

        offline_btn = QPushButton("Continue offline")
        offline_btn.setStyleSheet(f"color: {COLORS['text_muted']}; background: transparent; border: none;")
        offline_btn.clicked.connect(self.accept)
        layout.addWidget(offline_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _login(self):
        self.client.base_url = self.server_input.text().rstrip("/")
        try:
            self.client.login(self.username_input.text(), self.password_input.text())
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "Login Failed", str(e))

    def _register(self):
        email, ok = QInputDialog.getText(self, "Register", "Email:")
        if not ok: return
        self.client.base_url = self.server_input.text().rstrip("/")
        try:
            self.client.register(self.username_input.text(), email, self.password_input.text())
            self.client.login(self.username_input.text(), self.password_input.text())
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "Registration Failed", str(e))

# ── Main Window ───────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self, client: APIClient):
        super().__init__()
        self.client = client
        self.notes: List[dict] = []
        self.tags: List[dict] = []
        self.current_note: Optional[dict] = None
        self.last_sync: Optional[str] = None
        self.pending_changes: List[dict] = []
        self.active_tag_filter: Optional[str] = None
        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._autosave)
        self._sync_timer = QTimer()
        self._sync_timer.timeout.connect(self._start_sync)
        self.setWindowTitle("Notes")
        self.resize(1200, 760)
        self.setStyleSheet(STYLESHEET)
        self._build_ui()
        self._load_notes()
        if self.client.token:
            self._sync_timer.start(30_000)

    # ── UI Build ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)

        # ── Sidebar ───────────────────────────────────────────────────────────
        sidebar = QWidget()
        sidebar.setFixedWidth(240)
        sidebar.setStyleSheet(f"background: {COLORS['bg_panel']};")
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(0, 0, 0, 0)
        sb_layout.setSpacing(0)

        # Header
        header = QWidget()
        header.setStyleSheet(f"background: {COLORS['bg_panel']}; border-bottom: 1px solid {COLORS['border']};")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 14, 14, 14)
        title_lbl = QLabel("Notes")
        title_lbl.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {COLORS['accent']}; border: none;")
        new_btn = QPushButton("+")
        new_btn.setFixedSize(28, 28)
        new_btn.setObjectName("accent")
        new_btn.setToolTip("New note (Ctrl+N)")
        new_btn.clicked.connect(self._new_note)
        header_layout.addWidget(title_lbl)
        header_layout.addStretch()
        header_layout.addWidget(new_btn)
        sb_layout.addWidget(header)

        # Search
        search_container = QWidget()
        search_container.setStyleSheet(f"background: {COLORS['bg_panel']}; border-bottom: 1px solid {COLORS['border']};")
        sc_layout = QHBoxLayout(search_container)
        sc_layout.setContentsMargins(10, 8, 10, 8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍  Search notes...")
        self.search_input.textChanged.connect(self._on_search)
        sc_layout.addWidget(self.search_input)
        sb_layout.addWidget(search_container)

        # Tags filter
        self.tags_area = QWidget()
        self.tags_area.setStyleSheet(f"background: {COLORS['bg_panel']};")
        self.tags_flow = QHBoxLayout(self.tags_area)
        self.tags_flow.setContentsMargins(10, 6, 10, 6)
        self.tags_flow.setSpacing(4)
        sb_layout.addWidget(self.tags_area)

        # Notes list
        self.notes_list = QListWidget()
        self.notes_list.setSpacing(0)
        self.notes_list.currentItemChanged.connect(self._on_note_selected)
        self.notes_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.notes_list.customContextMenuRequested.connect(self._note_context_menu)
        sb_layout.addWidget(self.notes_list, 1)

        # Sync button
        sync_bar = QWidget()
        sync_bar.setStyleSheet(f"background: {COLORS['bg_panel']}; border-top: 1px solid {COLORS['border']};")
        sync_layout = QHBoxLayout(sync_bar)
        sync_layout.setContentsMargins(10, 8, 10, 8)
        self.sync_btn = QPushButton("⇄  Sync")
        self.sync_btn.clicked.connect(self._start_sync)
        self.sync_status = QLabel("Not synced")
        self.sync_status.setObjectName("muted")
        sync_layout.addWidget(self.sync_btn)
        sync_layout.addStretch()
        sync_layout.addWidget(self.sync_status)
        sb_layout.addWidget(sync_bar)

        splitter.addWidget(sidebar)

        # ── Editor Panel ──────────────────────────────────────────────────────
        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(0)

        # Note toolbar
        note_toolbar = QWidget()
        note_toolbar.setStyleSheet(f"background: {COLORS['bg_panel']}; border-bottom: 1px solid {COLORS['border']};")
        nt_layout = QHBoxLayout(note_toolbar)
        nt_layout.setContentsMargins(16, 10, 16, 10)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Note title...")
        self.title_input.setStyleSheet(f"""
            background: transparent; border: none; border-bottom: 1px solid {COLORS['border']};
            border-radius: 0; font-size: 18px; font-weight: 600; color: {COLORS['text']};
            padding: 4px 0;
        """)
        self.title_input.textChanged.connect(self._on_edit)
        nt_layout.addWidget(self.title_input)
        nt_layout.addSpacing(12)

        self.tag_input = QLineEdit()
        self.tag_input.setPlaceholderText("Add tag...")
        self.tag_input.setFixedWidth(120)
        self.tag_input.returnPressed.connect(self._add_tag_to_note)
        nt_layout.addWidget(self.tag_input)

        self.tags_container = QWidget()
        self.tags_container.setStyleSheet("background: transparent;")
        self.tags_hbox = QHBoxLayout(self.tags_container)
        self.tags_hbox.setContentsMargins(0, 0, 0, 0)
        self.tags_hbox.setSpacing(4)
        nt_layout.addWidget(self.tags_container)

        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("danger")
        delete_btn.clicked.connect(self._delete_note)
        nt_layout.addWidget(delete_btn)
        editor_layout.addWidget(note_toolbar)

        # Editor / Preview tabs
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet(f"QTabWidget::pane {{ border: none; }}")

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Write your note in Markdown...")
        self.editor.setStyleSheet(f"""
            background: {COLORS['bg']}; border: none;
            color: {COLORS['text']}; font-family: 'Cascadia Code', 'Fira Code', monospace;
            font-size: 13px; padding: 20px;
        """)
        self.editor.textChanged.connect(self._on_edit)
        self._highlighter = MarkdownHighlighter(self.editor.document())

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setStyleSheet(f"""
            background: {COLORS['bg']}; border: none;
            color: {COLORS['text']}; font-size: 13px; padding: 20px;
        """)

        self.tab_widget.addTab(self.editor, "Edit")
        self.tab_widget.addTab(self.preview, "Preview")
        self.tab_widget.currentChanged.connect(self._on_tab_change)
        editor_layout.addWidget(self.tab_widget, 1)

        splitter.addWidget(editor_panel)
        splitter.setSizes([240, 960])
        root.addWidget(splitter)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # Shortcuts
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self._new_note)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._autosave)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self).activated.connect(self._start_sync)

        self._set_editor_enabled(False)

    # ── Note List ─────────────────────────────────────────────────────────────
    def _load_notes(self):
        try:
            if self.client.token:
                self.notes = self.client.get_notes(
                    search=self.search_input.text() or None,
                    tag=self.active_tag_filter
                )
                self.tags = self.client.get_tags()
            self._refresh_list()
            self._refresh_tag_filters()
        except Exception as e:
            self.status_bar.showMessage(f"Offline — {e}")

    def _refresh_list(self):
        self.notes_list.clear()
        for note in self.notes:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, note)
            item.setSizeHint(QSize(0, 86))
            self.notes_list.addItem(item)
            card = NoteCard(note)
            self.notes_list.setItemWidget(item, card)

    def _refresh_tag_filters(self):
        # Clear existing
        while self.tags_flow.count():
            w = self.tags_flow.takeAt(0).widget()
            if w: w.deleteLater()

        all_btn = QPushButton("All")
        all_btn.setCheckable(True)
        all_btn.setChecked(self.active_tag_filter is None)
        all_btn.setStyleSheet(f"""
            QPushButton {{ background: {COLORS['tag_bg'] if self.active_tag_filter else COLORS['accent']};
            border: none; border-radius: 3px; color: white; padding: 2px 8px; font-size: 10px; }}
        """)
        all_btn.clicked.connect(lambda: self._filter_tag(None))
        self.tags_flow.addWidget(all_btn)

        for tag in self.tags[:6]:
            btn = QPushButton(tag["name"])
            active = self.active_tag_filter == tag["name"]
            btn.setStyleSheet(f"""
                QPushButton {{ background: {tag['color'] if active else COLORS['tag_bg']};
                border: none; border-radius: 3px; color: {COLORS['accent'] if not active else 'white'};
                padding: 2px 8px; font-size: 10px; }}
            """)
            btn.clicked.connect(lambda _, t=tag["name"]: self._filter_tag(t))
            self.tags_flow.addWidget(btn)
        self.tags_flow.addStretch()

    def _filter_tag(self, tag_name):
        self.active_tag_filter = tag_name
        self._load_notes()

    def _on_search(self):
        self._load_notes()

    # ── Note Selection ────────────────────────────────────────────────────────
    def _on_note_selected(self, current, previous):
        if not current: return
        note = current.data(Qt.ItemDataRole.UserRole)
        self.current_note = note
        self._load_note_into_editor(note)

    def _load_note_into_editor(self, note: dict):
        self._set_editor_enabled(True)
        self.title_input.blockSignals(True)
        self.editor.blockSignals(True)
        self.title_input.setText(note.get("title", ""))
        self.editor.setPlainText(note.get("content", ""))
        self.title_input.blockSignals(False)
        self.editor.blockSignals(False)
        self._refresh_note_tags(note.get("tags", []))

    def _set_editor_enabled(self, enabled: bool):
        self.title_input.setEnabled(enabled)
        self.editor.setEnabled(enabled)
        self.tag_input.setEnabled(enabled)

    # ── Editing ───────────────────────────────────────────────────────────────
    def _on_edit(self):
        self._save_timer.start(1200)

    def _autosave(self):
        if not self.current_note: return
        self.current_note["title"] = self.title_input.text()
        self.current_note["content"] = self.editor.toPlainText()
        self.current_note["updated_at"] = datetime.utcnow().isoformat()

        try:
            if self.client.token:
                updated = self.client.update_note(self.current_note["id"], self.current_note)
                self.current_note.update(updated)
        except Exception:
            self.pending_changes.append(dict(self.current_note))

        self._refresh_list()
        self.status_bar.showMessage("Saved", 2000)

    def _on_tab_change(self, index):
        if index == 1:  # Preview
            md = self.editor.toPlainText()
            self.preview.setMarkdown(md)

    # ── Tags ──────────────────────────────────────────────────────────────────
    def _refresh_note_tags(self, tag_names: List[str]):
        while self.tags_hbox.count():
            w = self.tags_hbox.takeAt(0).widget()
            if w: w.deleteLater()
        for name in tag_names:
            chip = TagChip(name)
            chip.removed.connect(self._remove_tag_from_note)
            self.tags_hbox.addWidget(chip)

    def _add_tag_to_note(self):
        name = self.tag_input.text().strip()
        if not name or not self.current_note: return
        tags = list(self.current_note.get("tags", []))
        if name not in tags:
            tags.append(name)
            self.current_note["tags"] = tags
            self._refresh_note_tags(tags)
            self.tag_input.clear()
            self._autosave()

    def _remove_tag_from_note(self, name: str):
        if not self.current_note: return
        tags = [t for t in self.current_note.get("tags", []) if t != name]
        self.current_note["tags"] = tags
        self._refresh_note_tags(tags)
        self._autosave()

    # ── New / Delete ──────────────────────────────────────────────────────────
    def _new_note(self):
        note = {
            "id": str(uuid.uuid4()),
            "title": "",
            "content": "",
            "tags": [],
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        try:
            if self.client.token:
                note = self.client.create_note(note)
        except Exception:
            self.pending_changes.append(note)
        self.notes.insert(0, note)
        self._refresh_list()
        self.notes_list.setCurrentRow(0)
        self.title_input.setFocus()

    def _delete_note(self):
        if not self.current_note: return
        reply = QMessageBox.question(self, "Delete note",
                                     "Are you sure you want to delete this note?")
        if reply != QMessageBox.StandardButton.Yes: return
        try:
            if self.client.token:
                self.client.delete_note(self.current_note["id"])
        except Exception:
            pass
        self.notes = [n for n in self.notes if n["id"] != self.current_note["id"]]
        self.current_note = None
        self._set_editor_enabled(False)
        self.title_input.clear()
        self.editor.clear()
        self._refresh_note_tags([])
        self._refresh_list()

    def _note_context_menu(self, pos):
        item = self.notes_list.itemAt(pos)
        if not item: return
        menu = QMenu(self)
        delete_action = menu.addAction("Delete note")
        action = menu.exec(self.notes_list.mapToGlobal(pos))
        if action == delete_action:
            self.notes_list.setCurrentItem(item)
            self._delete_note()

    # ── Sync ─────────────────────────────────────────────────────────────────
    def _start_sync(self):
        if not self.client.token:
            self.status_bar.showMessage("Not signed in — sync unavailable")
            return
        self.sync_btn.setEnabled(False)
        self.sync_status.setText("Syncing...")
        self._worker = SyncWorker(self.client, self.last_sync, self.pending_changes)
        self._worker.done.connect(self._on_sync_done)
        self._worker.error.connect(self._on_sync_error)
        self._worker.start()

    @pyqtSlot(dict)
    def _on_sync_done(self, result):
        self.pending_changes.clear()
        self.last_sync = result.get("synced_at")
        server_notes = result.get("notes", [])
        note_map = {n["id"]: n for n in self.notes}
        for sn in server_notes:
            if not sn.get("deleted"):
                note_map[sn["id"]] = sn
            else:
                note_map.pop(sn["id"], None)
        self.notes = sorted(note_map.values(),
                            key=lambda n: n.get("updated_at", ""), reverse=True)
        self._refresh_list()
        self._refresh_tag_filters()
        ts = self.last_sync[:19].replace("T", " ") if self.last_sync else ""
        self.sync_status.setText(f"Synced {ts}")
        self.sync_btn.setEnabled(True)
        self.status_bar.showMessage("Sync complete", 3000)

    @pyqtSlot(str)
    def _on_sync_error(self, err):
        self.sync_btn.setEnabled(True)
        self.sync_status.setText("Sync failed")
        self.status_bar.showMessage(f"Sync error: {err}", 5000)

# ── Entry Point ───────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Notes")
    app.setOrganizationName(SETTINGS_ORG)

    settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
    server_url = settings.value("server_url", DEFAULT_SERVER)
    token = settings.value("token", None)

    client = APIClient(server_url)
    if token:
        client.token = token
        try:
            client.me()  # validate token
        except Exception:
            client.token = None

    if not client.token:
        auth = AuthDialog(client)
        if auth.exec() != QDialog.DialogCode.Accepted:
            sys.exit(0)
        settings.setValue("server_url", client.base_url)
        settings.setValue("token", client.token)

    window = MainWindow(client)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
