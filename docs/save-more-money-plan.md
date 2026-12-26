# Bahi Khata · Save More Money delivery plan

Prepared December 26, 2026. This is a proposed sequence for the [review ideas](save-more-money-review.md). The first release helps a guest decide whether a purchase will eat into this month's savings. Keep the existing voice, typed and manual entry paths, all 11 languages and the no-login flow.

## What exists

- `voice-expense-tracker` at `69b1410` has the welcome and language confirmation flow. The local `main` branch is older. Check the deployment branch and current remote history before release.
- Claude's `task-19-gullak` at `6788435` has month-end calculations, goal storage, undo, goal and week APIs, voice and typed requests, purchase checks, localized replies and weekly narration. These changes are outside the current app branch. The worktree also has uncommitted changes, including a new `app/goal_signs.py`. Review their dependencies together. Keep experimental probes and user data out of commits.
- In a temporary copy of that commit, the six goal and Gullak test modules passed 333 cases with 136 PostgreSQL cases excluded. This does not cover pending edits or the combined app. A preliminary three-way comparison with the current app showed no textual conflicts. Both sides touched all 11 dictionaries, `slip.js` and `test_page_parts.py`.
- A separate `task-21-last` branch at `e4711bc` changes speech validation. Comparing it with Gullak flagged overlapping edits in `app/checks.py` and `app/interpret.py`. Evaluate it separately. A clean textual merge alone cannot prove correct interpretation.
- The existing goal uses money available now and a savings target through month-end in India. It does not implement named long-term goals, confirmed deposits or category budgets. Use the existing model for the first release.

## One end-to-end example

Use a fixed India date of December 26 in tests, with six days left including today. For a live demo, calculate the daily number from the real date.

| Action | Visible result | What changes |
| --- | --- | --- |
| Set ₹6,000 available now and a ₹3,000 month-end target | ₹3,000 available to spend over six days, ₹500 today | One goal, no expense |
| Say “chai 40, auto 120” | ₹340 left today | Two expenses totaling ₹160 |
| Correct the auto fare to ₹100 | ₹360 left today, ₹2,860 still available through month-end | Expense total becomes ₹140 |
| Ask “₹4,000 के हेडफ़ोन ले लूँ?” | Buying would cut the target by ₹1,140, leaving at most ₹1,860 for the goal | No change to expenses or goal |
| Ask about a ₹300 alternative | ₹60 would remain today | Still no change |
| Report that the ₹300 purchase happened, then undo | ₹60 left today, then ₹360 again | Exactly one new expense, then its reversal |

The ₹1,140 impact remains the same on any day given the same starting balance and purchases. A skipped purchase adds nothing to saved money. Use that distinction in the video.

## Work in order

### 1. Reconcile the existing work

- [ ] Record the branch tips and pending paths. Check for ongoing edits. Compare the pending goal logic, translations and story lines with the committed version. Preserve the original worktrees. Test candidate changes in isolation and keep or defer related changes as a unit.
- [ ] Integrate Gullak into a candidate based on the current app. Inspect the guest lifecycle, list isolation, both database schemas and the shape of `/api/week`. Keep sign-in disabled. Check the existing onboarding, menu, loaders and phone and desktop layouts.
- [ ] Run the complete SQLite and PostgreSQL suites. Verify that a previous database opens, old expenses remain, and a new goal starts from the money available at setup without charging earlier expenses twice.
- [ ] Compare the speech-validation fixes separately. Use the regression examples for amounts in words, corrections, dates, multiple expenses and hypothetical questions. Port only verified fixes that are needed.

**Done when** the candidate retains the welcome flow and can create, read, revise, remove and undo a goal, including after a reload. Two visitors cannot see each other's goals. Keep the integration and any speech fixes in separate commits.

### 2. Put Gullak on the Week screen

- [ ] Read the `savings` field from `GET /api/week` in the existing week flow. When no goal exists, offer **Set a savings goal** with a voice example. Keep expense logging and the microphone immediately accessible.
- [ ] Add a compact sheet using `app/static/sheets.js` and the existing form conventions. Ask how much is available from now through the displayed date and how much the user wants to keep. Explain that the second amount is part of the first. Preview the difference before saving.
- [ ] Connect `GET`, `PUT` and `DELETE /api/goal` through `app/static/api.js`. Use the existing request IDs and batch undo. Distinguish a target edit from a fresh starting balance. Warn before resetting the spending baseline. Removing a goal must leave expenses intact.
- [ ] Show the target, today's remaining amount and the remaining period allowance. Expand for tomorrow's amount, a daily breakdown, edit and remove. Refresh after manual adds, speech, corrections, deletes, undo, reload and a change of day.
- [ ] Cover no goal, invalid input, on track, over today's amount, dipping into the target, expired plan and start again. Use existing error, retry and focus conventions. Keep forms available when speech fails.

**Done when** a first-time guest can complete the whole goal flow without microphone permission and see the same numbers after refreshing. Commit the form and the live Week display as separate working changes.

