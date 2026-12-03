import ctypes
import os
from pathlib import Path
import sys
import tempfile
import traceback


def report_startup_failure(error):
    details = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    data_dir = Path(os.getenv("LOCALAPPDATA", tempfile.gettempdir())) / "Vista"
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        with (data_dir / "startup.log").open("a", encoding="utf-8") as log_file:
            log_file.write("\n--- Vista startup failure ---\n")
            log_file.write(details)
    except OSError:
        pass

    message = "Vista could not start. Diagnostic details were saved to:\n{}".format(data_dir / "startup.log")
    if "--diagnostic" in sys.argv[1:]:
        message += "\n\n" + details[-3000:]
    try:
        ctypes.windll.user32.MessageBoxW(None, message, "Vista startup error", 0x10)
    except (AttributeError, OSError):
        sys.stderr.write(message + "\n")


def main():
    try:
        from vista.main import main as run_application
        return run_application()
    except Exception as error:
        report_startup_failure(error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
