from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from helpers import PresentationRenderer


class OutputWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Presentation Output")

        self.setWindowFlags(
            Qt.Window |
            Qt.FramelessWindowHint
        )

        self.setAttribute(Qt.WA_TranslucentBackground)

        self.resize(1500, 250)

        layout = QVBoxLayout(self)

        self.label = PresentationRenderer()

        # self.label.setAlignment(Qt.AlignCenter)

        # self.label.setWordWrap(True)

        self.label.setStyleSheet("""
            color:white;
            background:transparent;
        """)

        font = QFont()
        font.setPointSize(34)
        font.setBold(True)

        self.label.setFont(font)

        layout.addWidget(self.label)

    def update_text(self, text):
        self.label.set_text(text)