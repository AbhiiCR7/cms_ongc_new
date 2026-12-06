"""Guesses the support team for complaints of type "Other".

Plain keyword counting, chosen because it is simple, instant and easy to explain.
It is a suggestion only: an admin can change the team (Day 4). If the evidence
is missing or tied, the answer is "uncertain" instead of a guess.
"""

import re

from app.models import Team

HARDWARE_WORDS = [
    "printer", "monitor", "keyboard", "mouse", "laptop", "desktop", "computer", "pc",
    "cpu", "ups", "power", "battery", "screen", "display", "cable", "hdmi", "usb",
    "scanner", "projector", "hard disk", "harddisk", "hdd", "ssd", "ram", "fan",
    "beep", "switch", "router", "lan port", "not starting", "not turning on",
    "will not start", "won't start", "no display", "toner", "speaker", "webcam",
]
SOFTWARE_WORDS = [
    "install", "installation", "uninstall", "licence", "license", "error", "crash",
    "crashes", "freeze", "freezes", "hang", "hangs", "login", "log in", "password",
    "account", "application", "app", "software", "update", "patch", "windows",
    "office", "excel", "word", "outlook", "email", "mail", "vpn", "browser",
    "virus", "antivirus", "database", "server", "version", "license key",
]


def _compile(words: list[str]) -> re.Pattern[str]:
    parts = sorted((re.escape(w) for w in words), key=len, reverse=True)
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(parts) + r")(?![a-z0-9])", re.IGNORECASE)


_HARDWARE = _compile(HARDWARE_WORDS)
_SOFTWARE = _compile(SOFTWARE_WORDS)


def guess_team(description: str) -> str:
    hardware = len(_HARDWARE.findall(description))
    software = len(_SOFTWARE.findall(description))
    if hardware > software:
        return Team.HARDWARE
    if software > hardware:
        return Team.SOFTWARE
    return Team.UNCERTAIN
