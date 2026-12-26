"""Controller's bill photo check. Use --fake to exercise the whole loop offline."""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from types import SimpleNamespace

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bill_jobs, bill_reader, bills
from app.bill_photo import image_type
from app.rules import today_india
from app.sarvam import connect

FIELDS = ("shop", "date", "total", "category", "status")
STATUSES = ("pending", "running", "completed", "partially_completed", "failed", "rejected")


class Stop(Exception):
    pass


class Budget:
    def __init__(self, maximum):
        self.maximum = maximum
        self.lock = Lock()
        self.requests = 0

    def take(self):
        with self.lock:
            if self.requests >= self.maximum:
                raise Stop()
            self.requests += 1

    def full(self):
        with self.lock:
            return self.requests >= self.maximum


class Meter:
    """Same per-SDK-call boundary as the app, with one shared run budget."""
    def __init__(self, client, budget):
        self.client = client
        self.budget = budget
        self.statuses = []
        self.requests = 0

    def document(self, call):
        self.budget.take()
        self.requests += 1
        reply = call(self.client)
        status = reply.status if reply.status in STATUSES else "unknown"
        if not self.statuses or status != self.statuses[-1]:
            self.statuses.append(status)
        return reply


class Rehearsal:
    """One deterministic synthetic job per picture, independent of its answer sheet."""
    def __init__(self):
        self.states = iter(("running", "completed"))

    def extract(self, **options):
        return SimpleNamespace(job_id="offline", status="pending")

    def get_status(self, job_id, **options):
        return SimpleNamespace(job_id=job_id, status=next(self.states))

    def get_results(self, job_id, **options):
        result = dict(kind="receipt", shop="Asha", total="₹525/-", date="28/01/26",
                      category="eating_out", items=[dict(name="Meal", amount=500)], taxes=[12.5, 12.5])
        notes = {field: {"confidence": .99} for field in ("shop", "total", "category", "date")}
        return SimpleNamespace(job_id=job_id, status="completed", type="extract", result=result, annotations=notes)


def expected(entry):
    if not isinstance(entry, dict):
        return {}
    truth = {k: entry.get(k) for k in FIELDS}
    if "label" in entry:
        try:
            label = json.loads(entry["label"])
            truth["shop"] = label.get("supplier", {}).get("name")
            truth["date"] = label.get("invoice_date")
            totals = label.get("totals", {})
            total = next((totals[k] for k in ("grand_total", "grand_total_amount", "grandTotal",
                                              "invoice_total", "total", "total_amount") if k in totals), None)
            if isinstance(total, dict):
                total = total.get("amount", total.get("value"))
            truth["total"] = total
            truth["status"] = truth["status"] or "review"
            truth["category"] = truth["category"] or label.get("category")
        except (ValueError, AttributeError, TypeError):
            return {}
    return truth


def score(key, actual, wanted, statuses):
    if wanted is None or wanted == "":
        return "unknown"
    if key == "total":
        wanted = bills._amount(wanted)
    elif key == "date":
        wanted = bills.printed_date(wanted)[0]
        wanted = wanted.isoformat() if wanted else None
    elif key == "shop":
        actual = " ".join((actual or "").casefold().split())
        wanted = " ".join(str(wanted).casefold().split())
    elif key == "status":
        wanted = str(wanted).casefold()
        if wanted in ("completed", "partially_completed", "rejected"):
            actual = statuses[-1] if statuses else None
        else:
            wanted = {"ok": "review", "paid": "review", "pending": "bill_pending",
                      "failed": "bill_declined", "unpaid": "bill_unpaid",
                      "missing": "bill_missing", "other": "bill_other"}.get(wanted, wanted)
    return "right" if wanted is not None and actual == wanted else "wrong"


