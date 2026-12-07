import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog

from .controller_window import ControllerWindow
from .helpers import resource_path
from .output import OutputWindow
from .remote_control import RemoteConnectionDialog, RemoteControlClient
from .logging_setup import configure_logging


def main():
    logger = configure_logging()
    logger.info("Application starting; arguments=%s", sys.argv[1:])
    remote_mode = "--remote" in sys.argv[1:]
    app = QApplication([sys.argv[0]])
    app.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

    active_remote = {"client": None, "controller": None}

    def attach_remote_controller(client):
        logger.info("Attaching remote controller window")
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
        logger.info("Opening remote output connection dialog")
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client, current_controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            logger.info("Remote output connection cancelled")
            client.close()
            return
        attach_remote_controller(client)
        current_controller.close()

    if remote_mode:
        logger.info("Starting in remote controller mode")
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            logger.info("Initial remote connection cancelled")
            client.close()
            return 0
        attach_remote_controller(client)
        app.aboutToQuit.connect(client.close)
        result = app.exec()
        logger.info("Application exiting with code %s", result)
        return result

    output = OutputWindow()
    controller = ControllerWindow(output)

    def connect_remote():
        client = RemoteControlClient()
        dialog = RemoteConnectionDialog(client, controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            client.close()
            return

        attach_remote_controller(client)
        controller.close()

    controller.connectRemoteRequested.connect(connect_remote)
    controller.show()
    output.show()
    result = app.exec()
    logger.info("Application exiting with code %s", result)
    return result
