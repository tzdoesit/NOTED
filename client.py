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