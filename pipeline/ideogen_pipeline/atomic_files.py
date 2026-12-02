"""Publish a temporary file even if a Windows reader briefly holds the destination."""

import os
from pathlib import Path
import time


def replace_file(temporary: Path, destination: Path) -> None:
    for attempt in range(6):
        try:
            os.replace(temporary, destination)
            return
        except PermissionError as exc:
            # Windows readers can deny delete sharing while the handle is open.
            if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == 5:
                raise
            time.sleep(0.01 * 2 ** attempt)
