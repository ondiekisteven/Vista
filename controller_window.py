import json
import shutil

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCloseEvent, QFont, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QFormLayout,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QWidget,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
)

from app_settings import APP_NAME, DATA_DIR, load_settings, save_settings
from helpers import resource_path


class ControllerWindow(QWidget):

    def __init__(self, output):
        super().__init__()

        self.output = output
        self.settings = load_settings()

        self.songs = []
        self.filtered_songs = []
        self.current_slides = []

        self.setWindowTitle(APP_NAME)
        
        self.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

        self.resize(1100, 700)

        self.build_ui()

        self.load_library()

    ####################################################################
    # UI
    ####################################################################

    def build_ui(self):

        root = QHBoxLayout(self)

        tabs = QTabWidget()
        root.addWidget(tabs)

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

        tabs.addTab(splitter, "Songs")
        tabs.addTab(self.build_settings_page(), "Settings")

    def build_settings_page(self):

        page = QWidget()
        layout = QVBoxLayout(page)

        title = QLabel("Output Settings")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(title)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        self.outputWidth = QSpinBox()
        self.outputWidth.setRange(200, 10000)
        self.outputWidth.setSuffix(" px")
        self.outputWidth.setValue(self.settings["output_width"])
        self.outputWidth.valueChanged.connect(self.settings_changed)
        form.addRow("Output width", self.outputWidth)

        self.outputHeight = QSpinBox()
        self.outputHeight.setRange(100, 10000)
        self.outputHeight.setSuffix(" px")
        self.outputHeight.setValue(self.settings["output_height"])
        self.outputHeight.valueChanged.connect(self.settings_changed)
        form.addRow("Output height", self.outputHeight)

        self.minFontSize = QSpinBox()
        self.minFontSize.setRange(6, 300)
        self.minFontSize.setSuffix(" pt")
        self.minFontSize.setValue(self.settings["min_font_size"])
        self.minFontSize.valueChanged.connect(self.settings_changed)
        form.addRow("Minimum font size", self.minFontSize)

        self.maxFontSize = QSpinBox()
        self.maxFontSize.setRange(6, 300)
        self.maxFontSize.setSuffix(" pt")
        self.maxFontSize.setValue(self.settings["max_font_size"])
        self.maxFontSize.valueChanged.connect(self.settings_changed)
        form.addRow("Maximum font size", self.maxFontSize)

        self.transparentOutput = QCheckBox("Transparent output window")
        self.transparentOutput.setChecked(self.settings["transparent_output"])
        self.transparentOutput.toggled.connect(self.settings_changed)
        self.transparentOutput.toggled.connect(self.update_background_controls)
        form.addRow("Background mode", self.transparentOutput)

        colorRow = QHBoxLayout()
        self.backgroundColorButton = QPushButton("Choose color")
        self.backgroundColorButton.clicked.connect(self.choose_background_color)

        self.backgroundColorPreview = QLabel()
        self.backgroundColorPreview.setFixedSize(52, 24)

        colorRow.addWidget(self.backgroundColorButton)
        colorRow.addWidget(self.backgroundColorPreview)
        colorRow.addStretch()
        form.addRow("Background color", colorRow)

        layout.addLayout(form)
        layout.addStretch()

        self.update_background_controls()

        return page

    ####################################################################
    # Library
    ####################################################################

    def load_library(self):

        lyrics_file = DATA_DIR / "lyrics.json"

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
    # Settings
    ####################################################################

    def settings_changed(self):

        if self.minFontSize.value() > self.maxFontSize.value():
            self.maxFontSize.setValue(self.minFontSize.value())

        self.settings.update({
            "output_width": self.outputWidth.value(),
            "output_height": self.outputHeight.value(),
            "min_font_size": self.minFontSize.value(),
            "max_font_size": self.maxFontSize.value(),
            "transparent_output": self.transparentOutput.isChecked(),
        })

        self.settings = save_settings(self.settings)
        self.output.apply_settings(self.settings)
        self.update_background_controls()

    def choose_background_color(self):

        color = QColorDialog.getColor(
            QColor(self.settings["background_color"]),
            self,
            "Choose Output Background"
        )

        if not color.isValid():
            return

        self.settings["background_color"] = color.name()
        self.settings = save_settings(self.settings)
        self.output.apply_settings(self.settings)
        self.update_background_controls()

    def update_background_controls(self):

        color = self.settings["background_color"]
        is_transparent = self.transparentOutput.isChecked()

        self.backgroundColorButton.setEnabled(not is_transparent)
        self.backgroundColorPreview.setEnabled(not is_transparent)
        self.backgroundColorPreview.setStyleSheet(
            f"background-color: {color}; border: 1px solid #888;"
        )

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
