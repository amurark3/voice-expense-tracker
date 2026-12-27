# Habits contract review

Checked against the December 26 contract and the controller’s corrections. **Done** means implemented and checked in the checkout. **Missing** identifies verification that still requires the controller. No live books, speech service, browser or working PostgreSQL server were used.

## Calculations

| Contract point | Result and evidence |
| --- | --- |
| India date, four seven-day weeks, prior 28 days | Done. The caller supplies today. Boundary and random-book tests cover the windows. |
| At least 10 entries on 7 days spanning 14 days | Done. Sparse books have no findings. The first page explains how to get started, then gives the remaining days and expenses. |
| Optional categories, app rides, exclusions, repeated groups | Done. Category and name checks precede grouping. Whole merchant aliases use the existing treat dictionary. The most frequent original spelling is shown. |
| Often, median, weeks, rise and 30-day scaling | Done. The 90-day coffee case keeps all 14 recent purchases in one finding. |
| Day on at least three dates, comparison with other days | Done. Uses the full repeated spend for comparison and caps the saving at unclaimed spend. |
| Small, at most ₹100, at least ten, one third | Done. The starting comparison excludes purchases reserved for earlier findings. |
| Same, 100 days, 27–33 days apart, within 5% | Done. Three or four payments must account for all but one purchase. Only known optional plans qualify. Unrecognized subscriptions can be missed deliberately. Human services and essential categories cannot qualify. |
| Well, both periods covered, 25% and ₹200 decline | Done. Praise only, last, with no potential saving. |
| No double counting, ₹50 threshold, six findings, sorted | Done. Tests compare 400 mixed books with an independent calculation. |
| Whole tens, exact spending, monthly total | Done. Round the total down once and assign spare tens to the largest remainders. The same estimates feed speech, cards, annual amounts and the suggested monthly plan. |
| Fixed and flexible goals | Done. Fixed dates stay put. Flexible dates compare days remaining at the daily pace with days at that pace plus the monthly saving divided by 30, rounding each duration up. |

## The week and reminders

| Contract point | Result and evidence |
| --- | --- |
| One seven-day try and editable often limit | Done. The ceiling is for the purchase limit only. Changing the limit preserves the original count. |
| Day and small limits, no try for same or well | Done. The page previews each limit. New plans remember eligible groups and excluded weekdays in the existing plan JSON. |
| Daily marks and five states | Done. Four recorded days are needed for an automatic verdict. An unanswered sparse week asks for a verdict. Stopping does not create a saving. |
| Actual amount, cost cap, one offer, one Undo | Done. Count-based savings use the unrounded four-week count and median, truncated to paise and bounded by usual cost. A day try compares money. The move checks the current goal and amount under the write lock. A used offer stays used after Undo. |
| Legacy plans | Original counts and membership were never stored. A conservative lower bound replaces the old ceiling for count-based credit. Legacy plans retain their original broad membership. Previously posted moves are untouched. |
| Missed week | Done. Show the count or amount, suggest another attempt or a different choice, and never offer a move. |
| Once a day, in-app only, switch and sensitive weeks | Done. Daily claim, opening acknowledgment, mute and hard-week filtering are covered by nudge tests. |
| After a matching expense or third purchase, before a purchase, day and end | Done. The entry, bill, statement and conversation paths use the same checks. Nudges name the current goal if present. |

## Page, API and conversation

| Contract point | Result and evidence |
| --- | --- |
| Guest landing, statement shortcut, example, easy exit | Done. The Habits page opens first. The example hides the dock and explains the try without posting. The existing guest and microphone flows are unchanged. |
| GET habits and week, example by language | Done. Same calculation for both views and the 68-entry example, including four comparison entries. The example has a ₹50,000 Goa trip due March 31 and ₹18,500 saved. |
| Try create, update, stop, put, preferences and seen | Done. Existing routes support retries and book isolation. The additional put expectations are optional for older clients. Try responses include a used-offer flag. |
| Charts added by the owner | Done. Five highest spending categories with their shares, 28 days in order, grid start and peak weekday, eligible dated goal path with capped endpoints and per-finding gains. |
| Typed and spoken questions and decisions | Done. Biggest finding first, chart in history, answer available to speech, explicit start, status and stop. A bare yes requires a current try offer. Expired, changed and ambiguous answers cannot start a try. |
| Without a goal or with all goals reached | Done. No path or percentage. Monthly saving times twelve, quiet purpose question and five choices, praise for a reached goal. Charts, nudges and tries work independently. |
| Purpose form and dismissal | Done. Reuses the goal sheet with editable monthly amount. The emergency suggestion rounds 28 days of spending up to ₹1,000. Dismissal requires both a new kept try and seven days before another page prompt. |
| Kept week without a goal | Done. Name and target create the pot with the exact deposit in one batch. One Undo removes both. Keeping the money instead leaves it in the cumulative kept amount. |
| Voice without a goal | Done. The explicit purpose question accepts a recognized goal name and amount. Declining closes the question. Other requests proceed independently. The fake microphone tests exercise every language with and without a goal. |
| All eleven languages | Done in code. Checked template fields, scripts, example names, chart labels, localized figures, singular prompts and everyday requests in hi, bn, ta, te, mr, gu, kn, ml, pa, od and en. Human review of idiom and actual speech remains open. |
| Page safety and interaction | Done in code. Text nodes for user content, native buttons and dialog, visible amounts, accessible chart descriptions and 44 px controls. The existing ledger, pot and reduced-motion styling remain in use. |
| Live verification | **Missing.** PostgreSQL setup, browser rendering, assistive technology and human language review require the controller. |

## Smallest live checks

