"""A pot belongs to one book. Its creation batch is its id. A move has its own batch."""
from dataclasses import dataclass, fields
from datetime import date

from app.database import Database, Gone
from app.pot_sums import Pot
from app.rules import InvalidAction, MAX_ITEM, paise_of
from app.wording import has_words, untagged

MAX_POTS = 12
ICONS = {
    "trip": "trip travel holiday vacation goa yatra यात्रा गोवा घूमना सफर सैर সফর গোয়া பயணம் విహారయాత్ర प्रवास સહેલ પ્રવાસન ಪ್ರವಾಸವು യാത്രാച്ചെലവ് ਯਾਤਰਾ ଭ୍ରମଣ ভ্রমণ சுற்றுலா ప్రయాణం सहल પ્રવાસ ಪ್ರವಾಸ യാത്ര ਸਫ਼ਰ ଯାତ୍ରା",
    "phone": "phone mobile iphone फोन फ़ोन मोबाइल ফোন போன் ఫోన్ મોબાઇલ ಫೋನ್ ഫോൺ ਫੋਨ ଫୋନ",
    "gift": "birthday anniversary gift shaadi shadi wedding marriage शादी जन्मदिन सालगिरह तोहफा জন্মদিন বিয়ে திருமணம் పెళ్లి పుట్టినరోజు लग्न वाढदिवस લગ્ન જન્મદિવસ ಮದುವೆ ಹುಟ್ಟುಹಬ್ಬ കല്യാണം വിവാഹം ജന്മദിനം ਵਿਆਹ ਜਨਮਦਿਨ ବାହାଘର ଜନ୍ମଦିନ উপহার பிறந்தநாள் బహుమతి भेट ભેટ ಉಡುಗೊರೆ സമ്മാനം ਤੋਹਫ਼ਾ ଉପହାର",
    "festival": "diwali eid holi christmas festival दिवाली दीपावली ईद त्योहार पूजा दुर्गापूजा পুজো দুর্গাপুজো ঈদ பொங்கல் தீபாவளி దీపావళి సంక్రాంతి दिवाळी ગણેશોત્સવ દિવાળી ದೀಪಾವಳಿ ഓണം വിഷു ਦੀਵਾਲੀ ଦୀପାବଳି",
    "home": "home house flat ghar घर मकान বাড়ি வீடு ఇల్లు ઘર ಮನೆ വീട് ਘਰ ଘର",
    "vehicle": "car bike scooter vehicle gaadi गाड़ी कार बाइक গাড়ি கார் కారు ગાડી ಕಾರು കാർ ਕਾਰ କାର",
    "school": "school tuition college education fees पढ़ाई फीस फ़ीस स्कूल शिक्षा স্কুল পড়াশোনা பள்ளி படிப்பு ఫీజు స్కూల్ शाळा फी શાળા ફી ಶಾಲೆ ಶುಲ್ಕ സ്കൂൾ ഫീസ് ਸਕੂਲ ਫੀਸ ସ୍କୁଲ ପାଠପଢ଼ା",
    "health": "hospital health medical surgery इलाज अस्पताल सेहत",
    "clothes": "clothes dress shoes kapde कपड़े जूते",
    "emergency": "emergency emergencies आपातकाल इमरजेंसी",
}
_FIELDS = "id, list_id, name, icon, target, due, monthly, fixed, started, pinned, batch"
POT_QUERY = """SELECT p.*, CAST(COALESCE(SUM(m.amount),0) AS BIGINT) AS saved, MIN(m.day) AS since,
 CAST(SUM(CASE WHEN m.day BETWEEN ? AND ? THEN m.amount ELSE 0 END) AS BIGINT) AS put
 FROM pots p LEFT JOIN pot_moves m ON p.id=m.pot_id WHERE p.list_id=? GROUP BY p.id ORDER BY p.id"""


@dataclass(frozen=True)
class PotChange:
    today: date
    kind: str
    id: int | None
    values: dict
    expected: int | None = None  # a spoken request may have waited for a reply


def icon_for(name, hint="other"):
    return next((key for key, words in ICONS.items() if any(has_words(name, w) for w in words.split())),
                hint if hint in ICONS else "other")


def checked(fields: dict, today: date) -> dict:
    values = dict(fields)
    if "name" in values:
        name = values["name"]
        if not name or len(name) > MAX_ITEM or "\0" in name or not untagged(name):
            raise InvalidAction("name")
        values["name"] = name.strip()
    if "fixed" in values and not isinstance(values["fixed"], bool):
        raise InvalidAction("fixed")
    if "icon" in values and values["icon"] not in (*ICONS, "other"):
        raise InvalidAction("icon")
    if "by" in values:
        due = values.pop("by")
        if due is not None:
            try:
                day = date.fromisoformat(due)
            except (TypeError, ValueError):
                raise InvalidAction("date") from None
            if day < today or day.isoformat() != due:
                raise InvalidAction("date")
        values["due"] = due
    for key in ("target", "monthly", "saved", "amount"):
        if key in values and not (key == "saved" and values[key] == 0):
            values[key] = paise_of(values[key])
            if key != "monthly" and values[key] is None:
                raise InvalidAction("amount")
    return values


def pot_args(book, today):
    return today.replace(day=1).isoformat(), today.isoformat(), book


