# Bahi Khata

Bahi Khata finds the spending habit that could save you the most, suggests one small change for a week, and helps you put what you kept towards something you named, such as a trip to Goa. You talk to it in any of 12 languages. There is no login.

**[Try it](https://bahi-khata-voice.vercel.app)** · [First demo on YouTube](https://www.youtube.com/watch?v=uYnQXx8Ur-Y) (recorded before habits and goals were added)

Built by Aditya Murarka for the **Save More Money** track of the Sarvam Year-End Hackathon.

![Three screens: Swiggy rose from ₹260 to ₹990 a week, a week with at most one order, and ₹315 ready to go into the Goa trip](docs/images/habits.png)

*The real app with made-up expenses.*

## From a habit to a goal

1. **Fill the book.** Say what you spend, photograph a bill, or add a bank statement. The app needs at least 10 expenses on 7 different days, spread over two weeks, before it says anything about habits. Until then there is an example book to look at.
2. **See the habit.** "Swiggy went from ₹260 to ₹990 a week. Skip 4 of those in four weeks and you could save about ₹1,350 a month."
3. **Try one thing for a week.** For example, at most one order. Your expenses fill in the week by themselves.
4. **Get a nudge when it matters**, such as when you ask "Can I buy this?" or add the third order of the week. There is at most one a day, only inside the app, and you can turn them off.
5. **Move what you kept.** If you stayed within the limit, one tap notes the difference in your goal.

It looks only at things you can choose to do less of: eating out, snacks, shopping, app cabs, entertainment and subscriptions. It leaves rent, groceries, medicines, school fees, loans, gifts, faith and family support alone. Without a goal, it tells you what the saving comes to in a year.

Goals are notes in your book. The app never holds or moves money.

## What you can say

| Say or type | What happens |
| --- | --- |
| "Where can I save?" or "मैं कहाँ बचा सकता हूँ?" | Your biggest saving, with its chart |
| "I'll try it" | Starts the week's try it has just offered |
| "Chai 40, auto 120" | Two expenses, added together |
| "The auto was 100, not 120" | Corrects the entry |
| "50,000 for a Goa trip by March" | Makes a goal with a date |
| "Goa mein 500 daal do" | Notes ₹500 in that goal |
| "Can I buy headphones for 4,000?" | Says what that does to your goal and saves nothing |
| "Salary aa gayi 42,000" | Notes money that came in |
| "How much did I spend on chai this month?" | Adds it up from your book |

Bill photos, PDF, Excel or CSV statements, card bills paid in parts, a monthly view and typing are there too.

![Asking in Hindi where to save, and asking whether to buy headphones for ₹4,000](docs/images/talk.png)

Languages: Hindi, English, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi and Odia.

## How it works

```mermaid
flowchart LR
  V([Your voice]) --> S[Saaras<br/>speech to text]
  S --> G[Gemma 4 on Token Factory<br/>what did they mean?]
  T([Typing]) --> G
  G --> C{Checks in code<br/>and Sarvam Prism}
  C -- in doubt --> Q[Ask the person]
  C -- clear --> B[(Your book)]
  P([Bill photo or PDF]) --> D[Document AI] --> R[You check and tap] --> B
  B --> H[Habits, tries and goals<br/>all sums in code]
  H --> A[Bulbul<br/>speaks the answer]
  Q --> A
```

| Sarvam product | Its job here |
| --- | --- |
| Saaras v4 | Writes down speech, including mixed Hindi and English |
| Token Factory, Gemma 4 | Turns a sentence into a proposed change, a question or a lookup, in a fixed JSON format. Also shows item names in the language of the page |
| Sarvam Prism | Gives a probability for close yes or no questions, such as "is this the entry they mean?" or "did this money come in?" |
| Sarvam 105B | Takes over when Gemma 4 is slow or fails, and sorts shops it does not know in PDF statements into categories |
| Document AI | Reads bill photos and PDF statements |
| Bulbul v4 | Speaks answers and questions |

The usual habit questions, such as "Where can I save?", are recognised in code, so typing one makes no model call.

The server is Python with FastAPI. The page is plain JavaScript with no framework. Data is in Postgres, or in a SQLite file on your own computer.

## How the money stays right

- **Code does the sums.** Totals, habits, goals and dates are worked out in whole paise. Models only propose what to write down, and the sentences with your totals are templates filled in by code.
- **Amounts are checked against what you said.** An amount that was not among the digits you said goes to Prism. If Prism is not sure, the app asks you.
- **Doubt means a question.** This includes two entries that could both be meant, or "maid ki salary 3,000 di", which is an expense although it has the word salary in it.
- **Photos and statements wait for you.** Nothing from them is saved until you have checked it.
- **Undo.** Any change to your expenses, goals or income can be undone for about two days, unless something later depends on it. Then the app refuses, so it does not overwrite newer work.

## Coming soon

**Payments that add themselves.** The next step is for Bahi Khata to work with your messages and mail, so you don't have to write down each expense. This is planned and not built yet. The app has a page about it.

- **Messages.** When your bank or payment app writes that you paid or got money, the amount, the shop and the day go into your book.
- **Mail.** Receipts, orders and card bills are added too, and each payment counts only once.
- **Your choice.** It starts only if you allow it. Anything unclear becomes a question, and Undo works as it does everywhere else.

## Privacy

- You are a guest. A random cookie opens your book, and the database stores only its hash. There is no email and no password. The code for optional sign-in is switched off on the live site.
- Bill photos and statement files are not stored by the app. They go to Sarvam's Document AI to be read (CSV files are read by our own code). How long Sarvam keeps them is up to Sarvam.
- Item names go to Gemma 4 on Sarvam so that the page can show them in your language.
- Recordings go to Sarvam to be written down and are not stored by the app. The text of your conversation stays in your book for up to 90 days, and you can clear it at any time.
- The microphone is asked for only when you tap it.
- The server's own request log is off. Error logs name the kind of error and the route, never what you said. Network addresses are kept only as hashes for the daily limits, and the key to them is deleted after a day or two.
- The page loads no scripts from other sites and has no analytics.

The book lives with that cookie, so clearing your browser's data means losing access to it.

## Measured with the real models

Made-up sentences in 11 languages, sent as text on 26 December 2026 to the version that went live that day (commit `dd0eb9c`):

| Set | Right | Wrong save | The rest |
| --- | --- | --- | --- |
| Expenses, corrections, questions | 305 of 388 | 1 | 78 asked back, 1 refused, 3 missed |
| Named goals | 73 of 81 | 0 | 6 asked back, 2 got another reply |
| Everyday expenses that sound like income | 41 of 43 | 0 | 2 asked back |
| Money that came in | 43 of 66 | 0 | 23 asked back |

- Of the 78 questions in the first set, 51 were about sentences that were already clear. Two earlier versions that day got 310 and 309 right, so 305 is not our best run.
- The goal and income sentences were also used to improve the app. Expect new ones to do worse.
- One made-up PDF statement with 20 rows: all 20 right.
- Eleven bill and payment pictures, tested on an earlier version the same day: nine totals right, a failed and a pending payment refused as they should be, one wrong date marked for checking.
- Amounts spoken in words, 27 December: 66 short recordings in 11 languages, read by Bulbul and written down by Saaras. All 66 amounts came back right, as digits.
- Typed in words, amounts are the weak spot, for example 350 understood as 303.
- Not measured yet: real voices, background noise, and habit questions in speech.

## Run it yourself

You need Python 3.10 or newer and a [Sarvam API key](https://dashboard.sarvam.ai).

```sh
git clone https://github.com/amurark3/voice-expense-tracker.git
cd voice-expense-tracker
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

export SARVAM_API_KEY="your key"
mkdir -p data
EXPENSES_DB=data/expenses.db SECURE_COOKIE=0 .venv/bin/uvicorn app.server:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000. On a phone it needs HTTPS, because browsers allow the microphone only on secure pages.

To use Postgres, set `DATABASE_URL` and leave out `EXPENSES_DB`. For Vercel, import the repository and set `SARVAM_API_KEY`, `DATABASE_URL` and `TRUST_PROXY=1`. `vercel.json` holds the rest.

## Tests

```sh
.venv/bin/python -m pytest -q
```

The tests use a stand-in for Sarvam, so they need no key and use no credits. Page tests are skipped without Node, and database tests without a local Postgres.