1. On a disposable PostgreSQL book, run the concurrent put and new-pot Undo tests. Check the stale goal and stale amount rejection too.
2. Call `habitStory(browser, python)` from `tests/habit_browser.mjs` with the controller’s Playwright browser and project Python. It intercepts all requests locally. It exercises all 11 languages, widths 320, 360, 390, 820, 1280 and 1680, light and dark, normal and doubled type, keyboard entry and reduced motion. Inspect a narrow phone with a screen reader for focus, chart descriptions and button names.
3. Ask a fluent reviewer of each language to read the example, one missing-day line and a kept-week question. Speech recognition and synthesis were faked.

## English and Hindi copy

New and revised lines compared with the original checkout. Braces stand for values supplied by the book.

| Text | English | हिन्दी |
| --- | --- | --- |
| `habits_often` | Skip {fewer} of those in four weeks and you could save about ₹{amount} a month. | चार हफ़्तों में {fewer} बार छोड़ दें तो महीने में करीब ₹{amount} बच सकते हैं। |
| `habits_day` | Cutting back on that day could save about ₹{amount} a month. | उस दिन थोड़ा कम खर्च करें तो महीने में करीब ₹{amount} बच सकते हैं। |
| `habits_third` | Skip one in three and you could keep about ₹{amount} a month. | हर तीन में से एक बार छोड़ दें तो महीने में करीब ₹{amount} बच सकते हैं। |
| `habits_count` | {name} · {count} so far, up to {limit} this week | {name} · इस हफ़्ते {limit} बार तक, अब तक {count} बार |
| `habits_missed` | Try one fewer next week, or pick something else? | अगले हफ़्ते फिर कोशिश करें या कुछ और आज़माएँ? |
| `habits_stopped` | You’ve stopped for now. | ये कोशिश यहीं रोक दी। |
| `habits_put` | You kept to it! Put ₹{amount} towards {goal}? | कर दिखाया! {goal} के लिए ₹{amount} रख दें? |
| `habits_towards` | ₹{amount} stayed with you. Start a pot with it? | ₹{amount} आपके पास बचे। इनसे गुल्लक शुरू करें? |
| `habits_for` | You could put it towards {goal}. | ये पैसे {goal} के लिए रख सकते हैं। |
| `habits_before` | Skip {name} this time and you could keep about ₹{amount}. | इस बार {name} छोड़ दें तो करीब ₹{amount} बचेंगे। |
| `habits_after` | That’s {count} for {name} this week. Skip the next one and about ₹{amount} stays with you. | इस हफ़्ते {name} पर {count} बार खर्च हुआ। अगली बार छोड़ दें तो करीब ₹{amount} बचेंगे। |
| `habits_unchanged` | I’ve left your book as it was. | बही में कुछ नहीं बदला। |
| `hpage_intro` | Where could you save? | देखें कहाँ बचत हो सकती है |
| `hpage_detail` | About two weeks of expenses are enough. | करीब दो हफ़्तों का खर्च काफ़ी है। |
| `hpage_quick` | Quickest way | सबसे तेज़ तरीका |
| `hpage_days` | {n} more days and I can tell you something. | बस {n} दिन और, फिर बता सकूँगा कि कहाँ बचत हो सकती है। |
| `hpage_expenses` | Add {n} more expenses. | {n} खर्च और जोड़ दें। |
| `hpage_monthly` | About {amount} a month | महीने में करीब {amount} |
| `hpage_biggest` | Your biggest saving | सबसे ज़्यादा बचत |
| `hpage_keep` | You could keep about {amount} | करीब {amount} बच सकते हैं |
| `hpage_gain` | About {amount} closer to {name} by {date} | {date} तक {name} के लिए करीब {amount} और |
| `hpage_yes` | Yes, I did | हाँ, हो गया |
| `habits_rise` | {name} went from ₹{start} to ₹{end} a week | {name} पर हफ़्ते का खर्च ₹{start} से बढ़कर ₹{end} हो गया |
| `habits_frequency` | {name}, {count} times in 4 weeks | {name} पर 4 हफ़्तों में {count} बार खर्च किया |
| `habits_multiple` | You spend about {times} times as much on {name} as on other days | {name} को बाकी दिनों से करीब {times} गुना खर्च होता है |
| `habits_snacks` | Samosa/Juice/Biscuits/Ice cream | समोसा/जूस/बिस्कुट/आइसक्रीम |
| `habits_quick_reason` | One statement can fill in weeks of expenses at once. You choose what to add. | एक ही स्टेटमेंट से कई हफ़्तों का हिसाब मिल जाता है। क्या जोड़ना है, आप चुनें। |
| `habits_demo` | You can try this in your own book. Nothing changes in the example. | इसे अपनी बही में आज़मा सकते हैं। इस बही में कुछ नहीं बदलेगा। |
| `habits_else` | Something else | कुछ और |
| `habits_keep_now` | Just keep it for now | अभी अपने पास ही रहने दें |
| `habits_month_plan` | How much each month? (₹) | हर महीने कितना बचाना है? (₹) |
| `habits_suggest` | A suggestion based on the last 28 days, rounded up to the next ₹1,000. You can change it. | पिछले 28 दिन का खर्च अगले पूरे हज़ार तक जोड़कर ये रकम सुझाई है। आप इसे बदल सकते हैं। |
| `habits_kept_sum` | Kept so far {amount} | अब तक बचे {amount} |
| `habits_open_pot` | Start a pot with {amount} | {amount} से गुल्लक शुरू करें |
| `habits_one_day` | One more day and I can tell you more. | बस एक दिन और, फिर बता सकूँगा कि कहाँ बचत हो सकती है। |
| `habits_one_expense` | Add one more expense. | बस एक खर्च और जोड़ दें। |
| `habits_zero` | 0 | 0 |
| `habits_goal_reason` | You’re saving for {goal}. | आप {goal} के लिए बचा रहे हैं। |
