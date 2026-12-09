"""The Kaggle task file is generated from the package and scores exactly like kipimo."""
import json
import runpy
from pathlib import Path

from kipimo import load_tasks, present_task, score_one, score_one_lenient

ROOT = Path(__file__).resolve().parents[1]


def _task_namespace():
    src = (ROOT / "kaggle/kipimo_task.py").read_text(encoding="utf-8")
    head = src.split("# %%\n@kbench.task")[0].replace("import kaggle_benchmarks as kbench", "")
    ns: dict = {}
    exec(head, ns)  # noqa: S102 - our own generated file
    return ns


def test_committed_task_is_current():
    built = runpy.run_path(str(ROOT / "kaggle/build_task.py"))["build"]()
    assert (ROOT / "kaggle/kipimo_task.py").read_text(encoding="utf-8") == built


def test_task_presents_blind_inputs_with_label_sets():
    ns = _task_namespace()
    by_id = {t["id"]: t for t in ns["TASKS"]}
    assert len(by_id) == 46
    for t in load_tasks():
        expected = present_task(t)
        assert by_id[t["id"]].get("options") == expected.get("options")
        assert by_id[t["id"]]["input"] == t["input"]


def test_scoring_parity():
    ns = _task_namespace()
    for t in load_tasks():
        for pred in (t["gold"], ["loan"], ["form"], ["water", "health"], [], ["mpesa-mcp"]):
            assert ns["score_strict"](t, pred) == score_one(t, pred)
            assert ns["score_lenient"](t, pred) == score_one_lenient(t, pred)


def test_results_file_is_wellformed():
    data = json.loads((ROOT / "kaggle/results-2026-12-09.json").read_text())
    assert len(data["models"]) == 6
    for m in data["models"]:
        assert m["runs"] == 3 and m["strict_min"] <= m["strict_mean"] <= m["strict_max"]
    for run in data["runs"].values():
        for r in run:
            assert abs(r["kaggle_score"] - r["rescored_strict"]) < 1e-9 and r["n"] == 46
