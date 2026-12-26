# Voice expense tracker: design

Status: approved 2026-12-25 with changes (spoken clarification, sharing moved to v2). Items marked **(my call)** were chosen by Claude and are open to change.

## Intent

Speak expenses in whatever mix of languages comes naturally. The app logs and categorises them, lets you correct them by voice, and speaks a weekly summary. Logging has to be quick enough that people keep doing it.

Built for the Sarvam year-end hackathon (Dec 25-30, 2026), Save More Money track. Judges should understand it within seconds of opening a link on a phone.

## Goals

1. Log one or several expenses from one recording.
2. Change or delete an expense by voice, with the same mic button.
3. Hear a spoken weekly summary in your own language.
4. Feel made for a phone, because that is where it will be used.
5. When something is unclear, ask about it out loud and carry on the conversation.

## Non-goals

- Sharing a list with a partner or family (v2, see below)
- Splitting bills, or tracking who owes whom
- Bank connections, budgets, receipt scanning, currencies other than rupees
- Requiring an account. Signing in is optional.
- A desktop layout. On a wide screen the phone layout is simply centred.
- Offline use, or installing as an app (see Phone constraints)

## What would make it a failure

- Saving a wrong amount without the user noticing
- Changing the wrong entry
- One visitor seeing another visitor's expenses
- Speaking a total that does not match the list

## Approaches considered

1. **Mobile web page, tap to talk (picked by the user).** Opens from a link, and each step can be tested separately. There is a short wait after speaking.
2. **Live voice conversation.** Most impressive when it works, but harder to make reliable in five days, costlier, and slower for a small expense.
3. **Telegram bot.** Sharing is nearly free through group chats, but judges need Telegram and there is less control over the demo.

## The screen

One screen, designed at 360-430 px wide and used one-handed.

    +---------------------------+
    | This week                 |
    | Rs 1,240                  |
    | Food 620 - Travel 480     |
    | [ > Hear my week ]        |
    |---------------------------|
    | Today                     |
    | Auto   Rs 150   Travel    |
    | Chai   Rs 40    Food      |
    | Yesterday                 |
    | Sabzi  Rs 220   Groceries |
    |                           |
    | "auto 120 nahi, 150 tha"  |
    | Auto 120 -> 150   [undo]  |
    |          ( mic )          |
    +---------------------------+

- The mic button stays fixed at the bottom within thumb reach, clear of the phone's home bar.
- Tap to start and tap to stop. Recording stops itself at 28 seconds. **(my call:** easier than holding a button, and the API limit is 30 seconds.)
- The states are visibly different: ready, listening, working, done, needs an answer, failed.
- After each recording, the transcript and exactly what changed appear above the mic, with undo.
- Tapping an entry opens a bottom sheet to edit or delete it by hand.
- Touch targets are at least 44 px. Text inputs are at least 16 px so iPhones do not zoom in.
- First visit shows one example sentence to say. There is no tutorial.
- Everything is in the chosen language: labels, categories, messages, questions and speech.
- First visit opens a language picker, each language in its own script. It can be changed later in settings.

## Voice behaviour

One recording can contain any mix of add, change and delete.

| Said | Result |
|---|---|
| "chai pe 40 rupaye, auto 120" | Adds two entries |
| "kal sabzi 220" | Adds one, dated yesterday |
| "auto wala 120 nahi, 150 tha" | Auto 120 becomes 150 |
| "chai wala hata do" | Removes chai |
| "auto liya tha" (no amount) | Asks how much; saves nothing |
| "auto hata do" (two match) | Asks which one; changes nothing |
| "chai patti hata do" (only chai is there) | Says it is not in the recent expenses |

- Clear actions apply immediately, and undo reverses the whole recording.
- If any part is unclear, nothing from that recording is saved until the question is answered. **(my call:** simpler to understand than a half-saved recording.)
- The app asks its question out loud in the user's language and shows it as text. One short question at a time.
- The user taps the mic and answers naturally ("kal wala"). The app remembers the original recording and the conversation so far, so nothing needs repeating.
- It can ask again if the answer is still unclear, up to 3 questions. After that it saves nothing and suggests adding the entry by hand. **(my call)**
- Cancel drops the conversation. An unanswered question expires after 5 minutes.
- "Kal" can mean yesterday or tomorrow. Expenses are in the past, so it means yesterday, and "parson" the day before. Future dates are rejected. Any past day can be said ("20 December ko", "pichhle somvaar"); without a year it is the latest past one.
- Anything that is not about the user's own expenses, including greetings and attempts to change the instructions, gets one fixed sentence in the chosen language: the app only keeps accounts, with an example. Nothing is saved or looked up, an open question stays open and none is used up. If a sentence holds both, the expense part is handled. No expense is judged or refused.
- Asking to change or remove something that is not among the recent entries gets a fixed sentence too: it is not in the recent expenses, and can be added by saying it with its price. Nothing similar is touched. It ends an open question about which entry is meant; any other question stays open, but this uses one of the three. When the model says so itself although a listed name or a number was said, it is asked to look once more, so that a new purchase with a corrected price ("bus 20, nahi 25") is added.
- Voice changes can reach entries from the last 14 days, up to the latest 50. Older entries can be edited by tapping.
- Categories are chosen by the model and never asked about. See Categories.

