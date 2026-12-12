import json
import shutil
import subprocess
import sys

from PySide6.QtCore import QThread, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QCloseEvent, QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QApplication,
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
    QMessageBox,
    QTextEdit,
    QStyle,
    QFrame,
    QScrollArea,
)

from .app_settings import (
    APP_NAME,
    DATA_DIR,
    load_settings,
    save_settings,
    update_remote_pairing_state,
)
from .helpers import resource_path
from .app_version import APP_VERSION
from .update_checker import InstallerDownloadWorker, UpdateCheckWorker
from .remote_control import REMOTE_PORT, RemoteControlServer, local_addresses
from .constants import *
from .logging_setup import get_logger

logger = get_logger("controller")

CONTROLLER_STYLE = """
QWidget {
    background: #f4f3ee;
    color: #25312f;
    font-family: Segoe UI;
    font-size: 13px;
}

QTabWidget::pane {
    border: 1px solid #e1e2dc;
    border-radius: 10px;
    background: #fafaf7;
    top: -1px;
}

QTabBar::tab {
    background: transparent;
    color: #687571;
    border: 1px solid transparent;
    padding: 10px 16px;
    margin-right: 4px;
    border-radius: 7px;
    font-weight: 600;
}

QTabBar::tab:selected { background: #e5efea; color: #17664f; }
QTabBar::tab:hover { color: #244d40; background: #ebece6; }

QWidget#Panel, QWidget#SettingsPanel {
    background: #fffefa;
    border: 1px solid #e1e2dc;
    border-radius: 10px;
}

QFrame#SettingsCard {
    background: #fffefa;
    border: 1px solid #e5e6df;
    border-radius: 9px;
}

QLabel#SettingsGroupTitle { color: #527066; font-size: 11px; font-weight: 700; }
QScrollArea#SettingsScrollArea { border: 0; background: transparent; }
QScrollArea#SettingsScrollArea QWidget#SettingsContent { background: transparent; }
QLabel#SectionTitle { color: #20342d; font-size: 19px; font-weight: 700; }
QLabel#MutedText { color: #718078; font-size: 12px; }

QLineEdit, QTextEdit, QSpinBox {
    background: #ffffff;
    color: #25312f;
    border: 1px solid #d8ddd7;
    border-radius: 7px;
    padding: 9px 10px;
    selection-background-color: #26765c;
}
QLineEdit:focus, QTextEdit:focus, QSpinBox:focus { border-color: #37866a; }
QSpinBox::up-button, QSpinBox::down-button { width: 20px; border: 0; background: #edf2ed; }

QListWidget {
    background: #ffffff;
    border: 1px solid #e0e4de;
    border-radius: 8px;
    outline: 0;
    padding: 6px;
}
QListWidget::item { color: #34443e; border-radius: 6px; padding: 9px 10px; margin: 2px; }
QListWidget::item:hover { background: #f1f5f1; }
QListWidget::item:selected {
    background: #e2f0e9;
    color: #155c45;
    border-left: 3px solid #318064;
    padding-left: 7px;
}

QPushButton {
    background: #26765c;
    color: #ffffff;
    border: 0;
    border-radius: 7px;
    padding: 9px 15px;
    font-weight: 600;
}
QPushButton:hover { background: #1e684f; }
QPushButton:pressed { background: #18583f; }
QPushButton#PrimaryActionButton {
    background: #17694f;
    padding: 11px 18px;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#PrimaryActionButton:hover { background: #125b43; }
QPushButton#SecondaryActionButton {
    background: #eef1eb;
    color: #40544b;
    border: 1px solid #d8ded6;
}
QPushButton#SecondaryActionButton:hover { background: #e3eae2; color: #29473a; }
QPushButton:disabled { background: #e5e8e2; color: #929b94; }

QCheckBox { spacing: 8px; color: #34443e; }
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #cbd4cb;
    background: #ffffff;
}
QCheckBox::indicator:checked { background: #26765c; border-color: #26765c; }
QSplitter::handle { background: #f4f3ee; }
QSplitter::handle:horizontal { width: 10px; }
"""


