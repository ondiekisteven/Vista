import json
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version
from PySide6.QtCore import QObject, Signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vista.app_version import APP_VERSION

RELEASE_API_URL = "https://api.github.com/repos/ondiekisteven/Vista/releases/latest"


def get_latest_release():
    request = Request(
        RELEASE_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Vista-update-checker",
        },
    )
    with urlopen(request, timeout=8) as response:
        release = json.loads(response.read().decode("utf-8"))
    print(release)


if __name__ == "__main__":
    get_latest_release()


get_latest_release()
