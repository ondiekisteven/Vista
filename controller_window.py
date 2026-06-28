import json
import os
from pathlib import Path
import shutil
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QFont
from PySide6.QtWidgets import (
    QWidget,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
)


APP_NAME = "Vista"

data_dir = Path(os.getenv("LOCALAPPDATA")) / APP_NAME
data_dir.mkdir(parents=True, exist_ok=True)



def resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative_path

    return Path(__file__).parent / relative_path


class ControllerWindow(QWidget):

    def __init__(self, output):
        super().__init__()

        self.output = output

        self.songs = []
        self.filtered_songs = []
        self.current_slides = []

        self.setWindowTitle(APP_NAME)
        self.resize(1100, 700)

        self.build_ui()

        self.load_library()

    ####################################################################
    # UI
    ####################################################################

    def build_ui(self):

        root = QHBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal)

        ###########################################################
        # LEFT SIDE (Song Library)
        ###########################################################

        left = QWidget()
        leftLayout = QVBoxLayout(left)

        title = QLabel("Songs")
        title.setFont(QFont("Arial", 14, QFont.Bold))

        leftLayout.addWidget(title)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search songs...")
        self.search.textChanged.connect(self.filter_songs)

        leftLayout.addWidget(self.search)

        self.songList = QListWidget()
        self.songList.currentRowChanged.connect(
            self.song_selected
        )

        leftLayout.addWidget(self.songList)

        ###########################################################
        # RIGHT SIDE (Slides)
        ###########################################################

        right = QWidget()
        rightLayout = QVBoxLayout(right)

        self.songTitle = QLabel("No Song Selected")
        self.songTitle.setFont(QFont("Arial", 14, QFont.Bold))

        rightLayout.addWidget(self.songTitle)

        self.slideList = QListWidget()

        self.slideList.currentRowChanged.connect(
            self.slide_selected
        )

        rightLayout.addWidget(self.slideList)

        ###########################################################

        splitter.addWidget(left)
        splitter.addWidget(right)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        root.addWidget(splitter)

    ####################################################################
    # Library
    ####################################################################

    def load_library(self):

        lyrics_file = data_dir / "lyrics.json"

        # First run
        if not lyrics_file.exists():
            shutil.copy(
                resource_path("lyrics.json"),
                lyrics_file
            )

        with open(lyrics_file, "r", encoding="utf8") as f:
            self.songs = json.load(f)

        self.filtered_songs = self.songs.copy()

        self.populate_song_list()

    def populate_song_list(self):

        self.songList.clear()

        for song in self.filtered_songs:

            self.songList.addItem(song["title"])

        if self.songList.count():
            self.songList.setCurrentRow(0)

    ####################################################################
    # Search
    ####################################################################

    def filter_songs(self, text):

        text = text.lower()

        self.filtered_songs = [
            song
            for song in self.songs
            if text in song["title"].lower() or text in song["lyrics"].lower()
        ]

        self.populate_song_list()

    ####################################################################
    # Song Selection
    ####################################################################

    def song_selected(self, row):

        if row < 0:
            return

        song = self.filtered_songs[row]

        self.songTitle.setText(song["title"])

        self.current_slides = [
            slide.strip()
            for slide in song["lyrics"].split("\n\n")
            if slide.strip()
        ]
        self.current_slides.insert(0, song["title"])

        self.populate_slide_list()

    def populate_slide_list(self):

        self.slideList.clear()

        font = QFont("Arial", 11)

        for slide in self.current_slides:

            item = QListWidgetItem(
                f"{slide}\n\n"
            )

            item.setData(Qt.UserRole, slide)

            item.setFont(font)

            size = item.sizeHint()
            size.setHeight(90)

            item.setSizeHint(size)

            self.slideList.addItem(item)

        if self.slideList.count():
            self.slideList.setCurrentRow(0)

    ####################################################################
    # Slide Selection
    ####################################################################

    def slide_selected(self, row):

        if row < 0:
            return

        slide = self.current_slides[row]

        self.output.update_text(slide)

    ####################################################################
    # Keyboard Navigation
    ####################################################################

    def keyPressEvent(self, event):

        if self.slideList.hasFocus():

            row = self.slideList.currentRow()

            if event.key() in (
                Qt.Key_Down,
                Qt.Key_PageDown,
                Qt.Key_Space,
            ):

                if row < self.slideList.count() - 1:
                    self.slideList.setCurrentRow(row + 1)

                return

            if event.key() in (
                Qt.Key_Up,
                Qt.Key_PageUp,
                Qt.Key_Backspace,
            ):

                if row > 0:
                    self.slideList.setCurrentRow(row - 1)

                return

            if event.key() == Qt.Key_Home:
                self.slideList.setCurrentRow(0)
                return

            if event.key() == Qt.Key_End:
                self.slideList.setCurrentRow(
                    self.slideList.count() - 1
                )
                return

        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent):
        try:
            if self.output:
                self.output.close()
        finally:
            event.accept()
