"""PDFs in tests/locked are one blank page each, encrypted with pypdf 7.4.2. "open" ones have an owner password only."""
from pathlib import Path

import pytest

from app.statement_locks import _aes_cbc, needs_password
from app.statement_pdf import check_pdf
from app.statement_rows import Problem
from tests.calls import code, join
from tests.test_statement_api import Statement, start

FILES = sorted(Path(__file__).with_name("locked").glob("*.pdf"))
KINDS = {"rc4-40", "rc4-128", "aes-128", "aes-256-r5", "aes-256"}


def test_every_kind_is_here():
    assert {f.stem.rpartition("-")[0] for f in FILES} == KINDS and len(FILES) == 10


@pytest.mark.parametrize("file", FILES, ids=lambda f: f.stem)
def test_locked_files_go_nowhere_and_open_ones_go_on(make, file):
    data = file.read_bytes()
    locked = file.stem.endswith("locked")
    assert needs_password(data) is locked
    fake = Statement()
    client = make(fake)
    join(client)
    if locked:
        for _ in range(4):  # does not use up the two statements a day
            assert code(start(client, data), 422) == "statement_locked"
        assert not fake.calls
    else:
        assert start(client, data).is_success and fake.calls == ["extract"]


def test_what_cannot_be_told_counts_as_locked():
    file = next(f for f in FILES if f.stem == "aes-128-open").read_bytes()
    for old, new in ((b"/Standard", b"/Adobe.PubSec"), (b"/U ", b"/X "), (b"/R 4", b"/R 9"), (b"/Encrypt", b"/Encrypt 99 0 R %")):
        assert old in file
        with pytest.raises(Problem, match="locked"):
            check_pdf(file.replace(old, new))
    with pytest.raises(Problem, match="locked"):
        check_pdf(b"%PDF-1.7 /Encrypt (")


def test_page_limit_holds_for_open_files_too():
    file = next(f for f in FILES if f.stem == "rc4-128-open").read_bytes()
    with pytest.raises(Problem, match="limit"):
        check_pdf(file.replace(b"/Count 1", b"/Count 11"))


def test_aes_example_of_the_standard():
    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    text = bytes.fromhex("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51")
    assert _aes_cbc(key, bytes(range(16)), text).hex() == (
        "7649abac8119b246cee98e9b12e9197d5086cb9b507219ee95db113a917678b2")


def test_permissions_written_without_a_space():
    file = next(f for f in FILES if f.stem == "rc4-128-open").read_bytes()
    check_pdf(file.replace(b"/P 4294967292", b"/P-4"))
