"""Virus check for uploaded files (optional: MALWARE_SCAN=defender or off).

Uses Windows Defender, which is already on the server and works offline. A file is
accepted only when the scanner clearly says it is clean. If the scanner cannot run,
the upload is refused rather than let through.

Linux is parked: another scanner will be needed there.
"""

import logging
import subprocess
from pathlib import Path

from app.config import Settings
from app.errors import ApiError

log = logging.getLogger("smartdesk")


class MalwareFound(ApiError):
    def __init__(self):
        super().__init__(
            400, "file_infected",
            "This file was refused because the virus scanner flagged it. Please tell the IT team.",
        )


def unavailable() -> ApiError:
    return ApiError(
        503, "scan_unavailable",
        "The file could not be checked for viruses, so it was not saved. Try again later.",
    )


def scan_file(path: Path, config: Settings) -> None:
    if config.malware_scan == "off":
        return
    command = [
        str(config.defender_path), "-Scan", "-ScanType", "3", "-File", str(path),
        # Report only: this program removes the file itself.
        "-DisableRemediation",
    ]
    try:
        result = subprocess.run(
            command, capture_output=True, timeout=config.scan_timeout_seconds, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        log.error("virus scanner did not run: %s", type(error).__name__)
        raise unavailable() from None
    if result.returncode == 0:
        return
    # Exit code 2 means "threat found" or "scan failed": the text tells which.
    output = result.stdout.lower()
    if result.returncode == 2 and b"threat" in output and b"found no threats" not in output:
        raise MalwareFound()
    log.error("virus scanner failed with exit code %s", result.returncode)
    raise unavailable()
