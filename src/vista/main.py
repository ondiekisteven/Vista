import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .controller_window import ControllerWindow
from .helpers import resource_path
from .output import OutputWindow


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(resource_path("assets/icon.ico"))))

    output = OutputWindow()
    controller = ControllerWindow(output)
    controller.show()
    output.show()

    return app.exec()
