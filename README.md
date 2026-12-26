# Bahi Khata

Bahi Khata lets you log and correct expenses by voice in 11 languages. You can hear a weekly spending summary or explore a month of expenses by day and category.

**[Try Bahi Khata](https://bahi-khata-fjir.onrender.com/)** · [Watch the 60-second demo on YouTube](https://www.youtube.com/watch?v=uYnQXx8Ur-Y) · [Read the launch post on X](https://x.com/adimurarka14/status/2136713949852905730)

In the demo, one sentence in Hindi logs ₹40 for chai and ₹120 for an auto ride. A second voice command corrects the fare to ₹100, bringing the total to ₹140.

Built for the **Save More Money** track of the Sarvam Year-End Hackathon.

## How it works

1. You tap the mic and talk. **Saaras** writes down what you said.
2. **Gemma 4 on Sarvam** works out whether it is a new expense, a correction or a question, and replies in a fixed JSON format.
3. **Sarvam Prism** checks close calls, such as whether two names mean the same purchase. If anything is unclear, the app asks you.
4. The app's own code does every sum. The AI never adds up your money.
5. **Bulbul** speaks questions, answers and the weekly summary. **Sarvam 105B** steps in when the first model is slow or fails.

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

The tests use a stand-in for Sarvam, so they need no key and use no credits.
