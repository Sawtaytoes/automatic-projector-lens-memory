"""Local aspect-ratio lookup.

Reads the ``aspectRatioCalculations.json`` file produced by an external scanner
(e.g. Mux-Magic) and returns the requested calculation for a media file path.

File format::

    {
        "/media/Movies/Interstellar (2014).mkv": {
            "relativeMedianAspectRadio": "2.39",
            "exactMaxHeightAspectRatio": "2.40",
            ...
        }
    }

Ported from the original ``get_aspect_ratio.py`` HA shell script. Missing
entries return ``None`` (the original printed the sentinel string ``"NONE"``).

The scanner keeps adding entries while the service runs, so every lookup checks
the file's modification time and size (one ``stat`` call) and reloads the file
when either changed. A file that cannot be read or parsed keeps the last good
data, and that same version is not read again until the file changes.
"""

from __future__ import annotations

import json
import logging
import os
import threading

logger = logging.getLogger(__name__)

# The four calculation types emitted by the scanner.
CALCULATION_TYPES = (
    "exactMaxHeightAspectRatio",
    "exactMedianAspectRadio",
    "relativeMaxHeightAspectRatio",
    "relativeMedianAspectRadio",
)


class AspectRatioLookup:
    """Loads the calculations JSON, reloads it when it changes, and looks up file paths."""

    def __init__(self, json_path: str | None, calculation_type: str):
        self.json_path = json_path
        self.calculation_type = calculation_type
        self._data: dict[str, dict[str, str]] = {}
        # (st_mtime_ns, st_size) of the last version we tried to read.
        self._signature: tuple[int, int] | None = None
        self._lock = threading.Lock()
        if not self.json_path:
            logger.info("No aspect-ratio JSON configured; local lookup disabled.")
            return
        with self._lock:
            self._load()

    def _file_signature(self) -> tuple[int, int] | None:
        try:
            stat = os.stat(self.json_path)
        except OSError:
            return None
        return (stat.st_mtime_ns, stat.st_size)

    def _refresh(self) -> None:
        """Reload the file when its modification time or size changed."""
        if not self.json_path:
            return
        signature = self._file_signature()
        if signature is None or signature == self._signature:
            return
        with self._lock:
            # Another lookup may have reloaded it while we waited for the lock.
            if self._file_signature() != self._signature:
                self._load()

    def _load(self) -> None:
        """Read the file. Call with ``self._lock`` held."""
        # Stat before reading: if the scanner writes again mid-read, the next
        # lookup sees a newer signature and reads the file again.
        signature = self._file_signature()
        if signature is None:
            logger.warning(
                "Aspect-ratio JSON not found at %s; keeping %d loaded entries.",
                self.json_path,
                len(self._data),
            )
            return
        self._signature = signature
        try:
            with open(self.json_path, encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            logger.warning(
                "Aspect-ratio JSON not found at %s; keeping %d loaded entries.",
                self.json_path,
                len(self._data),
            )
            return
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as error:
            logger.warning("Could not read aspect-ratio JSON %s: %s", self.json_path, error)
            return
        if not isinstance(data, dict):
            logger.warning("Aspect-ratio JSON %s is not an object; ignoring it.", self.json_path)
            return
        self._data = data
        logger.info("Loaded %d aspect-ratio entries from %s", len(self._data), self.json_path)

    @property
    def enabled(self) -> bool:
        self._refresh()
        return bool(self._data)

    def lookup(self, media_file_path: str | None) -> str | None:
        """Return the configured aspect ratio for ``media_file_path`` or ``None``."""
        if not media_file_path:
            return None
        self._refresh()
        entry = self._data.get(media_file_path)
        if not entry:
            return None
        value = entry.get(self.calculation_type)
        return str(value).strip() if value else None
