import json
from pathlib import Path

from mcvoxel.progress import ConversionProgress, format_duration


def test_duration_formatting_is_readable() -> None:
    assert format_duration(None) == "calculating…"
    assert format_duration(9.6) == "10s"
    assert format_duration(125) == "2m 05s"


def test_progress_reports_percentage_and_saves_history(tmp_path: Path) -> None:
    updates = []
    history = tmp_path / "timings.json"
    progress = ConversionProgress(history, "model", lambda *values: updates.append(values))
    progress.begin("load")
    progress.stage_started -= 2.0
    progress.report(0.5, force=True)
    progress.finish("load")
    progress.save()
    assert updates[-2][0] == 4
    assert updates[-2][1] is not None
    payload = json.loads(history.read_text(encoding="utf-8"))
    assert payload["model"]["load"]
