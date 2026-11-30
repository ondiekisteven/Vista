"""LAN WebSocket transport for a remote Vista controller."""

import hmac
import json
import secrets
import socket

from PySide6.QtCore import QObject, QTimer, Signal, QUrl
from PySide6.QtNetwork import QAbstractSocket, QHostAddress
from PySide6.QtWebSockets import QWebSocket, QWebSocketServer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)


REMOTE_PORT = 8765


def local_addresses():
    addresses = set()
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not address.startswith("127."):
                addresses.add(address)
    except OSError:
        pass

    if not addresses:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 9))
            address = probe.getsockname()[0]
            if not address.startswith("127."):
                addresses.add(address)
        except OSError:
            pass
        finally:
            probe.close()

    return sorted(addresses) or ["127.0.0.1"]


class RemoteControlServer(QObject):
    statusChanged = Signal(str)

    def __init__(self, controller, output, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.output = output
        self.pairing_code = secrets.token_hex(6).upper()
        self.remote_presentation_active = False
        self.clients = set()
        self.authorized_clients = set()
        self.auth_timers = {}
        self.server = QWebSocketServer(
            "Vista Remote Control",
            QWebSocketServer.SslMode.NonSecureMode,
            self,
        )
        self.server.newConnection.connect(self.accept_connection)

    def start(self):
        if self.server.isListening():
            return True
        address = QHostAddress(QHostAddress.SpecialAddress.AnyIPv4)
        if not self.server.listen(address, REMOTE_PORT):
            self.statusChanged.emit(f"Could not start remote control: {self.server.errorString()}")
            return False
        self.statusChanged.emit(f"Listening on port {REMOTE_PORT}")
        return True

    def stop(self):
        if self.server.isListening():
            self.server.close()
        for client in list(self.clients):
            client.close()
        self.clients.clear()
        self.authorized_clients.clear()
        self.statusChanged.emit("Remote control is off")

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

    def remove_client(self, client):
        self.clients.discard(client)
        self.authorized_clients.discard(client)
        self.auth_timers.pop(client, None)
        client.deleteLater()
        if self.server.isListening():
            self.statusChanged.emit("Listening for a remote controller")

    def handle_message(self, client, raw_message):
        try:
            message = json.loads(raw_message)
        except (TypeError, json.JSONDecodeError):
            client.close()
            return
        if not isinstance(message, dict):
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
                self.send(client, {"type": "error", "message": "A remote controller is already connected."})
                client.close()
                return
            if not valid:
                self.send(client, {"type": "error", "message": "Pairing code was not accepted."})
                client.close()
                return
            self.authorized_clients.add(client)
            auth_timer = self.auth_timers.pop(client, None)
            if auth_timer:
                auth_timer.stop()
            self.send_session(client)
            self.statusChanged.emit("A remote controller is connected")
            return

        command = message.get("type")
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

    def connect_to(self, host, code):
        host = host.strip()
        if host.startswith("ws://") or host.startswith("wss://"):
            address = host.rstrip("/")
        elif host.count(":") == 1 and host.rsplit(":", 1)[1].isdigit():
            address = f"ws://{host}"
        else:
            address = f"ws://{host}:{REMOTE_PORT}"
        self.code = code.strip().upper()
        self.authenticated_state = False
        self.failure_reported = False
        self.session = None
        self.socket.open(QUrl(address))
        self.timeout.start(10000)

    def send_authentication(self):
        self.socket.sendTextMessage(json.dumps({"type": "authenticate", "code": self.code}))

    def handle_message(self, raw_message):
        try:
            message = json.loads(raw_message)
        except (TypeError, json.JSONDecodeError):
            return
        if not isinstance(message, dict):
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
        form.addRow("Host address", self.hostInput)
        self.codeInput = QLineEdit()
        self.codeInput.setPlaceholderText("12-character code shown on the host")
        self.codeInput.setMaxLength(12)
        form.addRow("Pairing code", self.codeInput)
        layout.addLayout(form)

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

