"""The tables, once for both databases, and who may use them on Postgres.

Every table must be created here. That closes it to Supabase's public roles in the same transaction.
"""

from app.money_tables import TABLES

_TABLES = """
CREATE TABLE IF NOT EXISTS lists (
  id {id}, language TEXT NOT NULL, edits {int} NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS accounts (
  id TEXT PRIMARY KEY, list_id {int} UNIQUE REFERENCES lists(id));
CREATE TABLE IF NOT EXISTS visitors (
  token_hash TEXT PRIMARY KEY, list_id {int} REFERENCES lists(id), account_id TEXT REFERENCES accounts(id),
  used {day} NOT NULL);
CREATE TABLE IF NOT EXISTS entries (
  id {id}, list_id {int} NOT NULL REFERENCES lists(id),
  item TEXT NOT NULL, amount_paise {int} NOT NULL, category TEXT NOT NULL,
  day {day} NOT NULL, by_user {int} NOT NULL, version {int} NOT NULL,
  chosen {int} NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS entries_by_day ON entries(list_id, day);
CREATE TABLE IF NOT EXISTS bill_jobs (
  handle TEXT PRIMARY KEY, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
  remote TEXT NOT NULL, expires {int} NOT NULL, next_poll {int} NOT NULL);
CREATE TABLE IF NOT EXISTS bill_totals (
  entry_id {int} PRIMARY KEY, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE, total {int} NOT NULL);
CREATE TABLE IF NOT EXISTS statement_sources (
  entry_id {int} PRIMARY KEY, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE, source TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS statement_by_source ON statement_sources(list_id, source);
CREATE TABLE IF NOT EXISTS batches (
  id {id}, list_id {int} NOT NULL, request_id TEXT NOT NULL,
  changes TEXT NOT NULL, undone {int} NOT NULL DEFAULT 0, day {day} NOT NULL, UNIQUE(list_id, request_id));
CREATE TABLE IF NOT EXISTS talks (
  list_id {int} PRIMARY KEY, version {int} NOT NULL, data TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS results (
  list_id {int} NOT NULL, request_id TEXT NOT NULL, day {day} NOT NULL, data TEXT NOT NULL,
  PRIMARY KEY(list_id, request_id));
CREATE TABLE IF NOT EXISTS chat_turns (
  id {id}, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
  request_id TEXT NOT NULL, day {day} NOT NULL, data TEXT NOT NULL, batch_id {int},
  changes TEXT NOT NULL, undone {int} NOT NULL DEFAULT 0, UNIQUE(list_id, request_id));
CREATE TABLE IF NOT EXISTS chat_audio (
  turn_id {int} PRIMARY KEY REFERENCES chat_turns(id) ON DELETE CASCADE, audio {bytes} NOT NULL);
CREATE INDEX IF NOT EXISTS chat_by_list ON chat_turns(list_id, id);
CREATE INDEX IF NOT EXISTS chat_by_day ON chat_turns(day);
CREATE TABLE IF NOT EXISTS usage (
  kind TEXT, key TEXT, day {day}, count {int} NOT NULL, PRIMARY KEY(kind, key, day));
CREATE TABLE IF NOT EXISTS daily_keys (day {day} PRIMARY KEY, key {bytes} NOT NULL);
CREATE TABLE IF NOT EXISTS spoken (
  list_id {int} NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, day {day} NOT NULL,
  text TEXT NOT NULL, audio {bytes} NOT NULL,
  PRIMARY KEY(list_id, kind));
CREATE TABLE IF NOT EXISTS shown_names (
  list_id {int} NOT NULL, name TEXT NOT NULL, language TEXT NOT NULL,
  shown TEXT, tries {int} NOT NULL, tried {int} NOT NULL, by_user {int} NOT NULL DEFAULT 0,
  PRIMARY KEY(list_id, name, language));
CREATE TABLE IF NOT EXISTS pots (
  id {int} PRIMARY KEY, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
  name TEXT NOT NULL, icon TEXT NOT NULL, target {int} NOT NULL, due {day}, monthly {int},
  fixed {int} NOT NULL, started {day} NOT NULL, pinned {int} NOT NULL, batch {int} NOT NULL);
CREATE INDEX IF NOT EXISTS pots_by_list ON pots(list_id);
CREATE TABLE IF NOT EXISTS pot_moves (
  batch_id {int} PRIMARY KEY, pot_id {int} NOT NULL REFERENCES pots(id) ON DELETE CASCADE,
  day {day} NOT NULL, amount {int} NOT NULL);
CREATE INDEX IF NOT EXISTS moves_by_pot ON pot_moves(pot_id, day);
CREATE TABLE IF NOT EXISTS habit_prompts (
  list_id {int} PRIMARY KEY REFERENCES lists(id) ON DELETE CASCADE,
  dismissed {day} NOT NULL, kept_id {int} NOT NULL);
CREATE TABLE IF NOT EXISTS habit_nudges (
  list_id {int} PRIMARY KEY REFERENCES lists(id) ON DELETE CASCADE, enabled {int} NOT NULL DEFAULT 1,
  last_day {day}, last_id TEXT);
CREATE TABLE IF NOT EXISTS habit_tries (
  id {id}, list_id {int} NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
  request_id TEXT NOT NULL, started {day} NOT NULL, finished {day} NOT NULL, plan TEXT NOT NULL,
  answer TEXT, put_batch {int}, put_request TEXT, UNIQUE(list_id, request_id), UNIQUE(list_id, put_request));
CREATE TABLE IF NOT EXISTS insights (
  list_id {int} PRIMARY KEY REFERENCES lists(id) ON DELETE CASCADE,
  key TEXT NOT NULL, day {day} NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS goals (
  list_id {int} PRIMARY KEY REFERENCES lists(id), first_day {day} NOT NULL, last_day {day} NOT NULL,
  money {int} NOT NULL, saving {int} NOT NULL, after_entry {int} NOT NULL, batch {int} NOT NULL);
"""

_TABLES += TABLES

# AUTOINCREMENT, because the number of a deleted list, entry or batch must never come back.
SQLITE = _TABLES.format(id="INTEGER PRIMARY KEY AUTOINCREMENT", int="INTEGER", day="TEXT", bytes="BLOB")

# Row-level security without any policy hides every row from all but the owner of the tables.
_ACCESS = """
DO $$
DECLARE name text;
BEGIN
  FOR name IN SELECT relname FROM pg_class
    WHERE relnamespace = 'expenses'::regnamespace AND relkind = 'r' AND NOT relrowsecurity
  LOOP
    EXECUTE format('ALTER TABLE expenses.%I ENABLE ROW LEVEL SECURITY', name);
  END LOOP;
  FOR name IN SELECT 'PUBLIC' UNION ALL
    SELECT quote_ident(rolname) FROM pg_roles WHERE rolname IN ('anon', 'authenticated')
  LOOP
    EXECUTE 'REVOKE ALL ON SCHEMA expenses FROM ' || name;
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA expenses FROM ' || name;
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA expenses FROM ' || name;
  END LOOP;
END $$;
"""

# Sent as one message, so it is one transaction and the lock lasts until all of it is done.
POSTGRES = (
    "SELECT pg_advisory_xact_lock(hashtext('expenses.schema'));\n"
    "CREATE SCHEMA IF NOT EXISTS expenses;\n"
    + _TABLES.format(id="BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY", int="BIGINT", day="DATE", bytes="BYTEA")
    + _ACCESS)
