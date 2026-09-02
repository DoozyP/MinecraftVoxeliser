from __future__ import annotations

import json
import logging
import statistics
import time
from collections.abc import Callable
from pathlib import Path


STAGES = (
    ("load", 0.08), ("normalise", 0.03), ("voxelise", 0.22),
    ("sample", 0.38), ("match", 0.12), ("schematic", 0.06),
    ("materials", 0.03), ("metadata", 0.02), ("previews", 0.06),
)

ProgressCallback = Callable[[int, float | None, str], None]


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "calculating…"
    seconds = max(0, round(seconds))
    if seconds < 60:
        return f"{seconds}s"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {seconds:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m"


class ConversionProgress:
    def __init__(
        self,
        history_path: Path,
        history_key: str,
        callback: ProgressCallback | None = None,
    ) -> None:
        self.history_path = history_path
        self.history_key = history_key
        self.callback = callback
        self.logger = logging.getLogger("mcvoxel")
        self.weights = dict(STAGES)
        self.order = [name for name, _weight in STAGES]
        self.completed: dict[str, float] = {}
        self.history = self._load_history()
        self.current: str | None = None
        self.started = time.perf_counter()
        self.stage_started = self.started
        self._last_report = 0.0
        self._last_percent = -1

    def _load_history(self) -> dict[str, list[float]]:
        try:
            payload = json.loads(self.history_path.read_text(encoding="utf-8"))
            return payload.get(self.history_key, {})
        except (OSError, ValueError, TypeError):
            return {}

    def begin(self, stage: str) -> None:
        self.current = stage
        self.stage_started = time.perf_counter()
        self.report(0.0, force=True)

    def finish(self, stage: str) -> None:
        elapsed = time.perf_counter() - self.stage_started
        self.completed[stage] = elapsed
        self.logger.info("      completed in %s", format_duration(elapsed))
        self.report(1.0, force=True)

    def report(self, fraction: float, detail: str = "", *, force: bool = False) -> None:
        if self.current is None:
            return
        now = time.perf_counter()
        fraction = max(0.0, min(1.0, fraction))
        completed_weight = sum(self.weights[name] for name in self.completed)
        percent = round((completed_weight + self.weights[self.current] * fraction) * 100)
        if not force and now - self._last_report < 1.0 and percent == self._last_percent:
            return
        eta = self._eta(fraction, now - self.stage_started)
        if detail:
            self.logger.info(
                "      %s - %d%% overall - ETA %s",
                detail, percent, format_duration(eta),
            )
        if self.callback:
            self.callback(percent, eta, detail)
        self._last_report, self._last_percent = now, percent

    def _historical_seconds(self, stage: str) -> float | None:
        values = self.history.get(stage, [])
        return statistics.median(values[-5:]) if values else None

    def _eta(self, fraction: float, stage_elapsed: float) -> float | None:
        if self.current is None:
            return None
        index = self.order.index(self.current)
        historical_future = [self._historical_seconds(name) for name in self.order[index + 1 :]]
        current_history = self._historical_seconds(self.current)
        if current_history is not None and all(value is not None for value in historical_future):
            return current_history * (1.0 - fraction) + sum(historical_future)  # type: ignore[arg-type]
        if fraction >= 0.05:
            stage_total = stage_elapsed / fraction
            remaining_weight = sum(self.weights[name] for name in self.order[index + 1 :])
            return stage_total * (1.0 - fraction) + stage_total * remaining_weight / self.weights[self.current]
        if self.completed:
            elapsed = sum(self.completed.values())
            weight = sum(self.weights[name] for name in self.completed)
            remaining_weight = 1.0 - weight
            return elapsed / weight * remaining_weight if weight else None
        return sum(value for value in historical_future if value is not None) or None

    def save(self) -> None:
        try:
            payload = json.loads(self.history_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            payload = {}
        record = payload.setdefault(self.history_key, {})
        for stage, seconds in self.completed.items():
            record.setdefault(stage, []).append(round(seconds, 4))
            record[stage] = record[stage][-5:]
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self.history_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
