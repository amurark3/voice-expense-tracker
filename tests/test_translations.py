import json

import pytest

from app.sarvam import SarvamUnavailable
from tests.fakes import FakeSarvam
from tools.make_translations import translate, update

ENGLISH = {"undo": "Undo", "total": "You spent {total} rupees."}


def reply(**strings):
    return json.dumps(strings)


def test_fills_only_missing_strings():
    sarvam = FakeSarvam(replies=[reply(total="{total} रुपये खर्च हुए।")])
    result = translate(sarvam, "hi-IN", ENGLISH, {"undo": "by hand", "stale": "gone"}, wait=0)
    assert result == {"undo": "by hand", "total": "{total} रुपये खर्च हुए।"}
    assert "Undo" not in sarvam.asked[0][1]["content"]


def test_redo_replaces_named_strings_only():
    sarvam = FakeSarvam(replies=[reply(undo="वापस लें")])
    done = {"undo": "old", "total": "{total} by hand"}
    assert translate(sarvam, "hi-IN", ENGLISH, done, redo={"undo"}, wait=0) == {**done, "undo": "वापस लें"}


@pytest.mark.parametrize("bad", ["not json", "[]", reply(undo="वापस"), reply(undo="", total="{total}"),
                                 reply(undo="वापस", total="खर्च"), reply(undo="वापस", total="{amount} {total}")])
def test_a_bad_batch_is_retried_once(bad):
    good = reply(undo="वापस", total="{total} रुपये")
    assert translate(FakeSarvam(replies=[bad, good]), "hi-IN", ENGLISH, {}, wait=0)["undo"] == "वापस"
    with pytest.raises(ValueError):
        translate(FakeSarvam(replies=[bad, bad]), "hi-IN", ENGLISH, {}, wait=0)


def test_failure_keeps_the_existing_file(tmp_path):
    path = tmp_path / "hi-IN.json"
    path.write_text(reply(undo="by hand"))
    with pytest.raises(SarvamUnavailable):
        update(FakeSarvam(fail=True), "hi-IN", ENGLISH, path, wait=0)
    assert json.loads(path.read_text()) == {"undo": "by hand"}
