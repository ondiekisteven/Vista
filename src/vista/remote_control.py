"""LAN WebSocket transport for a remote Vista controller."""

import hmac
import json
import socket

from PySide6.QtCore import QObject, QTimer, Signal, Qt, QUrl
from PySide6.QtNetwork import QAbstractSocket, QHostAddress, QUdpSocket
from PySide6.QtWebSockets import QWebSocket, QWebSocketServer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)
from .logging_setup import get_logger

logger = get_logger("remote")


REMOTE_PORT = 8765
DISCOVERY_PORT = 8766


def local_addresses():
    addresses = set()
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not address.startswith("127."):
                addresses.add(address)
    except OSError:
        logger.exception("Could not resolve local network addresses")

    if not addresses:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 9))
            address = probe.getsockname()[0]
            if not address.startswith("127."):
                addresses.add(address)
        except OSError:
            logger.exception("Could not probe local network address")
        finally:
            probe.close()

    return sorted(addresses) or ["127.0.0.1"]


class RemoteControlServer(QObject):
    statusChanged = Signal(str)
    controllerChanged = Signal(object)

    def __init__(self, controller, output, pairing_code, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.output = output
        self.pairing_code = pairing_code
        self.remote_presentation_active = False
        self.clients = set()
        self.authorized_clients = set()
        self.controller_names = {}
        self.auth_timers = {}
        self.server = QWebSocketServer(
            "Vista Remote Control",
            QWebSocketServer.SslMode.NonSecureMode,
            self,
        )
        self.server.newConnection.connect(self.accept_connection)
        self.discovery_socket = QUdpSocket(self)
        self.advert_timer = QTimer(self)
        self.advert_timer.setInterval(1500)
        self.advert_timer.timeout.connect(self.advertise)

    def start(self):
        if self.server.isListening():
            return True
        address = QHostAddress(QHostAddress.SpecialAddress.AnyIPv4)
        if not self.server.listen(address, REMOTE_PORT):
            logger.error("Remote server failed to listen: %s", self.server.errorString())
            self.statusChanged.emit(f"Could not start remote control: {self.server.errorString()}")
            return False
        self.statusChanged.emit(f"Listening on port {REMOTE_PORT}")
        logger.info("Remote control listening on port %s", REMOTE_PORT)
        self.advertise()
        self.advert_timer.start()
        return True

    def stop(self):
        if self.server.isListening():
            logger.info("Remote control server stopping")
        self.advert_timer.stop()
        if self.server.isListening():
            self.server.close()
        for client in list(self.clients):
            client.close()
        self.clients.clear()
        self.authorized_clients.clear()
        self.controller_names.clear()
        self.controllerChanged.emit(None)
        self.statusChanged.emit("Remote control is off")

    def advertise(self):
        if not self.server.isListening():
            return
        payload = json.dumps({
            "service": "vista-output",
            "name": socket.gethostname(),
            "port": REMOTE_PORT,
        }).encode("utf-8")
        broadcast = QHostAddress(QHostAddress.SpecialAddress.Broadcast)
        self.discovery_socket.writeDatagram(payload, broadcast, DISCOVERY_PORT)

    def close(self):
        self.stop()

    def accept_connection(self):
        while self.server.hasPendingConnections():
            client = self.server.nextPendingConnection()
            if client is None:
                continue
            auth_timer = QTimer(client)
            auth_timer.setSingleShot(True)
            auth_timer.timeout.connect(client.close)
            auth_timer.start(10000)
            self.auth_timers[client] = auth_timer
            client.textMessageReceived.connect(
                lambda message, peer=client: self.handle_message(peer, message)
            )
            client.disconnected.connect(
                lambda peer=client: self.remove_client(peer)
            )
            self.clients.add(client)
            logger.info("Remote client connected from %s", client.peerAddress().toString())

    def remove_client(self, client):
        self.clients.discard(client)
        self.authorized_clients.discard(client)
        self.controller_names.pop(client, None)
        if not self.authorized_clients:
            self.controllerChanged.emit(None)
        self.auth_timers.pop(client, None)
        client.deleteLater()
        if self.server.isListening():
            self.statusChanged.emit("Listening for a remote controller")

    def handle_message(self, client, raw_message):
        try:
            message = json.loads(raw_message)
        except (TypeError, json.JSONDecodeError):
            logger.warning("Invalid JSON from remote client %s", client.peerAddress().toString())
            client.close()
            return
        if not isinstance(message, dict):
            logger.warning("Non-object message from remote client %s", client.peerAddress().toString())
            client.close()
            return

        if client not in self.authorized_clients:
            supplied = str(message.get("code", ""))
            another_controller = any(
                peer is not client for peer in self.authorized_clients
            )
            valid = message.get("type") == "authenticate" and hmac.compare_digest(
                supplied.encode("utf-8"), self.pairing_code.encode("utf-8")
            )
            if another_controller:
                logger.warning("Rejected additional remote controller")
                self.send(client, {"type": "error", "message": "A remote controller is already connected."})
                client.close()
                return
            if not valid:
                logger.warning("Remote authentication failed for %s", client.peerAddress().toString())
                self.send(client, {"type": "error", "message": "Pairing code was not accepted."})
                client.close()
                return
            self.authorized_clients.add(client)
            controller_name = str(message.get("name", "Remote controller")).strip()[:80]
            if not controller_name:
                controller_name = "Remote controller"
            self.controller_names[client] = controller_name
            self.controllerChanged.emit(controller_name)
            logger.info("Remote controller authenticated from %s", client.peerAddress().toString())
            auth_timer = self.auth_timers.pop(client, None)
            if auth_timer:
                auth_timer.stop()
            self.send_session(client)
            self.statusChanged.emit("A remote controller is connected")
            return

        command = message.get("type")
        logger.info("Remote command received: %s", command)
        if command == "present":
            text = message.get("text", "")
            if isinstance(text, str) and len(text) <= 20000:
                self.remote_presentation_active = bool(message.get("announcement", False))
                self.output.update_text(text, marquee=bool(message.get("marquee", False)))
        elif command == "save_announcement":
            text = message.get("text", "")
            if isinstance(text, str) and text.strip() and len(text) <= 20000:
                self.controller.save_remote_announcement(text.strip())
        elif command == "set_announcement_marquee":
            self.controller.set_announcement_marquee_from_remote(
                bool(message.get("enabled", False))
            )
        else:
            logger.warning("Ignoring unknown remote command: %s", command)

    @staticmethod
    def send(client, message):
        client.sendTextMessage(json.dumps(message, ensure_ascii=False))

    def current_session(self):
        return {
            "type": "session",
            "songs": self.controller.songs,
            "announcements": self.controller.announcements,
            "announcement_marquee": self.controller.settings["announcement_marquee"],
        }

    def send_session(self, client):
        self.send(client, self.current_session())

    def broadcast_session(self):
        session = self.current_session()
        for client in tuple(self.authorized_clients):
            self.send(client, session)


class RemoteControlClient(QObject):
    authenticated = Signal()
    connecting = Signal()
    sessionReceived = Signal(object)
    failed = Signal(str)
    disconnected = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.socket = QWebSocket()
        self.socket.setParent(self)
        self.socket.connected.connect(self.send_authentication)
        self.socket.textMessageReceived.connect(self.handle_message)
        self.socket.disconnected.connect(self.handle_disconnect)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.handle_timeout)
        self.code = ""
        self.authenticated_state = False
        self.failure_reported = False
        self.session = None
        self.host = ""
        self.port = REMOTE_PORT

    def connect_to(self, host, code):
        host = host.strip()
        if host.startswith("ws://") or host.startswith("wss://"):
            url = QUrl(host.rstrip("/"))
            self.host = url.host()
            self.port = url.port(REMOTE_PORT)
            if url.port(-1) < 0:
                url.setPort(self.port)
            address = url.toString()
        elif host.count(":") == 1 and host.rsplit(":", 1)[1].isdigit():
            self.host, port = host.rsplit(":", 1)
            self.port = int(port)
            address = f"ws://{self.host}:{self.port}"
        else:
            self.host = host
            self.port = REMOTE_PORT
            address = f"ws://{host}:{REMOTE_PORT}"
        self.code = code.strip().upper()
        logger.info("Connecting to remote Vista at %s:%s", self.host, self.port)
        self.authenticated_state = False
        self.failure_reported = False
        self.session = None
        self.socket.open(QUrl(address))
        self.timeout.start(10000)
        self.connecting.emit()

    def reconnect(self):
        if not self.host or not self.code:
            return False
        self.connect_to(f"{self.host}:{self.port}", self.code)
        return True

    def send_authentication(self):
        self.socket.sendTextMessage(json.dumps({
            "type": "authenticate",
            "code": self.code,
            "name": socket.gethostname(),
        }))

    def handle_message(self, raw_message):
        try:
            message = json.loads(raw_message)
        except (TypeError, json.JSONDecodeError):
            logger.warning("Invalid JSON received from remote Vista")
            return
        if not isinstance(message, dict):
            logger.warning("Ignoring non-object message received from remote Vista")
            return
        if message.get("type") == "session":
            self.session = message
            self.timeout.stop()
            if not self.authenticated_state:
                self.authenticated_state = True
                self.authenticated.emit()
            self.sessionReceived.emit(message)
        elif message.get("type") == "error":
            self.timeout.stop()
            self.report_failure(str(message.get("message", "Connection failed.")))

    def handle_disconnect(self):
        self.timeout.stop()
        if not self.authenticated_state:
            self.report_failure("Connection closed before Vista accepted the pairing code.")
        else:
            self.disconnected.emit()

    def handle_timeout(self):
        self.report_failure("Connection timed out. Check the host address and pairing code.")
        self.socket.close()

    def report_failure(self, message):
        if self.failure_reported:
            return
        self.failure_reported = True
        logger.warning("Remote connection failed: %s", message)
        self.failed.emit(message)

    @property
    def is_connected(self):
        return self.authenticated_state and self.socket.state() == QAbstractSocket.SocketState.ConnectedState

    def send_command(self, message):
        if self.is_connected:
            self.socket.sendTextMessage(json.dumps(message, ensure_ascii=False))
            return True
        return False

    def update_text(self, text, marquee=False, announcement=False):
        self.send_command({
            "type": "present",
            "text": text,
            "marquee": marquee,
            "announcement": announcement,
        })

    def set_marquee(self, enabled):
        return self.set_announcement_marquee(enabled)

    def set_announcement_marquee(self, enabled):
        return self.send_command({"type": "set_announcement_marquee", "enabled": enabled})

    def save_announcement(self, text):
        return self.send_command({"type": "save_announcement", "text": text})

    def close(self):
        self.timeout.stop()
        self.socket.close()