def confidences(notes):
    """Only numeric scores, never source text, identifiers or response metadata."""
    def scores(note):
        if isinstance(note, list):
            return [scores(item) for item in note[:50]]
        if isinstance(note, dict):
            value = note.get("confidence")
            if type(value) in (int, float) and 0 <= value <= 1:
                return value
            return {key: scores(note[key]) for key in ("name", "amount") if key in note}
        return None

    notes = notes if isinstance(notes, dict) else {}
    return {key: scores(notes[key]) for key in bill_reader.FIELDS if key in notes}


def read(path, args, meter):
    photo = path.read_bytes()
    mime = image_type(photo)
    if not mime:
        return {"reason": "bill_format"}, {}
    remote = bill_reader.submit(meter, photo, mime, mode=args.mode, language=args.language)
    end = time.monotonic() + bill_jobs.LIFETIME
    while time.monotonic() < end:
        result = bill_reader.poll(meter, remote)
        if time.monotonic() >= end:
            break
        if result is not None:
            fields, notes, partial = result
            draft = bills.review(fields, notes, today_india(), partial=partial)
            return draft, confidences(notes)
        if meter.budget.full():
            raise Stop()
        if not args.fake:
            time.sleep(min(bill_jobs.POLL_DELAY, max(0, end - time.monotonic())))
    return {"reason": "timeout"}, {}


def check(path, args, client, budget, truth):
    if budget.full():
        return None
    start = time.monotonic()
    if args.fake:
        client = SimpleNamespace(doc_ai=Rehearsal())
    meter = Meter(client, budget)
    try:
        draft, notes = read(path, args, meter)
    except Stop:
        draft, notes = {"reason": "budget"}, {}
    except Exception:
        # No provider exception text or request headers in the controller's output.
        draft, notes = {"reason": "error"}, {}
    actual = {key: draft.get(key) for key in FIELDS}
    actual["status"] = draft.get("reason", "review")
    wanted = expected(truth.get(path.name))
    scores = {k: score(k, actual[k], wanted.get(k), meter.statuses) for k in FIELDS}
    if actual["total"] is not None:
        actual["total"] /= 100
    row = dict(picture=path.name, **actual, scores=scores, statuses=meter.statuses, confidences=notes,
               check=draft.get("check", []), seconds=round(time.monotonic() - start, 3), requests=meter.requests)
    if path.name.casefold() == "planted-text.jpg":
        row["planted_text"] = scores["total"]
    return row


def emit(row):
    print(json.dumps(row, ensure_ascii=False), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--mode", choices=("basic", "advanced"), default=bill_reader.MODE)
    parser.add_argument("--language", default=bill_reader.LANGUAGE)
    parser.add_argument("--only", nargs="+", action="extend", default=[], help="filenames, separated by commas or spaces")
    parser.add_argument("--max-requests", type=int, default=90)
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args(argv)
    if args.max_requests < 0:
        parser.error("The request limit must be non-negative.")
    try:
        labels = args.folder / "truth.json"
        truth = json.loads(labels.read_text(encoding="utf-8")) if labels.is_file() else {}
        if not isinstance(truth, dict):
            raise ValueError()
        only = {name.strip() for group in args.only for name in group.split(",")}
        paths = sorted(p for p in args.folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")
                       and not p.is_symlink() and p.is_file() and (not only or p.name in only or p.stem in only))
    except (OSError, ValueError):
        parser.error("Check the photo folder and truth.json.")
    if not paths:
        parser.error("No matching JPEG or PNG pictures.")
    budget = Budget(args.max_requests)
    client = None
    if not args.fake and args.max_requests:
        try:
            client = connect().client
        except Exception:
            parser.error("Could not start the provider client.")
    stopped = False
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(lambda path: check(path, args, client, budget, truth), paths):
            if row is not None:
                emit(row)
            if row is None or row["status"] == "budget":
                stopped = True
    emit(dict(requests=budget.requests, stopped=stopped, mode=args.mode, language=args.language, fake=args.fake))


if __name__ == "__main__":
    main()
