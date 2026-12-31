"""Zero-dependency live terminal progress bar and stage logger for training CLIs."""

from __future__ import annotations

import sys
import time
from typing import TextIO


def format_duration(seconds: float) -> str:
    """Format elapsed or ETA seconds into human-readable string (e.g., 1m 24s)."""
    secs = max(0.0, float(seconds))
    if secs < 60.0:
        return f"{secs:.1f}s"
    mins, rem = divmod(int(secs), 60)
    if mins < 60:
        return f"{mins}m {rem:02d}s"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h {mins:02d}m {rem:02d}s"


class ConsoleProgress:
    """Clean, flush-safe live progress indicator for PowerShell, bash, and Docker logs."""

    def __init__(
        self,
        enabled: bool = True,
        stream: TextIO | None = None,
        bar_width: int = 24,
    ) -> None:
        self.enabled = bool(enabled)
        self.stream: TextIO = stream or sys.stderr
        self.bar_width = int(bar_width)
        self._is_tty = bool(getattr(self.stream, "isatty", lambda: False)())
        self._pipeline_start = time.perf_counter()

    def header(self, title: str) -> None:
        if not self.enabled:
            return
        line = "=" * 72
        self.stream.write(f"\n{line}\n{title}\n{line}\n")
        self.stream.flush()

    def stage(self, step_idx: int, total_steps: int, message: str) -> None:
        if not self.enabled:
            return
        elapsed = format_duration(time.perf_counter() - self._pipeline_start)
        self.stream.write(f"\n[{step_idx}/{total_steps}] {message}  (elapsed: {elapsed})\n")
        self.stream.flush()

    def info(self, message: str) -> None:
        if not self.enabled:
            return
        self.stream.write(f"  -> {message}\n")
        self.stream.flush()

    def make_bar_updater(
        self,
        label: str,
        total: int,
        unit: str = "rows",
        min_interval_sec: float = 0.4,
    ):
        """Return a callable `update(done, extra='')` rendering a live bar with ETA."""
        start_t = time.perf_counter()
        last_print_t = 0.0
        safe_total = max(int(total), 1)
        finished = False

        def _update(done: int, extra: str = "", force: bool = False) -> None:
            nonlocal last_print_t, finished
            if not self.enabled or finished:
                return
            now = time.perf_counter()
            is_complete = done >= safe_total
            if not force and not is_complete and (now - last_print_t) < min_interval_sec:
                return
            last_print_t = now

            clamped = min(max(int(done), 0), safe_total)
            frac = clamped / safe_total
            filled = int(round(frac * self.bar_width))
            bar = "#" * filled + "-" * (self.bar_width - filled)
            elapsed = max(now - start_t, 1e-6)
            rate = clamped / elapsed
            eta_sec = (safe_total - clamped) / rate if rate > 0 else 0.0

            suffix = f" | {extra}" if extra else ""
            msg = (
                f"  {label}: [{bar}] {frac * 100:5.1f}% "
                f"({clamped:,}/{safe_total:,} {unit}) "
                f"| {rate:,.0f} {unit}/s | elapsed {format_duration(elapsed)} "
                f"| ETA {format_duration(eta_sec)}{suffix}"
            )
            if self._is_tty:
                end_char = "\n" if is_complete else ""
                self.stream.write(f"\r{msg:<110}{end_char}")
            else:
                self.stream.write(f"{msg}\n")
            self.stream.flush()
            if is_complete:
                finished = True

        return _update
