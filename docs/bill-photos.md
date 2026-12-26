# Bill photos

A guest submits one raw JPEG or PNG to `POST /api/bills`. The app checks the file structure and dimensions under the existing 2 MiB streaming limit. Large camera shots up to 20 MiB can be resized on the device. The server sends bytes directly to Document AI. It creates no image file and stores no image, OCR text or draft.

The browser polls `POST /api/bills/{handle}` every three seconds while waiting. The stored reference belongs to one list and expires after 60 seconds. A worker can resume after a restart. The next upload clears expired references. Closing the sheet stops polling and requests deletion of the reference. The SDK exposes no remote cancellation or deletion method. A provider job may still finish. Check provider retention before using personal photos.

Only the final review button submits to `POST /api/bills/save`. Item amounts support the check against the total. Names and amounts of individual items stay out of the book. The shop or payee names the single entry. Equal shares round to the nearest paisa, with halves rounded up. For a split, the original total stays alongside the entry ID so another scan can match it. The duplicate check considers only current entries, including manual ones. Undo uses the existing batch.

## Smallest live check after approval

Use synthetic images without real payment details. The local tests already verify SDK multipart encoding with a fake HTTP transport. The following assumptions need a live check.

1. Send a **JPEG receipt** with a printed total, two rows and a date. Check that Extract accepts the inline schema, instructions, automatic orientation and default language handling. Verify numeric rupees, ISO dates, status progression, row structure and confidence annotations. Check that an absent or unclear date can be corrected and that Save adds just one share.
2. Send a **PNG pending UPI screenshot**. Verify that Extract identifies an outgoing payment, returns the pending status and offers no save action. Use a separate successful screenshot to verify the positive UPI case if extending the check.

The minimum for both formats is **two photos and six provider requests** if each job has completed by its first status check. Each job uses one Extract, at least one status and one results request. Every extra poll adds one request. Saving and undoing use no Document AI calls.

The installed SDK lists JPEG and PNG for Split and Classify and gives no Extract-specific list. WebP remains disabled. Verify support, account access, cost, processing times and retention with the provider. The implementation expects job IDs containing only letters, digits, underscores and hyphens, mirrored field and row annotations, and numeric confidence between zero and one. It flags scores below 0.85 and missing scores. A UPI transfer needs an explicit paid status at or above that threshold. Check these assumptions before relying on the integration.
