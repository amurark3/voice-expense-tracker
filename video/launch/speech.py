"""Use the same Sarvam voice as the original demo. One request per uncached line."""
from pathlib import Path
from app.sarvam import connect

dest = Path(__file__).parent.parent / "public" / "launch"
dest.mkdir(parents=True, exist_ok=True)
lines = [
    "How did my forty rupee chai turn into four hundred rupees?",
    "In Bahi Khata, open Month. Tap Tea and Snacks.",
    "There it is. Ten cups of chai, forty rupees each.",
    "Clear the filter. Now tap the tallest bar.",
    "One hundred and sixty rupees that day. Forty for chai, and a hundred and twenty for the auto.",
    "Bahi Khata is live. What adds up for you?",
]
client = connect()
for i, line in enumerate(lines):
    mp3 = dest / f"line{i}.mp3"
    if not mp3.exists():
        mp3.write_bytes(client.speak(line, "en-IN"))
    print(i, mp3.stat().st_size, flush=True)
