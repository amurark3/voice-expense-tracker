import json

from tools import live_statement, make_statement


def test_sample_both_formats(tmp_path, capsys):
    make_statement.main(["--folder", str(tmp_path)])
    pdf = (tmp_path / "sample.pdf").read_bytes()
    assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page ") == 2 and b"SAMPLE" in pdf
    for part in pdf.split(b"xref\n")[1].split(b"trailer")[0].splitlines()[2:]:
        assert b"obj" in pdf[int(part[:10]):][:10]
    truth = json.loads((tmp_path / "truth.json").read_text())
    assert len(truth["rows"]) == 20
    live_statement.main(["--folder", str(tmp_path), "--fake"])
    printed = capsys.readouterr().out
    assert "Swiggy" not in printed and "ybl" not in printed
    csv, doc, summary = map(json.loads, printed.splitlines())
    assert summary["requests"] == 4 and not summary["stopped"]
    assert doc["statuses"] == ["pending", "running", "completed"]
    assert csv["requests"] == 0
    for result in csv, doc:
        assert result["correct"] == result["rows"] == 20
        assert result["selected"] == truth["selected"] and result["sum_matches"]
        assert not result["warning"]


def test_limits_and_errors(tmp_path, capsys):
    make_statement.main(["--folder", str(tmp_path)])
    for limit in range(4):
        live_statement.main(["--folder", str(tmp_path), "--only", "sample.pdf", "--fake", "--max-requests", str(limit)])
        summary = json.loads(capsys.readouterr().out.splitlines()[-1])
        assert summary["stopped"] and summary["requests"] == limit
    (tmp_path / "sample.pdf").write_bytes(b"bad")
    live_statement.main(["--folder", str(tmp_path), "--fake"])
    assert '"format"' in capsys.readouterr().out
