# Bahi Khata

Bahi Khata is an account book you talk to, in 11 languages. Tell it what you are saving for, and it shows what each expense does to that goal. No account needed.

**[Try Bahi Khata](https://bahi-khata-voice.vercel.app/)** · [Watch the first demo on YouTube](https://www.youtube.com/watch?v=uYnQXx8Ur-Y) · [Read the launch post on X](https://x.com/adimurarka14/status/2136713949852905730)

Built for the **Save More Money** track of the Sarvam Year-End Hackathon.

## How it helps you save

- **Goals with names.** Say "50,000 for a Goa trip by March". Goa gets its own pot, and "Goa mein 500 daal do" puts money in it. A trip keeps its date, so the app tells you how much a month gets you there. A phone can simply come sooner.
- **Can I buy this?** Ask "can I buy headphones for 4,000?" and hear what that does to your first goal. Asking never writes anything down.
- **What came in and what stayed.** Say "salary aa gayi 42,000". Each month shows what came in, what you spent and what stayed.
- **Card bills in parts.** Pay a bill in two or three goes and see what is left. The app asks once whether that card's purchases are already in your book, so nothing counts twice.
- **Bank and card statements.** Add a PDF or CSV and pick what goes in.
- **Bill photos.** Photograph a bill or a UPI payment and add all of it, an equal split or only your share.
- **Your week, told aloud**, with where the money went and what one treat less would leave you.

Pots are notes in your book. The app does not hold or move money. Every change made by voice can be undone.

## How it works

1. You tap the mic and talk. **Saaras** writes down what you said.
2. **Gemma 4 on Sarvam** works out what you meant, such as a new expense, a correction, a goal or a question, and replies in a fixed JSON format.
3. **Sarvam Prism** checks the close calls. "Maid ki salary 3,000 di" is an expense, although it has the word salary in it. If the app still cannot tell, it asks you.
4. The app's own code does every sum. The AI never adds up your money.
5. **Bulbul** speaks questions, answers and the weekly summary. **Sarvam 105B** steps in when the first model is slow or fails.
6. **Document AI** reads bill photos and PDF statements. Nothing is saved until you have checked it. The files are not kept.

Languages: Hindi, English, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi and Odia.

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

Open http://localhost:8000 and allow the microphone. To try it from a phone, put it behind HTTPS, because browsers only allow the microphone on secure pages.

Expenses are kept in a SQLite file. To use Postgres instead, set `DATABASE_URL`.

### Put it online

The live app runs on Vercel, next to a Supabase database in Tokyo. Import the repository, set `SARVAM_API_KEY`, `DATABASE_URL` and `TRUST_PROXY=1`, and deploy. `vercel.json` holds the rest. `render.yaml` does the same for Render.

## Tests

```sh
.venv/bin/python -m pytest -q
```

Checks with the real models, on made-up sentences in 11 languages (26 December 2026):

| Check | Right | Saved something wrong |
| --- | --- | --- |
| Expenses, corrections and questions | 305 of 388 | 1 |
| Named goals | 73 of 81 | 0 |
| Everyday expenses that sound like income | 41 of 43 | 0 |
| Money that came in | 43 of 66 | 0 |

Nearly all the rest got a question back. Some of those were needed, others were not. The goal and income sentences were also used to improve the app, so expect real speech to do a little worse.

The tests use a stand-in for Sarvam, so they need no key and use no credits.
