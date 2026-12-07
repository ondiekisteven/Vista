import json
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version
from PySide6.QtCore import QObject, Signal

from .app_version import APP_VERSION
from .app_settings import DATA_DIR
from .logging_setup import get_logger

logger = get_logger("updates")


RELEASE_API_URL = "https://api.github.com/repos/ondiekisteven/Vista/releases/latest"
USER_AGENT = "Vista-update-checker"


def get_latest_release():
    logger.info("Checking GitHub for the latest release")
    request = Request(
        RELEASE_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        },
    )
    with urlopen(request, timeout=8) as response:
        release = json.loads(response.read().decode("utf-8"))

    tag = release.get("tag_name", "")
    release_url = release.get("html_url", "")
    if not tag or not release_url:
        raise ValueError("GitHub returned an incomplete release")

    installer_url = None
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        url = asset.get("browser_download_url", "")
        if name.lower().endswith(".exe") and "setup" in name.lower() and url.startswith("https://"):
            installer_url = url
            break

    current = re.sub(r"^[vV]", "", APP_VERSION)
    latest = re.sub(r"^[vV]", "", tag)
    try:
        update_available = Version(latest) > Version(current)
    except InvalidVersion as error:
        raise ValueError("The app or release version is invalid") from error

    return tag, release_url, installer_url, update_available


def download_installer(version, installer_url):
    """Download the selected release installer to Vista's per-user update folder."""
    if not installer_url.startswith("https://github.com/"):
        raise ValueError("GitHub returned an invalid installer URL")

    logger.info("Installer download starting for version %s", version)
    safe_version = re.sub(r"[^A-Za-z0-9._-]", "_", version)
    update_dir = DATA_DIR / "updates"
    update_dir.mkdir(parents=True, exist_ok=True)
    destination = update_dir / f"Vista_Setup_{safe_version}.exe"
    request = Request(installer_url, headers={"User-Agent": USER_AGENT})
    temporary = destination.with_suffix(".exe.part")
    try:
        with urlopen(request, timeout=30) as response, temporary.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
        if temporary.stat().st_size == 0:
            raise ValueError("The downloaded installer is empty")
        temporary.replace(destination)
    except Exception:
        logger.exception("Installer download failed for version %s", version)
        temporary.unlink(missing_ok=True)
        raise
    return str(destination)


class UpdateCheckWorker(QObject):
    finished = Signal(str, str, str, bool)
    failed = Signal(str)

    def run(self):
        try:
            tag, url, installer_url, available = get_latest_release()
            self.finished.emit(tag, url, installer_url or "", available)
        except (URLError, TimeoutError, ValueError, json.JSONDecodeError) as error:
            logger.exception("Update check failed")
            self.failed.emit(str(error))


class InstallerDownloadWorker(QObject):
    finished = Signal(str, str)
    failed = Signal(str)

    def __init__(self, version, installer_url):
        super().__init__()
        self.version = version
        self.installer_url = installer_url

    def run(self):
        try:
            installer_path = download_installer(self.version, self.installer_url)
            self.finished.emit(self.version, installer_path)
        except (URLError, TimeoutError, OSError, ValueError) as error:
            logger.exception("Installer download worker failed")
            self.failed.emit(str(error))
