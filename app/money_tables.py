"""Added inside the same schema transaction and access controls as the book."""
from app.income_book import restore, superseded

TABLES = """
CREATE TABLE IF NOT EXISTS income (
 id {id}, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 batch {int} NOT NULL, item TEXT NOT NULL, amount_paise {int} NOT NULL, day {day} NOT NULL,
 kind TEXT NOT NULL, source TEXT, UNIQUE(list_id, source));
CREATE INDEX IF NOT EXISTS income_day ON income(list_id, day);
CREATE TABLE IF NOT EXISTS card_bills (
 id {id}, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 card TEXT NOT NULL, batch {int} NOT NULL, amount {int} NOT NULL, day {day} NOT NULL,
 due {day}, purchases {int} NOT NULL, UNIQUE(list_id,card,day,batch));
CREATE TABLE IF NOT EXISTS card_payments (
 id {id}, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 card TEXT NOT NULL, batch {int} NOT NULL, amount {int} NOT NULL, day {day} NOT NULL,
 source TEXT, UNIQUE(list_id, source));
CREATE TABLE IF NOT EXISTS card_choices (
 list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 card TEXT NOT NULL, batch {int} NOT NULL, in_book {int}, category TEXT,
 PRIMARY KEY(list_id, card, batch));
CREATE TABLE IF NOT EXISTS card_entries (
 list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 payment {int} NOT NULL, entry_id {int} PRIMARY KEY, batch {int} NOT NULL);
CREATE INDEX IF NOT EXISTS payment_entries ON card_entries(list_id,payment);
CREATE TABLE IF NOT EXISTS pay_returns (
 list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
 source TEXT NOT NULL, batch {int} NOT NULL,
 item TEXT NOT NULL, amount {int} NOT NULL, day {day} NOT NULL, PRIMARY KEY(list_id, source));
"""


def undo_money(db, owner, batch, income=None):
    if batch in superseded(db, owner):
        return False
    # Undo in reverse order on the same card. Later payments may rely on this answer or bill.
    if db.execute("SELECT 1 FROM card_choices a JOIN card_choices b ON a.list_id=b.list_id AND a.card=b.card"
                  " WHERE a.list_id=? AND a.batch=? AND b.batch>a.batch", (owner, batch)).fetchone():
        return False
    db.execute("UPDATE talks SET answer=NULL WHERE list_id=? AND data LIKE ?", (owner, '%"income_answer": true%'))
    for table in ("income", "card_bills", "card_choices", "card_payments", "card_entries", "pay_returns"):
        db.execute(f"DELETE FROM {table} WHERE list_id=? AND batch=?", (owner, batch))
    return restore(db, owner, income)