def read_pot(row):
    values = {field.name: row[field.name] for field in fields(Pot)}
    values["fixed"] = bool(values["fixed"])
    for key in ("started", "due", "since"):
        if values[key]:
            values[key] = date.fromisoformat(values[key])
    return Pot(**values)


def _read(db, book, today):
    return map(read_pot, db.execute(POT_QUERY, pot_args(book, today)).fetchall())


def _moves(db, book, number):
    return [dict(row) for row in db.execute(
        "SELECT batch_id, day, amount FROM pot_moves JOIN pots ON pots.id=pot_moves.pot_id"
        " WHERE list_id=? AND pot_id=? ORDER BY batch_id DESC", (book, number)).fetchall()]


def _rows(db, book):
    query = """SELECT p.*, CAST(COALESCE(SUM(m.amount), 0) AS BIGINT) AS saved
               FROM pots p LEFT JOIN pot_moves m ON p.id=m.pot_id WHERE p.list_id=? GROUP BY p.id"""
    return {r["id"]: dict(r) for r in db.execute(query, (book,)).fetchall()}


def pot_versions(db, book):
    return {r["id"]: dict(r) for r in db.execute(
        "SELECT id, batch, pinned FROM pots WHERE list_id=?", (book,)).fetchall()}


def _write(db, row):
    db.execute(f"INSERT INTO pots ({_FIELDS}) VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT (id) DO UPDATE SET"
               " name=excluded.name, icon=excluded.icon, target=excluded.target, due=excluded.due,"
               " monthly=excluded.monthly, fixed=excluded.fixed, pinned=excluded.pinned, batch=excluded.batch",
               tuple(row[key] for key in _FIELDS.split(", ")))


def _move(db, number, batch_id, day, amount):
    db.execute("INSERT INTO pot_moves (pot_id,batch_id,day,amount) VALUES (?,?,?,?)", (number, batch_id, day, amount))


def _updated(book, rows, change, batch):
    kind, number, today = change.kind, change.id, change.today
    fields = dict(change.values)
    if kind == "create":
        if len(rows) >= MAX_POTS:
            raise InvalidAction("full")
        saved = fields.pop("saved", 0)
        icon = fields.setdefault("icon", icon_for(fields["name"]))
        fields["fixed"] = int(fields.get("fixed", icon in {"trip", "gift", "school", "festival"}))
        return dict(id=batch, list_id=book, started=today.isoformat(), batch=batch, pinned=0,
                    **{"due": None, "monthly": None, **fields}), saved
    if number not in rows or change.expected is not None and rows[number]["batch"] != change.expected:
        raise Gone(number)
    row = {**rows[number], "batch": batch}
    if kind == "edit":
        if "fixed" in fields:
            fields["fixed"] = int(fields["fixed"])
        # Another amount in it is a move like any other, so that the record adds up.
        saved = fields.pop("saved", row["saved"])
        return {**row, **fields}, saved - row["saved"]
    if kind == "first":
        return {**row, "pinned": 1}, 0
    if kind == "remove":
        return None, 0
    amount = fields["amount"]
    if kind == "take":
        if amount > row["saved"]:
            raise InvalidAction("balance")
        amount = -amount
    return row, amount


def change_pot(db, book, change, batch):
    rows = _rows(db, book)
    row, amount = _updated(book, rows, change, batch)
    number = row["id"] if row else change.id
    affected, removed = [number], []
    if change.kind == "first":
        for old in rows.values():
            if old["pinned"] and old["id"] != number:
                affected.append(old["id"])
                _write(db, {**old, "pinned": 0, "batch": batch})
    if row:
        _write(db, row)
        if amount:
            _move(db, number, batch, change.today.isoformat(), amount)
    else:
        removed = _moves(db, book, number)
        db.execute("DELETE FROM pots WHERE list_id=? AND id=?", (book, number))
    if row:
        row["saved"] = row.get("saved", 0) + amount
    note = {"after": row, "kind": change.kind, "before": [rows.get(i) for i in affected], "ids": affected, "batch": batch,
            "removed": removed, "deleted": not row, "move": bool(amount)}
    return {"before": None, "after": None, "pot": note}


def can_undo_pot(rows, note):
    batch = note["batch"]
    number = note["ids"][0]
    if note["deleted"]:
        if number in rows or len(rows) >= MAX_POTS:
            return False
    elif any(rows.get(i, {}).get("batch") != batch for i in note["ids"]):
        return False
    if any(r and r["pinned"] for r in note["before"]):
        if any(r["pinned"] and i not in note["ids"] for i, r in rows.items()):
            return False
    return True


def undo_pot(db, book, note):
    if not can_undo_pot(pot_versions(db, book), note):
        return False
    number, batch = note["ids"][0], note["batch"]
    if note["move"]:
        db.execute("DELETE FROM pot_moves WHERE pot_id=? AND batch_id=?", (number, batch))
    for row in note["before"]:
        if row:
            _write(db, row)
        else:
            db.execute("DELETE FROM pots WHERE list_id=? AND id=?", (book, number))
    for move in note["removed"]:
        _move(db, number, **move)
    return True


class Pots(Database):
    def pots(self, book, today):
        with self._db() as db:
            return list(_read(db, book, today))

    def pot_detail(self, book, number, today):
        with self._change(book) as db:
            pot = next((p for p in _read(db, book, today) if p.id == number), None)
            if not pot:
                raise Gone(number)
            return pot, _moves(db, book, number)