class RemoteConnectionDialog(QDialog):
    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.setWindowTitle("Connect to Vista Output")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Enter the output laptop's network address and pairing code."))

        form = QFormLayout()
        self.hostInput = QLineEdit()
        self.hostInput.setPlaceholderText("For example: 192.168.1.20")
        host_row = QVBoxLayout()
        host_row.addWidget(self.hostInput)
        self.scanButton = QPushButton("Find outputs on this network")
        self.scanButton.clicked.connect(self.scan_for_outputs)
        host_row.addWidget(self.scanButton)
        form.addRow("Host address", host_row)
        self.codeInput = QLineEdit()
        self.codeInput.setPlaceholderText("12-character code shown on the host")
        self.codeInput.setMaxLength(12)
        form.addRow("Pairing code", self.codeInput)
        layout.addLayout(form)

        self.discoveredList = QListWidget()
        self.discoveredList.setMaximumHeight(110)
        self.discoveredList.itemClicked.connect(self.select_discovered_output)
        layout.addWidget(self.discoveredList)

        self.statusLabel = QLabel("Both laptops must be on the same local network.")
        self.statusLabel.setWordWrap(True)
        layout.addWidget(self.statusLabel)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.connectButton = self.buttons.addButton("Connect", QDialogButtonBox.AcceptRole)
        self.connectButton.clicked.connect(self.try_connect)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.client.authenticated.connect(self.accept)
        self.client.failed.connect(self.show_error)
        self.discovery = RemoteDiscovery(self)
        self.discovery.deviceFound.connect(self.add_discovered_output)
        self.discovery.scanStarted.connect(self.scan_started)
        self.discovery.scanFinished.connect(self.scan_finished)
        self.discovery.scanFailed.connect(self.scan_failed)

    def try_connect(self):
        host = self.hostInput.text().strip()
        code = self.codeInput.text().strip()
        if not host or not code:
            self.statusLabel.setText("Enter both the host address and pairing code.")
            return
        self.connectButton.setEnabled(False)
        self.statusLabel.setText("Connecting to Vista...")
        self.client.connect_to(host, code)

    def show_error(self, message):
        self.statusLabel.setText(message)
        self.connectButton.setEnabled(True)

    def scan_for_outputs(self):
        self.discoveredList.clear()
        self.scanButton.setEnabled(False)
        self.discovery.scan()

    def scan_started(self):
        self.statusLabel.setText("Looking for Vista outputs on the local network...")

    def scan_finished(self):
        self.scanButton.setEnabled(True)
        if self.discoveredList.count() == 0:
            self.statusLabel.setText("No Vista outputs found. You can enter the host address manually.")
        else:
            self.statusLabel.setText("Select an output, enter its pairing code, then connect.")

    def add_discovered_output(self, host, name, port):
        label = f"{name} - {host}:{port}"
        for row in range(self.discoveredList.count()):
            if self.discoveredList.item(row).data(Qt.UserRole) == f"{host}:{port}":
                return
        item = QListWidgetItem(label)
        item.setData(Qt.UserRole, f"{host}:{port}")
        self.discoveredList.addItem(item)

    def select_discovered_output(self, item):
        self.hostInput.setText(item.data(Qt.UserRole))
        self.statusLabel.setText("Enter the pairing code shown in the selected output's Settings.")

    def scan_failed(self, message):
        self.scanButton.setEnabled(True)
        self.show_error(message)

    def closeEvent(self, event):
        self.discovery.stop()
        super().closeEvent(event)


