"""Build the Kaggle Benchmarks task file from the packaged kipimo data.

    python kaggle/build_task.py > kaggle/kipimo_task.py

The model-facing presentation is kipimo.present_task (golds kept only for scoring inside the task),
so the Kaggle task always matches `kipimo tasks --blind`. Scoring code in the template mirrors
kipimo.score_one / score_one_lenient; tests/test_kaggle_task.py checks they agree.
"""
from __future__ import annotations

import hashlib
import json
import sys
from importlib import resources
from pathlib import Path

from kipimo import load_tasks, present_task, sector_vocabulary


def build() -> str:
    raw = resources.files("kipimo").joinpath("data/kipimo_v0.1.jsonl").read_bytes()
    tasks = load_tasks()
    sectors = sector_vocabulary(tasks)
    data = [present_task(t, sectors=sectors) for t in tasks]
    template = (Path(__file__).parent / "task_template.py").read_text(encoding="utf-8")
    literal = json.dumps(json.dumps(data, ensure_ascii=False), ensure_ascii=False)
    return template.replace('"__TASKS_JSON__"', literal).replace("__SHA256__", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    sys.stdout.write(build())
