import sys

from PySide6.QtWidgets import QApplication

from controller_window import ControllerWindow
from output import OutputWindow


app = QApplication(sys.argv)

output = OutputWindow()

controller = ControllerWindow(output)

controller.show()

output.show()

sys.exit(app.exec())