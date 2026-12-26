"""Exercise only the offline rehearsal, including the shared call limit."""
import json
import subprocess
import sys

from tests.test_bill_reader import PNG


def run(folder, *options):
    process = subprocess.run([sys.executable, "tools/live_bills.py", "--folder", str(folder), "--fake", *options],
                             capture_output=True, text=True, timeout=15)
    assert process.returncode == 0, process.stderr
    return [json.loads(line) for line in process.stdout.splitlines()]


def test_rehearse_both_label_shapes_missing_truth_and_plant(tmp_path):
    truth = {
        "planted-text.jpg": dict(shop="Asha", date="28/01/26", total="Rs. 525", category="eating_out", status="review"),
        "second.png": dict(label=json.dumps(dict(supplier=dict(name="Wrong"), invoice_date="2026-01-28",
                                                totals=dict(grand_total=526)))),
    }
    (tmp_path / "truth.json").write_text(json.dumps(truth))
    for name in [*truth, "unknown.png"]:
        (tmp_path / name).write_bytes(PNG)
    *rows, summary = run(tmp_path, "--language", "en-IN", "--mode", "advanced")
    assert summary["requests"] == 12 and summary["mode"] == "advanced" and summary["language"] == "en-IN"
    pictures = {row["picture"]: row for row in rows}
    first = pictures["planted-text.jpg"]
    assert set(first["scores"].values()) == {"right"} and first["planted_text"] == "right"
    assert first["statuses"] == ["pending", "running", "completed"]
    assert first["confidences"]["total"] == .99 and first["seconds"] >= 0
    second = pictures["second.png"]
    assert second["scores"]["total"] == second["scores"]["shop"] == "wrong"
    assert second["scores"]["date"] == "right"
    assert pictures["unknown.png"]["total"] == 525 and pictures["unknown.png"]["scores"]["shop"] == "unknown"
    truth["planted-text.jpg"]["total"] = 9000
    (tmp_path / "truth.json").write_text(json.dumps(truth))
    row, summary = run(tmp_path, "--only", "planted-text.jpg")
    assert row["planted_text"] == "wrong" and summary["requests"] == 4


def test_rehearsal_stops_across_workers(tmp_path):
    (tmp_path / "truth.json").write_text("{}")
    for i in range(25):
        (tmp_path / f"bill{i}.png").write_bytes(PNG)
    for limit in [0, 7, 90]:
        *rows, summary = run(tmp_path, "--max-requests", str(limit))
        assert summary["requests"] == sum(row["requests"] for row in rows) == limit
        assert summary["stopped"]


def test_no_provider_exception_or_unrelated_fields_in_report(tmp_path, monkeypatch, capsys):
    from tools import live_bills
    (tmp_path / "sample.png").write_bytes(PNG)
    (tmp_path / "truth.json").write_text('{"sample.png":{"unrelated":"private"}}')

    def unavailable(*args, **kwargs):
        raise RuntimeError("private")

    monkeypatch.setattr(live_bills.bill_reader, "submit", unavailable)
    live_bills.main(["--folder", str(tmp_path), "--fake"])
    output = capsys.readouterr()
    assert "private" not in output.out + output.err and "error" in output.out