## Languages

Offered: Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia and English. These are the languages Sarvam can hear, understand and speak. It can transcribe 12 more, but has no voice for them, so they would only be half supported. **(my call)**

Users can still mix languages while speaking. Item names stay as spoken when the language changes.

## Categories

- The model picks from a set built around Indian spending: chai and snacks, eating out, kirana, sabzi and fruit, milk and dairy, auto/bus/metro/cab, petrol, trips, recharge and internet, bijli/gas/water, rent and society, house help, school and tuition, health, clothes and shopping, home items, puja and festivals, shaadi and gifts, family support, EMI and loans, savings and gold, personal care, entertainment, other.
- The app never asks for a category. If unsure, it picks the closest.
- Users can name one by voice: "isko shaadi mein daalo", or a new one such as "Goa trip mein daalo". New ones are created only when the user names them, so the list does not sprawl.
- Corrections are remembered: once the user moves an item, later ones follow.

## Asking about spending

The same mic button answers questions about the user's own expenses, out loud and as text.

| Said | Answer |
|---|---|
| "kal kitna kharcha hua?" | Yesterday's total and the biggest items |
| "is mahine petrol pe kitna gaya?" | This month's petrol total |
| "chai pe kitna udaya is hafte?" | This week's total and count for chai |

- The model only turns the question into a filter: a date range, plus an optional category or item. Code adds up the entries and writes the answer from sentence templates in the chosen language, so no number check is needed. An item matches whole words, and `sarvam-prism` says for each of the user's other item names (at most 80) how likely it is the same thing (eggs for egg, चाय for chai). Only clear matches count. If that call fails, whole words alone are used. The answer always says the period and what was counted, naming the items when they differ from the one asked about.
- With no matching entries it says so; it never estimates.
- Questions change nothing, so there is no undo. Questions reach any past date, not just 14 days.
- One recording can log and ask: "chai 40, aaj total kitna hua?" saves first, then answers.

## How a recording is processed

1. The phone uploads the recording. The server checks size, type and usage limits.
2. `saaras:v4` transcribes it in `codemix` mode.
3. `gemma4` receives the transcript, today's date, recent entries and any open conversation. It returns a list of actions as structured JSON, with reasoning off to reduce the wait. If it takes over 3 seconds, drops or is refused, `sarvam-105b` is asked once instead, and for the rest of that sentence.
4. The server validates every action: the entry belongs to this list, the amount is above zero and at most Rs 10,00,000, and the date and category are valid.
5. For every change or delete, `sarvam-prism` gives the probability that the user means that entry. If they said its name word for word, it goes ahead unless that gets a clear no, which becomes a question. When any word but a number or a day stands beside the name, Prism must also be clear that the name is not part of a longer one ("chai" in "chai patti"); without an answer the user is asked. Only a clear yes to that makes it another product. If they did not say the name, only a very clear yes (0.9) goes ahead. A sentence that very clearly names nothing (0.9) may point by amount, day or order. While Prism is down, a reply may still agree to a question that named one entry. Anything else becomes a question. A new amount without the old one also needs a clear yes that it is a correction. When everything to be changed is clearly a different thing, no other entry fits and it is not a new expense, the fixed "not in your recent expenses" sentence is given instead of a question.
6. Valid actions are saved together, or not at all.

The model only proposes actions. Code decides what is saved. Invalid model output gets one retry, then a "please say that again" message. Of a question only the part up to its question mark is used, and one in English letters is refused unless the user speaks English or wrote in those letters. A sentence takes at most 3 successful chat calls plus 1 Prism call, within 20 seconds in all. Every request counts towards the daily ceiling. When the Prism call is still free, it holds back a question that is clearly not about an expense, and the fixed sentence is given instead.

## Weekly summary

- The week runs Monday to today, in India time. **(my call)**
- Code calculates the total, the biggest category, the change from last week and one saving suggestion taken from the data, such as frequent small purchases.
- Code writes the sentences from templates in the chosen language. The model does not word them, so no number check is needed.
- `bulbul` speaks it in about 20 seconds. The text is shown too.
- The audio is reused until the entries change, which saves credits.

### Weekly story

- "Hear my week" is told by the old account-keeper of the red bahi-khata, with feeling: pleased when less was spent, a sigh when chai adds up. Each language has its own figure, such as munim ji in Hindi.
- Code writes the story too, from the same figures and from lines in `app/stories/`. In order: a greeting, the total, the comparison with last week, one thing he noticed, one piece of advice and a closing. Every part has two or three wordings. The same facts always give the same story. On a first day he always ends by asking for a chai, and he gives no saving tip before there are three expenses.
- In a week with spending on health, family, school, rent, puja or a wedding, or on anything the user named, the whole story is gentle: no laugh, no joke and no saving tip. **(my call)**
- An expressive voice, the story voice, performs it. It is set by `STORY_VOICE_MODEL`, which has no default. Without it, the plain summary above is spoken. When it fails, or after 3 stories in a day, the usual voice reads the same story. After a refusal it is not tried for an hour, and after two slow answers for 10 minutes.
- The text is shown at once. The sound is a second request: the story voice gets 20 seconds, then the usual voice takes over. Meanwhile the page shows what he is doing, with lines from the same files.
- Names chosen by the user lose their brackets, so they can never act as a tag for the voice.

