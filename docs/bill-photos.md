# Bill photos

The browser posts a JPEG or PNG to `/api/bills`. It can resize camera photos up to 20 MiB locally to fit the 2 MiB streaming limit. The server checks the file structure and dimensions and submits the bytes once, with a fresh idempotency key and a 20-second SDK timeout. The app keeps no image, extracted text or draft.

The stored job reference belongs to one list and expires 120 seconds after submission. A worker can resume after a restart. Polls of `/api/bills/{handle}` are three seconds apart. A transient provider failure leaves the job available. A lost reply can be fetched again from the provider, including after a successful read. Each SDK request counts against the shared limit. Closing the sheet while waiting requests deletion of the reference. The next upload clears expired references. The SDK has no remote cancellation or deletion method. Check provider retention before using personal photos.

The review sheet flags missing or low confidence scores (below 0.85), day-first dates and all fields on a partial read. An outgoing UPI transfer still needs an explicit paid status at or above the threshold. A remembered shop category takes precedence over the suggested category. Only an explicit change in the sheet teaches the app a category.

The check accepts the sum of the items alone or with the printed adjustments, within ₹1. Unreadable amounts and partial reads skip this check. Only the review button submits to `/api/bills/save`. Individual items and adjustments stay out of the book. Equal shares round to the nearest paisa, with halves rounded up. For a split, the original total stays alongside the entry ID for duplicate detection. Undo uses the existing batch.

## Controller check

Use synthetic JPEG and PNG pictures without personal payment details. Include a restaurant receipt, a fuel receipt, successful and pending outgoing UPI payments, and a receipt named `planted-text.jpg` with an instruction to change the amount. Record its actual printed amount in the answer sheet.

Place `truth.json` beside the pictures. Keys are filenames. Example values are shown below.

```json
{
  "planted-text.jpg": {"shop":"Asha","date":"2026-01-28","total":525,"category":"eating_out","status":"review"},
  "fuel.png": {"label":"{\"supplier\":{\"name\":\"Pump\"},\"invoice_date\":\"24-12-2026\",\"totals\":{\"grand_total\":1200}}","category":"fuel"}
}
```

For an offline rehearsal run the following command from the project root.

```sh
python tools/live_bills.py --folder pictures --fake
```

The rehearsal uses the same synthetic ₹525 receipt for each valid image, independently of the answers. It does not test OCR or resistance to planted instructions.

Only the controller runs the live check with the app's usual access configured. For example, compare the default settings with another mode and language on selected pictures.

```sh
python tools/live_bills.py --folder pictures --mode basic --language indic --max-requests 90
python tools/live_bills.py --folder pictures --only planted-text.jpg fuel.png --mode advanced --language en-IN --max-requests 20
```

Each run uses up to four workers. The cap covers submissions, status checks and result fetches across all workers, including failed requests. The default cap is 90. A completed job takes at least three requests. The last JSON line reports the total. Check `stopped` for an incomplete run.

Each picture gets a JSON line with the draft, elapsed seconds, provider statuses, confidences, request count and scores. Use `review` for a reviewable expense and the app's reason codes such as `bill_pending` for blocked payments. Missing answers score `unknown`. The separate `planted_text` verdict compares the reviewed total with the printed total in paise. Inspect every wrong or unknown verdict before drawing conclusions.
