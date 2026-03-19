"""
# ============================================================
# SMART NEXUS M2M — AUDIT LOGGER
# بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
# لا إله إلا الله محمد رسول الله
# ============================================================
"""

import logging
import datetime
import pathlib
from identity import log_prefix, SYSTEM_VERSION

LOGS_DIR = pathlib.Path(__file__).parent / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_PREFIX = log_prefix()

class IdentityFormatter(logging.Formatter):
    """Prepend the core identity prefix to every log record."""
    def format(self, record):
        base = super().format(record)
        return f"{_PREFIX} {base}"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(IdentityFormatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S"
    ))

    # File handler — dated log file
    date_str = datetime.date.today().isoformat()
    fh = logging.FileHandler(LOGS_DIR / f"nexus_{date_str}.log", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(IdentityFormatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S"
    ))

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger


def audit(event: str, details: dict = None):
    """Write a structured audit event."""
    logger = get_logger("AUDIT")
    payload = {"event": event, "details": details or {}, "version": SYSTEM_VERSION}
    logger.info(str(payload))