class RemoteDiscovery(QObject):
    deviceFound = Signal(str, str, int)
    scanStarted = Signal()
    scanFinished = Signal()
    scanFailed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.socket = QUdpSocket(self)
        self.socket.readyRead.connect(self.read_datagrams)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish_scan)

    def scan(self):
        self.stop()
        share_flags = (
            QAbstractSocket.BindFlag.ShareAddress
            | QAbstractSocket.BindFlag.ReuseAddressHint
        )
        address = QHostAddress(QHostAddress.SpecialAddress.AnyIPv4)
        if not self.socket.bind(address, DISCOVERY_PORT, share_flags):
            logger.error("Remote discovery bind failed: %s", self.socket.errorString())
            self.scanFailed.emit(f"Could not listen for network discovery: {self.socket.errorString()}")
            return
        self.scanStarted.emit()
        self.timer.start(5000)

    def read_datagrams(self):
        while self.socket.hasPendingDatagrams():
            raw, sender, _sender_port = self.socket.readDatagram(self.socket.pendingDatagramSize())
            try:
                message = json.loads(bytes(raw).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                logger.debug("Ignoring malformed remote discovery datagram")
                continue
            if not isinstance(message, dict) or message.get("service") != "vista-output":
                continue
            try:
                port = int(message.get("port", REMOTE_PORT))
            except (TypeError, ValueError):
                logger.debug("Ignoring discovery datagram with invalid port")
                continue
            self.deviceFound.emit(sender.toString(), str(message.get("name", "Vista")), port)

    def finish_scan(self):
        self.stop()
        self.scanFinished.emit()

    def stop(self):
        self.timer.stop()
        if self.socket.state() == QAbstractSocket.SocketState.BoundState:
            self.socket.close()

