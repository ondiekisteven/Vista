import sys
from pathlib import Path

from PySide2.QtCore import QCoreApplication
from PySide2.QtGui import QIcon
from PySide2.QtWidgets import QApplication, QDialog

from .controller_window import ControllerWindow
from .helpers import resource_path
from .output import OutputWindow
from .remote_control import RemoteConnectionDialog, RemoteControlClient


def main():
    remote_mode = "--remote" in sys.argv[1:]
    if hasattr(sys, "_MEIPASS"):
        bundled_root = Path(sys._MEIPASS)
        for plugin_dir in (
            bundled_root / "PySide2" / "Qt" / "plugins",
            bundled_root / "PySide2" / "plugins",
        ):
            if plugin_dir.is_dir():
                QCoreApplication.addLibraryPath(str(plugin_dir))
                break
    app = QApplication([sys.argv[0]])
    app.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

    active_remote = {"client": None, "controller": None}

    def attach_remote_controller(client):
        remote_controller = ControllerWindow(client, remote_mode=True)
        client.sessionReceived.connect(remote_controller.apply_remote_session)
        remote_controller.apply_remote_session(client.session or {})
        remote_controller.changeRemoteRequested.connect(
            lambda window=remote_controller: connect_to_another_output(window)
        )
        active_remote["client"] = client
        active_remote["controller"] = remote_controller
        remote_controller.show()
        return remote_controller

    def connect_to_another_output(current_controller):
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client, current_controller)
        if dialog.exec_() != QDialog.Accepted:
            client.close()
            return
        attach_remote_controller(client)
        current_controller.close()

    if remote_mode:
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client)
        if dialog.exec_() != QDialog.Accepted:
            client.close()
            return 0
        attach_remote_controller(client)
        app.aboutToQuit.connect(client.close)
        return app.exec_()

    output = OutputWindow()
    controller = ControllerWindow(output)

    def connect_remote():
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client, controller)
        if dialog.exec_() != QDialog.Accepted:
            client.close()
            return

        attach_remote_controller(client)
        controller.close()

    controller.connectRemoteRequested.connect(connect_remote)
    controller.show()
    output.show()
    return app.exec_()
