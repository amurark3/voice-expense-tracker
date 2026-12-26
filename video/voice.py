"""Generate and cache synthetic demo speech through the project's Sarvam client."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
from app.sarvam import connect

out = Path(__file__).parent / "public"
out.mkdir(exist_ok=True)
lines = {
    "hook": "Think back to yesterday. How much did you spend on the little things?",
    "intro": "Meet Bahi Khata. A pocket expense book you can talk to.",
    "choose": "Choose your language. Tap the mic, and say what you spent.",
    "add": "आज चाय पे चालीस रुपये और ऑटो पे एक सौ बीस रुपये खर्च किए।",
    "result": "Two expenses, in one breath. Forty for chai, a hundred and twenty for the auto.",
    "oops": "Hang on. The auto fare was only a hundred. Just say so.",
    "edit": "आज ऑटो का खर्च बदलकर सौ रुपये कर दो।",
    "fixed": "The fare changes, and the total comes down to a hundred and forty rupees.",
    "week": "Want to hear how your week went?",
    "month": "Open the month to see where your money went. Tap a day to see every entry.",
    "languages": "From Hindi to Tamil, it works in eleven languages.",
    "outro": "बही खाता। बोल के हिसाब रखो।",
}
old = out/"lines.json"
cache = json.loads(old.read_text()) if old.is_file() else {}
def make(item):
    name,text = item
    path = out/(name+".mp3")
    if not path.exists() or cache.get(name) != text:
        sound = connect().speak(text, "hi-IN" if name in ("add","edit","outro") else "en-IN")
        if not sound: raise ValueError(name)
        path.write_bytes(sound)
    print(name, path.stat().st_size, flush=True)
with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(make, lines.items()))
old.write_text(json.dumps(lines, ensure_ascii=False, indent=2))
