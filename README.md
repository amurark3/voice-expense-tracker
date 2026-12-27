# Bahi Khata

Bahi Khata is an account book you talk to, in 11 languages. It writes down what you spend, helps you keep some of it, and tells you before you buy something what that would do to your savings. No account needed.

**[Try Bahi Khata](https://bahi-khata-fjir.onrender.com/)** · [Watch the 60-second demo on YouTube](https://www.youtube.com/watch?v=uYnQXx8Ur-Y) · [Read the launch post on X](https://x.com/adimurarka14/status/2136713949852905730)

In the demo, one sentence in Hindi logs ₹40 for chai and ₹120 for an auto ride. A second voice command corrects the fare to ₹100, bringing the total to ₹140.

Built for the **Save More Money** track of the Sarvam Year-End Hackathon.

## How it helps you save

- **A savings goal.** Say "I have 6,000 till the end of the month and want to keep 3,000". The Savings page then shows what is left for today, and a clay pot fills as the days pass.
- **Can I buy this?** Ask "can I spend 1,500 on shoes?" or type a price. You see today, each day from tomorrow, and your goal, now and after buying. Asking never writes anything down.
- **Bill photos.** Photograph a bill or a UPI payment, check what was read, and add all of it, an equal split or only your share. Pending and failed payments are not added. The photo is not kept.
- **Your week, told aloud.** Hear where the money went, and what one treat less would leave you.

## How it works

1. You tap the mic and talk. **Saaras** writes down what you said.
2. **Gemma 4 on Sarvam** works out whether it is a new expense, a correction or a question, and replies in a fixed JSON format.
3. **Sarvam Prism** checks close calls, such as whether two names mean the same purchase. If anything is unclear, the app asks you.
4. The app's own code does every sum. The AI never adds up your money.
5. **Bulbul** speaks questions, answers and the weekly summary. **Sarvam 105B** steps in when the first model is slow or fails.

6. **Document AI** reads bill photos. Nothing is saved until you have checked it.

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

## Tests

```sh
.venv/bin/python -m pytest -q
```

The latest check with the real models had 388 phrases in 11 languages. One changed the wrong entry, and the limit that let it through has been tightened since.

The tests use a stand-in for Sarvam, so they need no key and use no credits.