class ControllerWindow(QWidget):
    connectRemoteRequested = Signal()
    changeRemoteRequested = Signal()

    def __init__(self, output, remote_mode=False):
        super().__init__()

        logger.info("Creating controller window (remote_mode=%s)", remote_mode)

        self.output = output
        self.remote_mode = remote_mode
        self.settings = load_settings()
        if not self.remote_mode:
            self.settings = update_remote_pairing_state(self.settings)

        self.songs = []
        self.filtered_songs = []
        self.current_slides = []

        self.setWindowTitle(APP_NAME)
        self.setObjectName("HostControllerWindow")
        
        self.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

        self.resize(1100, 700)
        self.setFont(QFont("Segoe UI", 10))
        self.apply_theme()

        self.announcementMode = False
        self.announcements = []
        self.currentSlideOnOutputIndex = None
        self.update_check_thread = None
        self.update_check_worker = None
        self.installer_download_thread = None
        self.installer_download_worker = None
        self.update_check_automatic = False
        self.remoteServer = None if remote_mode else RemoteControlServer(
            self, output, self.settings["remote_pairing_code"], self
        )

        self.build_ui()
        logger.info("Controller UI built")

        self.load_library()
        if self.remoteServer:
            self.remoteServer.statusChanged.connect(self.update_remote_status)
            self.remoteServer.controllerChanged.connect(self.show_remote_controller)
            if self.settings["remote_control_enabled"]:
                self.set_remote_control_enabled(True)
        if not self.remote_mode:
            if self.settings['check_for_updates_on_startup']:
                QTimer.singleShot(1500, lambda: self.check_for_updates(automatic=True))

    ####################################################################
    # UI
    ####################################################################

    def build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(10)

        self.remoteControlBanner = QLabel()
        self.remoteControlBanner.setAlignment(Qt.AlignCenter)
        self.remoteControlBanner.setStyleSheet("background: #9b2525; color: white; padding: 10px; font-size: 15px; font-weight: 700; border-radius: 7px;")
        self.remoteControlBanner.hide()
        root.addWidget(self.remoteControlBanner)

        content = QWidget()
        contentLayout = QHBoxLayout(content)
        contentLayout.setContentsMargins(0, 0, 0, 0)
        contentLayout.setSpacing(12)
        root.addWidget(content)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)
        contentLayout.addWidget(splitter)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)

        ###########################################################
        # LEFT SIDE (Song Library)
        ###########################################################

        tabs.addTab(self.build_song_left_pane(), "Songs")
        tabs.addTab(self.build_announcements_page(), "Announcements")
        settings_page = self.build_remote_status_page() if self.remote_mode else self.build_settings_page()
        tabs.addTab(settings_page, "Connection" if self.remote_mode else "Settings")
        ###########################################################
        # RIGHT SIDE (Slides)
        ###########################################################

        right = QWidget()
        right.setObjectName("Panel")
        rightLayout = QVBoxLayout(right)
        rightLayout.setContentsMargins(18, 18, 18, 18)
        rightLayout.setSpacing(12)

        self.songTitle = QLabel("No Song Selected")
        self.songTitle.setObjectName("SectionTitle")

        self.slideCount = QLabel("0 slides")
        self.slideCount.setObjectName("MutedText")

        self.singleLineOutput = QCheckBox("Single line")
        self.singleLineOutput.setToolTip("Ignore the slide's line breaks and reflow its text to fill the output")
        self.singleLineOutput.setChecked(self.settings["single_line_output"])
        self.singleLineOutput.toggled.connect(self.set_single_line_output)

        rightHeader = QHBoxLayout()
        rightHeader.addWidget(self.songTitle)
        rightHeader.addStretch()
        rightHeader.addWidget(self.singleLineOutput)
        rightHeader.addWidget(self.slideCount)

        rightLayout.addLayout(rightHeader)

        self.slideList = QListWidget()
        self.slideList.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.slideList.currentRowChanged.connect(
            self.slide_selected
        )

        rightLayout.addWidget(self.slideList)

        ###########################################################

        splitter.addWidget(tabs)
        splitter.addWidget(right)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)


    def build_song_left_pane(self):
        
        left = QWidget()
        left.setObjectName("Panel")
        leftLayout = QVBoxLayout(left)
        leftLayout.setContentsMargins(18, 18, 18, 18)
        leftLayout.setSpacing(12)

        title = QLabel("Songs")
        title.setObjectName("SectionTitle")

        self.songCount = QLabel("0 songs")
        self.songCount.setObjectName("MutedText")

        leftHeader = QHBoxLayout()
        leftHeader.addWidget(title)
        leftHeader.addStretch()
        leftHeader.addWidget(self.songCount)

        leftLayout.addLayout(leftHeader)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search songs...")
        self.search.textChanged.connect(self.filter_songs)

        leftLayout.addWidget(self.search)

        self.songList = QListWidget()
        self.songList.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.songList.currentRowChanged.connect(
            self.song_selected
        )

        leftLayout.addWidget(self.songList)

        return left

    def build_announcements_page(self):
        page = QWidget()
        panelLayout = QVBoxLayout(page)
        panelLayout.setContentsMargins(18, 18, 18, 18)
        panelLayout.setSpacing(12)

        title = QLabel("Announcements")
        title.setObjectName("SectionTitle")
        panelLayout.addWidget(title)
        panelLayout.addWidget(QLabel("Save messages for quick access during a service."))

        self.announcementInput = QTextEdit()
        self.announcementInput.setPlaceholderText("Write an announcement")
        self.announcementInput.setMaximumHeight(110)
        panelLayout.addWidget(self.announcementInput)

        buttons = QHBoxLayout()
        saveButton = QPushButton("Save")
        saveButton.setObjectName("SecondaryActionButton")
        saveButton.clicked.connect(self.save_announcement)
        presentButton = QPushButton("Present")
        presentButton.setObjectName("PrimaryActionButton")
        presentButton.setIcon(presentButton.style().standardIcon(QStyle.SP_MediaPlay))
        presentButton.setMinimumHeight(42)
        presentButton.clicked.connect(self.present_announcement)
        buttons.addWidget(saveButton)
        buttons.addWidget(presentButton)
        # Delete remains hidden for now; recent announcements are kept intact.
        panelLayout.addLayout(buttons)

        panelLayout.addWidget(QLabel("Recent announcements"))
        self.announcementList = QListWidget()
        self.announcementList.currentRowChanged.connect(self.announcement_selected)
        panelLayout.addWidget(self.announcementList, 1)

        self.announcementMarquee = QCheckBox("Enable marquee for announcements")
        self.announcementMarquee.setChecked(self.settings["announcement_marquee"])
        self.announcementMarquee.toggled.connect(self.announcement_marquee_changed)
        panelLayout.addWidget(self.announcementMarquee)
        self.load_announcements()
        return page

    def build_remote_status_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        title = QLabel("Remote controller")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)
        layout.addWidget(QLabel("Presentation commands are sent to the connected output laptop."))
        initially_connected = self.output.is_connected
        self.remoteStatus = QLabel(
            "Connected to output laptop" if initially_connected else "Disconnected from output laptop."
        )
        self.remoteStatus.setObjectName("MutedText")
        self.remoteStatus.setWordWrap(True)
        layout.addWidget(self.remoteStatus)
        self.remoteReconnectButton = QPushButton("Reconnect")
        self.remoteReconnectButton.clicked.connect(lambda: self.output.reconnect())
        layout.addWidget(self.remoteReconnectButton)
        self.changeRemoteButton = QPushButton("Find or connect to another output")
        self.changeRemoteButton.setObjectName("SecondaryActionButton")
        self.changeRemoteButton.clicked.connect(lambda: self.changeRemoteRequested.emit())
        layout.addWidget(self.changeRemoteButton)
        self.output.connecting.connect(lambda: self.update_remote_status("Connecting to output laptop..."))
        self.output.authenticated.connect(lambda: self.update_remote_status("Connected to output laptop"))
        self.output.failed.connect(lambda message: self.update_remote_status(f"Connection failed: {message}"))
        self.output.disconnected.connect(lambda: self.update_remote_status("Disconnected from output laptop."))
        self.remoteReconnectButton.setEnabled(not initially_connected)
        layout.addStretch()
        return page

    def build_settings_page(self):
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setObjectName("SettingsScrollArea")
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("SettingsContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("Settings")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)
        subtitle = QLabel("Configure the output and remote connection.")
        subtitle.setObjectName("MutedText")
        layout.addWidget(subtitle)

        self.darkThemeEnabled = QCheckBox("Use dark theme")
        self.darkThemeEnabled.setChecked(self.settings["dark_theme"])
        self.darkThemeEnabled.toggled.connect(self.set_dark_theme)
        layout.addWidget(self.darkThemeEnabled)

        output_card, output_layout = self.create_settings_card("OUTPUT")

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignLeft)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)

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

        output_layout.addLayout(form)
        layout.addWidget(output_card)

        remote_card, remote_layout = self.create_settings_card("REMOTE ACCESS")
        self.remoteControlEnabled = QCheckBox("Listen for remote controllers")
        self.remoteControlEnabled.setChecked(self.settings["remote_control_enabled"])
        self.remoteControlEnabled.toggled.connect(self.set_remote_control_enabled)
        remote_layout.addWidget(self.remoteControlEnabled)

        self.remotePersistentInfo = QLabel(
            "Vista remembers this setting. The pairing code survives restarts and changes after listening has been off for 3 hours."
        )
        self.remotePersistentInfo.setObjectName("MutedText")
        self.remotePersistentInfo.setWordWrap(True)
        remote_layout.addWidget(self.remotePersistentInfo)

        self.remoteStatus = QLabel("Remote control is off")
        self.remoteStatus.setObjectName("MutedText")
        self.remoteStatus.setWordWrap(True)
        remote_layout.addWidget(self.remoteStatus)

        remote_code = self.remoteServer.pairing_code
        addresses = ", ".join(f"{address}:{REMOTE_PORT}" for address in local_addresses())
        self.remoteConnectionInfo = QLabel(
            f"Host: {addresses}\nPairing code: {remote_code}"
        )
        self.remoteConnectionInfo.setWordWrap(True)
        self.remoteConnectionInfo.setTextInteractionFlags(Qt.TextSelectableByMouse)
        remote_layout.addWidget(self.remoteConnectionInfo)

        self.connectRemoteButton = QPushButton("Connect to another Vista output")
        self.connectRemoteButton.setObjectName("SecondaryActionButton")
        self.connectRemoteButton.clicked.connect(lambda: self.connectRemoteRequested.emit())
        remote_layout.addWidget(self.connectRemoteButton)
        layout.addWidget(remote_card)

        updates_card, updates_layout = self.create_settings_card("VISTA")
        update_title = QLabel(f"Vista {APP_VERSION}")
        update_title.setObjectName("MutedText")
        updates_layout.addWidget(update_title)
        if self.settings['check_for_updates_on_startup']:
            self.updateStatus = QLabel(UPDATES_CHECKED_AT_STARTUP)
        else: 
            self.updateStatus = QLabel(UPDATES_NOT_CHECKED_AT_STARTUP)
        self.updateStatus.setObjectName("MutedText")
        self.updateStatus.setWordWrap(True)
        updates_layout.addWidget(self.updateStatus)

        self.checkUpdatesOnStartup = QCheckBox("Check for Updates at startup")
        self.checkUpdatesOnStartup.setChecked(self.settings["check_for_updates_on_startup"])
        self.checkUpdatesOnStartup.toggled.connect(self.set_check_updates)
        updates_layout.addWidget(self.checkUpdatesOnStartup)

        self.checkUpdatesButton = QPushButton("Check for updates")
        self.checkUpdatesButton.setObjectName("SecondaryActionButton")
        self.checkUpdatesButton.clicked.connect(self.check_for_updates)
        updates_layout.addWidget(self.checkUpdatesButton)
        layout.addWidget(updates_card)

        layout.addStretch()
        scroll_area.setWidget(content)
        page_layout.addWidget(scroll_area)

        self.update_background_controls()

        return page

    @staticmethod
    def create_settings_card(title):
        card = QFrame()
        card.setObjectName("SettingsCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("SettingsGroupTitle")
        layout.addWidget(heading)
        return card, layout

    def check_for_updates(self, automatic=False):
        logger.info("Update check requested (automatic=%s)", automatic)
        if (self.update_check_thread and self.update_check_thread.isRunning()) or (
            self.installer_download_thread and self.installer_download_thread.isRunning()
        ):
            return

        self.update_check_automatic = automatic
        self.checkUpdatesButton.setEnabled(False)
        self.updateStatus.setText("Checking GitHub for updates...")
        self.update_check_thread = QThread(self)
        self.update_check_worker = UpdateCheckWorker()
        self.update_check_worker.moveToThread(self.update_check_thread)
        self.update_check_thread.started.connect(self.update_check_worker.run)
        self.update_check_worker.finished.connect(self.handle_update_check_result)
        self.update_check_worker.failed.connect(self.handle_update_check_error)
        self.update_check_worker.finished.connect(self.update_check_thread.quit)
        self.update_check_worker.failed.connect(self.update_check_thread.quit)
        self.update_check_thread.finished.connect(self.update_check_worker.deleteLater)
        self.update_check_thread.start()

    def handle_update_check_result(self, version, url, installer_url, available):
        self.update_check_finished(version, url, installer_url, available, self.update_check_automatic)

    def handle_update_check_error(self, error):
        logger.error("Update check failed: %s", error)
        self.update_check_failed(error, self.update_check_automatic)

    def update_check_finished(self, version, url, installer_url, available, automatic):
        if available:
            logger.info("Update found for %s", version)
            self.checkUpdatesButton.setEnabled(False)
            self.updateStatus.setText(f"Update available: {version}")
            answer = QMessageBox.information(
                self,
                "Vista update available",
                f"Vista {version} is available. Download and install it now?",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if answer == QMessageBox.Yes:
                logger.info("User accepted downloading installer for %s", version)
                self.updateStatus.setText(f"Vista {version} is available. Downloading installer...")
                self.start_installer_download(version, installer_url)
            else: 
                logger.info("User declined downloading installer.")
        else:
            self.checkUpdatesButton.setEnabled(True)
            self.updateStatus.setText("Vista is up to date.")
            if not automatic:
                QMessageBox.information(self, "No updates", "You're using the latest version of Vista.")

    def start_installer_download(self, version, installer_url):
        logger.info("Starting installer download for %s", version)
        self.checkUpdatesButton.setEnabled(False)
        self.installer_download_thread = QThread(self)
        self.installer_download_worker = InstallerDownloadWorker(version, installer_url)
        self.installer_download_worker.moveToThread(self.installer_download_thread)
        self.installer_download_thread.started.connect(self.installer_download_worker.run)
        self.installer_download_worker.finished.connect(self.handle_installer_downloaded)
        self.installer_download_worker.failed.connect(self.handle_installer_download_failed)
        self.installer_download_worker.finished.connect(self.installer_download_thread.quit)
        self.installer_download_worker.failed.connect(self.installer_download_thread.quit)
        self.installer_download_thread.finished.connect(self.installer_download_worker.deleteLater)
        self.installer_download_thread.start()

    def handle_installer_downloaded(self, version, installer_path):
        logger.info("Installer download completed for %s", version)
        self.checkUpdatesButton.setEnabled(True)
        self.updateStatus.setText(f"Vista {version} is downloaded and ready to install.")
        answer = QMessageBox.information(
            self,
            "Vista update ready",
            f"Vista {version} has been downloaded. Install it and restart Vista now?",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Yes,
        )
        if answer != QMessageBox.Yes:
            return

        try:
            # The Inno Setup installer requests elevation through its configured UAC prompt.
            subprocess.Popen([
                installer_path,
                "/SILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                "/SP-",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
            ])
            logger.info("Launching installer for %s", version)
        except OSError as error:
            logger.exception("Could not launch installer")
            QMessageBox.warning(self, "Could not start update", f"The installer could not be started: {error}")
            return
        QApplication.instance().quit()

    def handle_installer_download_failed(self, error):
        logger.error("Installer download failed: %s", error)
        self.checkUpdatesButton.setEnabled(True)
        self.updateStatus.setText("Could not download the update.")
        QMessageBox.warning(
            self,
            "Update download failed",
            f"Vista could not download the installer. Check your internet connection and try again.\n\n{error}",
        )

    def update_check_failed(self, _error, automatic):
        self.checkUpdatesButton.setEnabled(True)
        self.updateStatus.setText("Could not check for updates.")
        logger.error("Update check failed: %s", _error)
        if not automatic:
            QMessageBox.warning(
                self,
                "Update check failed",
                "Vista could not reach GitHub. Check your internet connection and try again.",
            )

    ####################################################################
    # Library
    ####################################################################

    def load_library(self):

        if self.remote_mode:
            return

        lyrics_file = DATA_DIR / "lyrics.json"

        # First run
        if not lyrics_file.exists():
            logger.info("Installing default song library at %s", lyrics_file)
            shutil.copy(
                resource_path("data/lyrics.json"),
                lyrics_file
            )

        try:
            with open(lyrics_file, "r", encoding="utf8") as f:
                self.songs = json.load(f)
        except (OSError, json.JSONDecodeError):
            logger.exception("Could not load song library from %s", lyrics_file)
            raise

        self.filtered_songs = self.songs.copy()

        self.populate_song_list()
        logger.info("Loaded %s songs", len(self.songs))

    def populate_song_list(self):

        self.songList.clear()

        for song in self.filtered_songs:

            self.songList.addItem(song["title"])

        self.songCount.setText(f"{len(self.filtered_songs)} songs")

        # if self.songList.count():
        #     self.songList.setCurrentRow(0)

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
        logger.debug("Song list filtered; %s results", len(self.filtered_songs))

    ####################################################################
    # Announcement
    ####################################################################

    def load_announcements(self):
        if self.remote_mode:
            self.announcements = []
            self.announcementList.clear()
            return
        path = DATA_DIR / "announcements.json"
        try:
            with open(path, "r", encoding="utf8") as file:
                data = json.load(file)
            if isinstance(data, list):
                self.announcements = [item.strip() for item in data if isinstance(item, str) and item.strip()]
        except (OSError, json.JSONDecodeError):
            logger.exception("Could not load announcements from %s", path)
            self.announcements = []

        self.announcementList.blockSignals(True)
        self.announcementList.clear()
        for message in self.announcements:
            self.announcementList.addItem(message.replace("\n", " "))
        self.announcementList.blockSignals(False)
        logger.info("Loaded %s announcements", len(self.announcements))

    def persist_announcements(self):
        path = DATA_DIR / "announcements.json"
        try:
            with open(path, "w", encoding="utf8") as file:
                json.dump(self.announcements, file, ensure_ascii=False, indent=2)
        except OSError:
            logger.exception("Could not save announcements to %s", path)
            raise
        logger.info("Saved announcements (%s entries)", len(self.announcements))

    def save_remote_announcement(self, message):
        if message in self.announcements:
            self.announcements.remove(message)
        self.announcements.insert(0, message)
        self.persist_announcements()
        self.load_announcements()
        if self.remoteServer:
            self.remoteServer.broadcast_session()

    def apply_remote_session(self, session):
        logger.info("Applying remote session")
        self.songs = session.get("songs", [])
        self.filtered_songs = self.songs.copy()
        self.populate_song_list()

        self.announcements = session.get("announcements", [])
        self.announcementList.blockSignals(True)
        self.announcementList.clear()
        for message in self.announcements:
            self.announcementList.addItem(message.replace("\n", " "))
        self.announcementList.blockSignals(False)

        enabled = bool(session.get("announcement_marquee", False))
        self.settings["announcement_marquee"] = enabled
        self.announcementMarquee.blockSignals(True)
        self.announcementMarquee.setChecked(enabled)
        self.announcementMarquee.blockSignals(False)

    def save_announcement(self):
        message = self.announcementInput.toPlainText().strip()
        if not message:
            return
        logger.info("Save announcement requested (remote=%s)", self.remote_mode)
        if self.remote_mode:
            if not self.output.save_announcement(message):
                QMessageBox.warning(self, "Remote connection lost", "Reconnect to the output laptop before saving.")
            return
        if message in self.announcements:
            self.announcements.remove(message)
        self.announcements.insert(0, message)
        self.persist_announcements()
        self.load_announcements()
        self.announcementList.setCurrentRow(0)
        if self.remoteServer:
            self.remoteServer.broadcast_session()

    def announcement_selected(self, row):
        if row < 0 or row >= len(self.announcements):
            return
        message = self.announcements[row]
        self.announcementInput.setPlainText(message)

    def present_announcement(self):
        message = self.announcementInput.toPlainText().strip()
        if not message:
            return
        logger.info("Presenting announcement (%s characters)", len(message))
        self.current_slides = [message]
        self.songTitle.setText("Announcement")
        self.announcementMode = True
        self.populate_slide_list()

    def delete_announcement(self):
        row = self.announcementList.currentRow()
        if row < 0 or row >= len(self.announcements):
            return
        logger.info("Deleting announcement at row %s", row)
        del self.announcements[row]
        self.persist_announcements()
        self.load_announcements()

    def announcement_marquee_changed(self, enabled):
        logger.info("Announcement marquee changed to %s", enabled)
        if self.remote_mode:
            self.settings["announcement_marquee"] = enabled
            if not self.output.set_announcement_marquee(enabled):
                QMessageBox.warning(self, "Remote connection lost", "The marquee setting could not reach the output laptop.")
            return
        self.settings["announcement_marquee"] = enabled
        self.settings = save_settings(self.settings)
        if (self.announcementMode and self.currentSlideOnOutputIndex is not None) or (
            self.remoteServer and self.remoteServer.remote_presentation_active
        ):
            self.output.set_marquee(enabled)
        if self.remoteServer:
            self.remoteServer.broadcast_session()


    ####################################################################
    # Song Selection
    ####################################################################

    def song_selected(self, row):

        if row < 0:
            return

        song = self.filtered_songs[row]
        logger.info("Song selected: %s", song.get("title", "<untitled>"))

        self.songTitle.setText(song["title"])
        self.announcementMode = False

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

        self.slideCount.setText(f"{self.slideList.count()} slides")

    ####################################################################
    # Slide Selection
    ####################################################################

    def slide_selected(self, row):

        if row < 0:
            return

        slide = self.current_slides[row]
        logger.info("Slide selected (%s of %s)", row + 1, len(self.current_slides))
        self.currentSlideOnOutputIndex = row
        if self.remoteServer and not self.remote_mode:
            self.remoteServer.remote_presentation_active = False
        # print(f"SLIDE: {slide}, type: {type(slide)}")

        self.output.update_text(
            slide,
            marquee=self.announcementMode and self.settings["announcement_marquee"],
            announcement=self.announcementMode,
        )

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
        logger.info("Output settings changed")
        self.output.apply_settings(self.settings)
        self.update_background_controls()

    def set_single_line_output(self, enabled):
        self.settings["single_line_output"] = bool(enabled)
        self.settings = save_settings(self.settings)
        self.output.apply_settings(self.settings)
        if self.currentSlideOnOutputIndex is not None:
            self.slide_selected(self.currentSlideOnOutputIndex)

    def apply_theme(self):
        dark_style = """
QWidget { background: #202522; color: #e2e8e3; }
QTabWidget::pane { border-color: #39423d; background: #272d29; }
QTabBar::tab { color: #aebbb2; }
QTabBar::tab:selected { background: #35483e; color: #a2e0c0; }
QTabBar::tab:hover { color: #e2e8e3; background: #303a34; }
QWidget#Panel, QWidget#SettingsPanel { background: #292f2b; border-color: #3c4640; }
QFrame#SettingsCard { background: #292f2b; border-color: #3c4640; }
QLabel#SettingsGroupTitle { color: #a2c9b2; }
QLabel#MutedText { color: #a3afa7; }
QLabel#SectionTitle { color: #e4eee7; }
QLineEdit, QTextEdit, QSpinBox, QListWidget { background: #1f2421; color: #e2e8e3; border-color: #424d46; }
QListWidget::item { color: #d1dbd4; }
QListWidget::item:hover { background: #303a34; }
QListWidget::item:selected { background: #315341; color: #c2f0d5; border-left-color: #54a579; }
QCheckBox { color: #d1dbd4; }
QCheckBox::indicator { background: #1f2421; border-color: #59665e; }
QPushButton#SecondaryActionButton { background: #343d37; color: #d5e0d8; border-color: #4a574f; }
QSplitter::handle { background: #202522; }
"""
        theme = dark_style if self.settings.get("dark_theme", True) else ""
        self.setStyleSheet(CONTROLLER_STYLE + theme + "\nQWidget#HostControllerWindow[remoteActive='true'] { border: 4px solid #e54848; border-radius: 8px; }")

    def set_dark_theme(self, enabled):
        self.settings["dark_theme"] = bool(enabled)
        self.settings = save_settings(self.settings)
        self.apply_theme()

    def show_remote_controller(self, name):
        active = bool(name)
        self.remoteControlBanner.setVisible(active)
        if active:
            self.remoteControlBanner.setText(f"REMOTE CONTROL ACTIVE · {name}")
        self.setProperty("remoteActive", active)
        self.apply_theme()

    def set_check_updates(self, enabled):
        logger.info("Check for updates on startup set to %s", enabled)
        self.settings['check_for_updates_on_startup'] = enabled
        if self.settings['check_for_updates_on_startup']:
            self.updateStatus.setText(UPDATES_CHECKED_AT_STARTUP)
        else: 
            self.updateStatus.setText(UPDATES_NOT_CHECKED_AT_STARTUP)
        save_settings(self.settings)

    def set_remote_control_enabled(self, enabled):
        if self.remote_mode or not self.remoteServer:
            return
        logger.info("Remote control enabled state changed to %s", enabled)
        self.settings["remote_control_enabled"] = bool(enabled)
        self.settings = update_remote_pairing_state(self.settings)
        self.remoteServer.pairing_code = self.settings["remote_pairing_code"]
        self.update_remote_connection_info()

        if enabled and not self.remoteServer.start():
            self.settings["remote_control_enabled"] = False
            self.settings = update_remote_pairing_state(self.settings)
            self.remoteServer.pairing_code = self.settings["remote_pairing_code"]
            self.update_remote_connection_info()
            self.remoteControlEnabled.blockSignals(True)
            self.remoteControlEnabled.setChecked(False)
            self.remoteControlEnabled.blockSignals(False)
        elif not enabled:
            self.remoteServer.stop()

    def update_remote_status(self, message):
        if hasattr(self, "remoteStatus"):
            self.remoteStatus.setText(message)
        if hasattr(self, "remoteReconnectButton"):
            self.remoteReconnectButton.setEnabled(
                message.startswith(("Disconnected", "Connection failed"))
            )

    def update_remote_connection_info(self):
        if not hasattr(self, "remoteConnectionInfo") or not self.remoteServer:
            return
        addresses = ", ".join(f"{address}:{REMOTE_PORT}" for address in local_addresses())
        self.remoteConnectionInfo.setText(
            f"Host: {addresses}\nPairing code: {self.remoteServer.pairing_code}"
        )

    def set_announcement_marquee_from_remote(self, enabled):
        logger.info("Announcement marquee changed remotely to %s", enabled)
        self.announcementMarquee.setChecked(enabled)
        if self.remoteServer:
            self.remoteServer.broadcast_session()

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


    def keyPressEvent(self, event):
        # all keyboard shortcuts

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
        logger.info("Controller window closing")
        try:
            if self.remoteServer:
                self.remoteServer.close()
            if self.output:
                self.output.close()
        finally:
            event.accept()
