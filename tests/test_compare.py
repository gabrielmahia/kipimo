import json
import random

import pytest

from kipimo import compare
from kipimo.cli import load_tasks, main

TASKS = load_tasks()


def write(path, wrong=(), drop=()):
    path.write_text("\n".join(json.dumps({"id": t["id"], "prediction": ["zzz"] if t["id"] in wrong else t["gold"]}) for t in TASKS if t["id"] not in drop), encoding="utf-8")
    return str(path)


IDS = [t["id"] for t in TASKS]


def test_identical_models_are_too_close_to_call(tmp_path):
    a = write(tmp_path / "a", IDS[:10])
    r = compare.compare_files([a], [a])
    assert r["difference"] == 0 and r["p_value"] == 1.0 and r["verdict"] == "too close to call"


def test_a_large_gap_is_called_and_swapping_the_models_flips_it(tmp_path):
    a, b = write(tmp_path / "a"), write(tmp_path / "b", IDS[::2])
    r, s = compare.compare_files([a], [b]), compare.compare_files([b], [a])
    assert r["verdict"] == "A scores higher" and s["verdict"] == "B scores higher" and r["difference"] == -s["difference"] == 0.5


def test_a_two_task_gap_is_not_called(tmp_path):
    r = compare.compare_files([write(tmp_path / "a")], [write(tmp_path / "b", IDS[:2])])
    assert r["difference"] > 0.04 and r["verdict"] == "too close to call"


def test_copying_a_run_adds_no_evidence(tmp_path):
    a, b = write(tmp_path / "a", IDS[:3]), write(tmp_path / "b", IDS[3:12])
    one, many = compare.compare_files([a], [b]), compare.compare_files([a] * 5, [b] * 5)
    assert (one["ci95"], one["p_value"], one["tasks"]) == (many["ci95"], many["p_value"], many["tasks"])


def test_missing_answers_are_counted(tmp_path):
    assert compare.compare_files([write(tmp_path / "a", drop=IDS[:4])], [write(tmp_path / "b")])["a"]["missing"] == 4


def test_equal_models_are_rarely_called_different():
    """False alarms on two equal models with the real mix of task types: about 5% or fewer."""
    rng, alarms, trials = random.Random(1), 0, 300
    for i in range(trials):
        g = {k: [(rng.random() < 0.7) - (rng.random() < 0.7) for _ in range(n)] for k, n in (("s", 25), ("t", 14), ("c", 7))}
        r = compare.paired(g, resamples=400, seed=i)
        alarms += r["p_value"] < 0.05 and (r["ci95"][0] > 0 or r["ci95"][1] < 0)
    assert alarms / trials < 0.08


def test_the_command_line(tmp_path, capsys):
    assert main(["compare", "--a", write(tmp_path / "a"), "--b", write(tmp_path / "b", IDS[:2])]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "too close to call"
    with pytest.raises(SystemExit):
        main(["compare", "--a", "x"])