## Month view

- "See my month" on the red cover opens one month: its total, spending per day, the split between categories and the entries. The page's Back and the phone's Back close it. The mic stays, so speaking works there too.
- The total is compared with the month before, up to the same day; a finished month with the whole month before it. With nothing to compare, nothing is said. The same holds when the month compared with was not kept throughout: the person's first expense came after its 3rd, or one of its four parts (days 1 to 7, 8 to 14, 15 to 21, and the rest) has none.
- **Days** are thread columns in one colour. Every day that has come has a stitch on the baseline, days to come have none. Tapping a day, sliding along the columns, the arrow keys or the arrows beside the date choose one. Its entries and "Add on this day" open right below.
- **Categories** are bars in one hue, largest first, each with its amount and percent, six at first. Tapping one shows only its entries. No pie: 24 long names in 11 languages cannot be read there.
- At most 500 entries are listed, and the page says when some are left out. Totals always count everything.
- One month before the current one can always be opened, further back as far as the first entry. **(my call:** a new user can fill in last month.)
- The form offers today, yesterday and the day before beside the date. When something is saved on a day the main list does not show, the slip names the day and opens that month.

## Version 2: sharing

Not built now. Entries belong to a list, and each visitor belongs to a list, so v2 can add members without moving data. Planned: invite links, up to 6 members, anyone can edit any entry, each entry shows who added it, and joining does not merge the old private list.

Also planned for v2: Google sign-in through Supabase, alongside email and password, and password reset, which needs an email service.

## Phone constraints

- **HTTPS is required.** Phone browsers block the microphone on plain HTTP, so testing on a real phone needs a deployed copy or a secure tunnel.
- **Recording formats differ.** iPhones typically record MP4 and Android phones WebM. Sarvam lists both as accepted; test real clips from both early.
- **iPhones block audio that starts by itself.** The mic tap also unlocks one reusable audio player, so spoken questions can follow. If the phone still blocks it, the question shows as text with a Play button.
- **Identity is a secure, server-set cookie.** Clearing browser data or switching phones loses access to a list, unless the user has signed in.
- **No installable app.** An installed iPhone web app can have separate cookies, which would look like lost data.
- Denied microphone access shows how to turn it on, and expenses can still be typed in the same sentence form.

## Privacy, safety and cost

- The Sarvam key stays on the server. Locally it comes from 1Password; when deployed, from the host's secret settings. It is never in the page or the repo.
- Audio is sent to Sarvam and not stored by this app. Transcripts are not logged.
- Every read and write is checked against the visitor's own list.
- Starting limits, all configurable: 40 recordings and 10 summaries per visitor per day, a per-network limit, and a global daily limit so the credits cannot be drained.
- Reaching a limit shows a clear message. Viewing and manual editing keep working.
- The repo must be public for leaderboard points, so test data is invented.

## Building blocks **(my call)**

- Python with FastAPI, using the existing `.venv` and `sarvamai`
- Plain HTML, CSS and JavaScript with no build step
- Supabase Postgres when `DATABASE_URL` is set, otherwise SQLite, behind the same `Store` interface and tested on both. The tables are in their own schema, closed to Supabase's public roles. Money is whole paise.
- Login is optional: people start without an account, and can sign in later to keep their list on a new phone. **(my call:** a login wall would lose judges in the first ten seconds.) It uses an email and password, checked by Supabase Auth from the server. Only the account's id is stored.
- The first sign-in keeps the current list. If the account already has one, this browser's entries move into it; its open question and undo end.
- Anyone can delete their list and its link to the account. There is no password reset yet, because it needs an email service.
- A host with HTTPS and a disk that survives restarts

New dependencies: `fastapi`, `uvicorn`, `python-multipart`, `psycopg`, and `pytest` for tests.

## Testing

- Unit tests: action validation, dates, totals, undo, limits, and the sentences of answers and summaries
- API tests with Sarvam replaced by a fake, including one visitor trying to reach another's list
- A set of about 30 real phrases in several language mixes, run against the real model to measure accuracy
- Manual checks on a real iPhone and a real Android phone

## Order of work

1. Voice to saved entries, working on a real phone
2. Change, delete, undo and spoken questions
3. Weekly summary
4. Public deployment with limits
5. Polish and demo video

## Open points

- How many credits are available, which sets the global daily limit.
- Exact submission time and judging criteria.

## Left to the builder

File layout, visual style within the rules above, model instructions, the hosting provider, and the exact wording of messages.
