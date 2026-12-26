# Bahi Khata · Save More Money review

Claude, review these proposals against the working app. Recommend the smallest change that helps someone make a spending decision and measure the result. Flag failure cases, what to test and what to defer. Keep every feature usable without an account.

Start with the [delivery plan](save-more-money-plan.md). It accounts for the existing Gullak branch and proposes a month-end target first. The longer-term goals and category budgets below are ideas for later.

## First visit

Check the welcome screen on a small phone and desktop. It should show how one spoken sentence becomes two entries. One button opens all 11 language choices. The browser language can suggest a choice. Switching the selection updates the confirmation button in that language. Only confirmation saves the choice. Check returning visitors, keyboard focus, slow connections and a failed confirmation.

## Proposed demo

1. **Gullak.** Set a goal by voice, such as ₹15,000 for a phone by a specific date. Show the weekly amount needed. Let the person record, correct and undo money actually set aside.
2. **Kharidu Kya?** Ask about a ₹2,000 purchase with ₹800 left in a user-defined shopping budget. Explain the ₹1,200 overrun. Offer to record a purchase, put it on a 24-hour wishlist or skip it. A hypothetical question must never change the ledger.
3. **Follow through.** After skipping the purchase, explicitly record ₹500 set aside. Only that ₹500 advances the goal. Keep savings separate from spending and avoid double counting entries under savings and gold.
4. **Try a sample week.** Consider an isolated, clearly labelled example ledger so a judge can try the whole flow immediately. Never mix examples with real records.

## Other ideas to review

- Build on repeat detection in `app/summary.py`. Let people choose a small challenge and compare next week's results. Show estimates separately from confirmed savings. Avoid pressure around essentials and sensitive categories.
- Review a receipt or UPI screenshot before importing. Show uncertain amounts and possible duplicates, preserve the original text, and allow corrections. Avoid storing raw uploads.
- Give the existing bookkeeper a conversational weekly review. Ask which changes worked and carry forward only commitments the person accepts.

## Sarvam integrations

Keep Saaras for quick commands, Gemma 4 on Token Factory for structured intent, Prism for ambiguity, Bulbul for spoken replies and Sarvam 105B for fallback. Keep calculations in Python using integer paise. Preserve validation, undo, visitor isolation and call limits.

| Candidate | Useful feature to evaluate |
| --- | --- |
| Document AI | Extract a bill's date, merchant and amount for review. |
| Mayura / Translate | Explain extracted descriptions in the chosen language while keeping numbers unchanged. |
| Dictate | Turn a longer end-of-day recording into editable drafts. |
| Voice Agents | Have a live purchase discussion using read-only budget and goal calculations. |
| Content Studio | Dub a short in-app lesson about impulse buying. |
| Cowork | Explore an opt-in weekly review with minimal data. Defer if it requires an account or exposing private records. |

Prioritize a working savings demo over product count. Check actual access, cost, latency and privacy before committing to integrations. Claim only working features backed by public code. See [Sarvam's judging and points criteria](https://www.sarvam.ai/year-end-hackathon).
