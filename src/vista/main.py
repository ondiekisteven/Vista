import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog

from .controller_window import ControllerWindow
from .helpers import resource_path
from .output import OutputWindow
from .remote_control import RemoteConnectionDialog, RemoteControlClient


def main():
    remote_mode = "--remote" in sys.argv[1:]
    app = QApplication([sys.argv[0]])
    app.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

    if remote_mode:
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            client.close()
            return 0

        controller = ControllerWindow(client, remote_mode=True)
        client.sessionReceived.connect(controller.apply_remote_session)
        controller.apply_remote_session(client.session or {})
        client.disconnected.connect(
            lambda: controller.update_remote_status("Disconnected from output laptop. Close Vista and reconnect to continue.")
        )
        controller.show()
        app.aboutToQuit.connect(client.close)
        return app.exec()

    output = OutputWindow()
    controller = ControllerWindow(output)

    active_remote = {"client": None, "controller": None}

    def connect_remote():
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client, controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            client.close()
            return

        remote_controller = ControllerWindow(client, remote_mode=True)
        client.sessionReceived.connect(remote_controller.apply_remote_session)
        remote_controller.apply_remote_session(client.session or {})
        client.disconnected.connect(
            lambda: remote_controller.update_remote_status(
                "Disconnected from output laptop. Close Vista and reconnect to continue."
            )
        )
        active_remote["client"] = client
        active_remote["controller"] = remote_controller
        remote_controller.show()
        controller.close()

    controller.connectRemoteRequested.connect(connect_remote)
    controller.show()
    output.show()
    return app.exec()
