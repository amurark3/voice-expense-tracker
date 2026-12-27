"""Controller check for the sample statement. --fake rehearses Extract offline. Print only scores."""
import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bill_jobs, bill_reader, statement_pdf
from app.rules import today_india
from app.sarvam import connect
from app.statement_files import file_rows
from app.statement_rows import Problem, prepare
from tools import make_statement
from tools.live_bills import Budget, Meter, Rehearsal, Stop, emit


class Sample(Rehearsal):
    def get_results(self, job_id, **options):
        keys = ("date", "item", "debit", "credit", "balance")
        rows = [dict(zip(keys, values)) for values in make_statement.printed()]
        notes = [{key: {"confidence": .99} for key in keys} for _ in rows]
        return SimpleNamespace(job_id=job_id, type="extract", status="completed",
                               result={"rows": rows}, annotations={"rows": notes})


def read(data, meter, fake, mode=None):
    statement_pdf.check_pdf(data)
    if fake and data != make_statement.pdf():
        raise Problem("sample_only")
    remote = statement_pdf.submit(meter, data, mode=mode)
    end = time.monotonic() + 300
    while time.monotonic() < end:
        result = bill_reader.poll(meter, remote)
        if result is not None:
            return statement_pdf.extracted(*result)
        if meter.budget.full():
            raise Stop()
        if not fake:
            time.sleep(bill_jobs.POLL_DELAY)
    raise Problem("timeout")


def score(records, truth):
    rows, warning = prepare(records, today_india())
    for row in rows:
        row["selected"] = not row["check"] and not row["reason"]
    chosen = [r["amount"] for r in rows if r["selected"]]
    correct = sum(all(row[k] == expected[k] for k in ("item", "date", "amount", "selected", "reason"))
                  for row, expected in zip(rows, truth["rows"]))
    return dict(rows=len(rows), expected=len(truth["rows"]), correct=correct, selected=len(chosen),
                warning=warning, sum_matches=sum(chosen) == truth["total"])


def check(path, args, budget, truth):
    start = time.monotonic()
    meter = Meter(None, budget)
    try:
        if path.is_symlink() or path.stat().st_size > 4 * 1024 * 1024:
            raise Problem("limit")
        data = path.read_bytes()
        if path.suffix == ".csv":
            records = file_rows(data)
        else:
            if budget.full():
                raise Stop()
            meter.client = SimpleNamespace(doc_ai=Sample()) if args.fake else connect().client
            records = read(data, meter, args.fake, args.mode)
        result = score(records, truth)
    except Stop:
        result = {"reason": "budget"}
    except Problem as error:
        result = {"reason": str(error)}
    except Exception:
        result = {"reason": "error"}
    return dict(format=path.suffix[1:], statuses=meter.statuses, requests=meter.requests,
                seconds=round(time.monotonic()-start, 3), **result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", required=True, type=Path)
    parser.add_argument("--only", choices=["sample.csv", "sample.pdf"])
    parser.add_argument("--mode", choices=["basic", "advanced"])
    parser.add_argument("--max-requests", type=int, default=30)
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args(argv)
    if args.max_requests < 0:
        parser.error("Choose a non-negative request limit.")
    try:
        truth = json.loads((args.folder / "truth.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        parser.error("Generate the sample with tools/make_statement.py first.")
    budget = Budget(args.max_requests)
    stopped = False
    for name in ([args.only] if args.only else ["sample.csv", "sample.pdf"]):
        result = check(args.folder / name, args, budget, truth)
        stopped |= result.get("reason") == "budget"
        emit(result)
    emit(dict(requests=budget.requests, stopped=stopped, fake=args.fake))


if __name__ == "__main__":
    main()
