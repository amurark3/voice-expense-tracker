"""Settings, read from the environment."""
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

SWITCH = {"1": True, "true": True, "0": False, "false": False}


@dataclass(frozen=True)
class Settings:
    db_path: str = "data/expenses.db"
    # Holds the password, so it must not appear when the settings are printed.
    database_url: str | None = field(default=None, repr=False)
    # Sign-in is off unless both are set.
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    recordings_per_day: int = 40
    summaries_per_day: int = 10
    stories_per_day: int = 3
    # Requests for how names are shown in the language of the page, each for many names.
    names_per_day: int = 60
    # Looks through the four weeks for insights. Each change to the entries may need a new one.
    insights_per_day: int = 40
    # Without it, summaries are plain.
    story_voice_model: str | None = field(default=None, repr=False)
    by_hand_per_day: int = 200
    edits_per_day: int = 300
    # These two apply separately to recordings, speech, summaries, stories, names and
    # insights, so a day can reach six times the number.
    network_per_day: int = 200
    global_per_day: int = 500
    # Every single request to Sarvam counts here, whatever it was for.
    sarvam_calls_per_day: int = 3000
    new_visitors_per_day: int = 2000
    # In each quarter of an hour. Networks also have network_per_day.
    logins_per_network: int = 30
    sign_ups_per_network: int = 5
    # Tries for one email from one network, so that nobody can lock the owner out from elsewhere.
    logins_per_email: int = 10
    logins_per_email_a_day: int = 30
    # For one email from everywhere.
    wrong_passwords_per_email_a_day: int = 200
    secure_cookie: bool = True
    trust_proxy: bool = False
    # Vercel sets this itself. It may run several copies of the app and freezes them between requests.
    many_copies: bool = False
    # The address the app has moved to. Its page then only leads there.
    moved_to: str | None = None


def setting(env: Mapping[str, str], name: str) -> str | None:
    """Blank counts as missing."""
    return env.get(name, "").strip() or None


def _switch(name: str, default: bool) -> bool:
    """A misspelt value must not quietly mean off."""
    text = os.environ.get(name)
    if text is None:
        return default
    value = SWITCH.get(text.strip().lower())
    if value is None:
        raise ValueError(f"{name} must be 1, true, 0 or false")
    return value


def _address(text: str | None) -> str | None:
    if text and not re.fullmatch(r"https://[A-Za-z0-9.-]+/?", text):
        raise ValueError("MOVED_TO must be an address such as https://example.com")
    return text


def load_settings() -> Settings:
    env = os.environ
    default = Settings()
    return Settings(
        db_path=setting(env, "EXPENSES_DB") or default.db_path,
        database_url=setting(env, "DATABASE_URL"),
        supabase_url=setting(env, "SUPABASE_URL"),
        supabase_publishable_key=setting(env, "SUPABASE_PUBLISHABLE_KEY"),
        recordings_per_day=int(env.get("RECORDINGS_PER_DAY", default.recordings_per_day)),
        summaries_per_day=int(env.get("SUMMARIES_PER_DAY", default.summaries_per_day)),
        stories_per_day=int(env.get("STORIES_PER_DAY", default.stories_per_day)),
        names_per_day=int(env.get("NAMES_PER_DAY", default.names_per_day)),
        insights_per_day=int(env.get("INSIGHTS_PER_DAY", default.insights_per_day)),
        story_voice_model=setting(env, "STORY_VOICE_MODEL"),
        by_hand_per_day=int(env.get("BY_HAND_PER_DAY", default.by_hand_per_day)),
        edits_per_day=int(env.get("EDITS_PER_DAY", default.edits_per_day)),
        network_per_day=int(env.get("NETWORK_PER_DAY", default.network_per_day)),
        global_per_day=int(env.get("GLOBAL_PER_DAY", default.global_per_day)),
        sarvam_calls_per_day=int(env.get("SARVAM_CALLS_PER_DAY", default.sarvam_calls_per_day)),
        new_visitors_per_day=int(env.get("NEW_VISITORS_PER_DAY", default.new_visitors_per_day)),
        logins_per_network=int(env.get("LOGINS_PER_NETWORK", default.logins_per_network)),
        logins_per_email=int(env.get("LOGINS_PER_EMAIL", default.logins_per_email)),
        logins_per_email_a_day=int(env.get("LOGINS_PER_EMAIL_A_DAY", default.logins_per_email_a_day)),
        sign_ups_per_network=int(env.get("SIGN_UPS_PER_NETWORK", default.sign_ups_per_network)),
        wrong_passwords_per_email_a_day=int(
            env.get("WRONG_PASSWORDS_PER_EMAIL_A_DAY", default.wrong_passwords_per_email_a_day)),
        secure_cookie=_switch("SECURE_COOKIE", default.secure_cookie),
        trust_proxy=_switch("TRUST_PROXY", default.trust_proxy),
        many_copies=_switch("VERCEL", default.many_copies),
        moved_to=_address(setting(env, "MOVED_TO")),
    )
