"""Issue #16: slash-joined golds, hidden cascade vocabulary, golds leaking into model input."""
import hashlib
import json
import subprocess
import sys
from importlib import resources

from kipimo import load_tasks, present_task, score_one, score_one_lenient, sector_vocabulary
from kipimo.harness import _tasks_jsonl

TASKS = {t["id"]: t for t in load_tasks()}


def test_data_file_unchanged():
    raw = resources.files("kipimo").joinpath("data/kipimo_v0.1.jsonl").read_bytes()
    assert hashlib.sha256(raw).hexdigest().startswith("d441eedd")


def test_slash_gold_accepts_either_alternative_leniently():
    t = TASKS["tm-01"]  # credit/loan
    assert score_one(t, ["loan"]) == 0.0          # strict metric unchanged
    assert score_one_lenient(t, ["loan"]) == 1.0
    assert score_one_lenient(t, ["Credit"]) == 1.0
    assert score_one_lenient(t, ["credit/loan"]) == 1.0
    assert score_one_lenient(TASKS["tm-03"], ["profit"]) == 1.0
    assert score_one_lenient(t, ["debt"]) == 0.0
    assert score_one_lenient(t, []) == 0.0


def test_plural_is_ignored_leniently_only():
    t = TASKS["tm-10"]  # forms
    assert score_one(t, ["form"]) == 0.0
    assert score_one_lenient(t, ["form"]) == 1.0
    # multi-word golds keep word order; 'ss' endings are not stripped
    assert score_one_lenient({"gold": ["labour rights"], "metric": "exact_ci"}, ["labour right"]) == 1.0
    assert score_one_lenient({"gold": ["business"], "metric": "exact_ci"}, ["busines"]) == 0.0


def test_lenient_set_f1_matches_strict_on_exact_labels():
    t = TASKS["cas-01"]
    for pred in (t["gold"], ["health"], ["water"], []):
        assert score_one_lenient(t, pred) == score_one(t, pred)


def test_sector_vocabulary_is_the_cascade_label_set():
    assert sector_vocabulary() == ["agriculture", "civic", "finance", "health", "procurement"]


def test_present_task_blind_and_vocab():
    cas = present_task(TASKS["cas-03"], blind=True)
    assert "gold" not in cas and cas["options"] == sector_vocabulary()
    assert "gold" in TASKS["cas-03"]  # original not mutated
    assert not present_task(TASKS["cas-03"], vocab=False).get("options")
    rt = present_task(TASKS["rt-01"], blind=True)
    assert "mpesa-mcp" in rt["options"] and len(rt["options"]) >= 25
    assert present_task(TASKS["rt-01"], vocab=False).get("options") is None


def test_server_catalog_covers_every_routing_gold():
    catalog = set(present_task(TASKS["rt-01"])["options"])
    for t in TASKS.values():
        if t["type"] == "server_routing":
            assert set(t["gold"]) <= catalog, t["id"]


def test_harness_never_sends_golds():
    rows = [json.loads(line) for line in _tasks_jsonl().splitlines()]
    assert len(rows) == 46
    assert all("gold" not in r for r in rows)


def test_cli_tasks_blind():
    r = subprocess.run([sys.executable, "-m", "kipimo.cli", "tasks", "--blind"],
                       capture_output=True, text=True)
    assert r.returncode == 0
    rows = [json.loads(line) for line in r.stdout.splitlines()]
    assert len(rows) == 46 and all("gold" not in x for x in rows)
    r2 = subprocess.run([sys.executable, "-m", "kipimo.cli", "tasks"], capture_output=True, text=True)
    assert all("gold" in json.loads(line) for line in r2.stdout.splitlines())
    assert "gold answers" in r2.stderr


def test_score_report_has_lenient_block(tmp_path):
    preds = tmp_path / "p.jsonl"
    preds.write_text("\n".join(json.dumps({"id": i, "prediction": t["gold"]}) for i, t in TASKS.items()))
    from kipimo import score_file
    rep = score_file(str(preds))
    assert rep["overall"] == 1.0
    assert rep["lenient"]["overall"] == 1.0