### 3. Make the purchase check discoverable

- [ ] Add **Can I buy this?** next to the active goal. Offer a sample phrase, typed question and optional amount field. For a direct amount check, reuse `app/gullak.py:buying` through a read-only calculation. Reuse the voice and sentence paths for natural questions.
- [ ] Show the current and projected amount side by side. Explain whether the purchase fits today, reduces tomorrow's allowance, exhausts spending money, touches the target or exceeds all available money. Keep replies neutral for essentials. With incomplete information, ask for the missing amount or offer to set a goal.
- [ ] Keep each simulation read-only. **Try another price** and **Skip** change no money. **I bought it** opens a prefilled, editable expense form. Only a confirmed purchase writes an expense. Recheck the balance if the ledger changed meanwhile.
- [ ] Verify “Should I buy it?”, “I bought it”, “I didn't buy it” and “I want to save ₹2,000” separately. Include a mixed sentence, a corrected amount and an ambiguous follow-up. Block release if a hypothetical purchase silently posts an expense.

**Done when** a judge can try two prices, hear the impact in the selected language and verify unchanged totals. Keep the read-only check and purchase recording in separate commits.

### 4. Make the result trustworthy

- [ ] Review `standing().holds`, `safe`, goal replies and story templates. The current model estimates progress as time passes. Label it as an estimate based on logged expenses, including at month-end. Avoid implying a transfer or a verified balance.
- [ ] Track confirmed money separately only if time permits. Use explicit user reports, allow corrections and undo, and test overlap with the existing savings and gold category. Otherwise omit the deposit counter entirely.
- [ ] Run the scenario above in English, Hindi and Hinglish, then check all 11 languages for labels, numerals, spoken amounts, overflow and error recovery. Use deterministic test doubles first, followed by a small live speech check. Record failures without storing private transcripts.
- [ ] Test a 320 px phone, a standard phone and desktop. Confirm focus order, the mic and keyboard, guest refresh, two tabs, duplicate requests, failed network calls, crossed midnight, end of month and a one-day plan.

**Done when** the displayed, spoken and stored amounts agree, and the original expense demo still works. Keep money calculations on the server in integer paise.

### 5. Expand Sarvam coverage only after the core works

| Order | Product | Smallest useful addition | Proof before claiming it |
| --- | --- | --- | --- |
| 6 | Document AI | Extract amount, date and merchant from one receipt or UPI screenshot. | A user can fix an uncertain amount, reject a duplicate and confirm a single expense. Handle pending and failed payments. |
| 7 | Translate | Explain extracted merchant descriptions in the ledger language. | Show the original beside the translation. Preserve dates, currency and amounts. Fall back to the original on error. |
| 8 | Dictate | Review a longer end-of-day voice note. | Show editable drafts, handle a spoken correction, confirm once and undo the batch. Keep the quick mic unchanged. |
| 9 | Voice Agents | Let Munim Ji answer follow-up purchase questions. | Use read-only tools scoped to the current visitor. Demonstrate a second price and safe disconnect. |
| 10 | Content Studio | Dub one in-app lesson about impulse purchases. | A guest can play the lesson in another language. Include the generation workflow in public code. |
| 11 | Cowork | Explore an optional weekly review. | Defer if it requires user login or broad access to private ledgers. |

Check product access, costs, input limits and deletion behavior before handling uploads. Use synthetic examples and do not persist original documents by default. Keep an integration out of the submission if it cannot be demonstrated reliably. A sample book, personal challenges, category budgets, wishlist reminders and multiple dated goals can wait.

### 6. Release and submission

- [ ] **December 26 Pacific** — Reconcile Gullak and finish a manual guest goal. If speech fixes conflict, preserve the working baseline and isolate the failures.
- [ ] **December 27** — Complete the Week display, purchase comparison, voice checks and undo. If behind, prioritize a reliable check and keep the existing manual add form.
- [ ] **December 28** — Add the receipt and translation pair only if the full savings story passes. Freeze new features, verify the deployment branch and run production smoke tests after an authorized release. Update the README and record a new demo. Keep the existing public app as a fallback until the candidate passes.
- [ ] **December 29 by 8 AM Pacific** — Aim to finish final submission with time to spare. Confirm the Discord instructions, public repository, live link, video and product list. The [official FAQ](https://www.sarvam.ai/year-end-hackathon/faq) gives a cutoff of December 30 at 12 AM IST, equivalent to December 29 at 10:30 AM Pacific. A leaderboard update is separate from final submission.

## 60-second demo outline

- **0–8 seconds** — Open with the ₹4,000 headphones question and the month-end target.
- **8–20 seconds** — Show the user setting aside a target from money available now.
- **20–33 seconds** — Log chai and an auto ride, then correct the fare. Show the remaining allowance change.
- **33–50 seconds** — Compare ₹4,000 and ₹300 without writing either purchase. Show the exact impact on the goal.
- **50–60 seconds** — Record the actual decision, show the updated book and hear the spoken summary. Avoid claims about money saved unless the user confirms it.
