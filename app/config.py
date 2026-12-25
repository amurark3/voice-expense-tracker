"""Settings, read from the environment."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str = "data/expenses.db"
    recordings_per_day: int = 40
    summaries_per_day: int = 10
    by_hand_per_day: int = 200
    # These two apply separately to recordings, speech and summaries,
    # so a day can reach three times the number.
    network_per_day: int = 200
    global_per_day: int = 500
    secure_cookie: bool = True
    trust_proxy: bool = False


def load_settings() -> Settings:
    env = os.environ
    default = Settings()
    return Settings(
        db_path=env.get("EXPENSES_DB", default.db_path),
        recordings_per_day=int(env.get("RECORDINGS_PER_DAY", default.recordings_per_day)),
        summaries_per_day=int(env.get("SUMMARIES_PER_DAY", default.summaries_per_day)),
        by_hand_per_day=int(env.get("BY_HAND_PER_DAY", default.by_hand_per_day)),
        network_per_day=int(env.get("NETWORK_PER_DAY", default.network_per_day)),
        global_per_day=int(env.get("GLOBAL_PER_DAY", default.global_per_day)),
        secure_cookie=env.get("SECURE_COOKIE", "1") != "0",
        trust_proxy=env.get("TRUST_PROXY", "0") == "1",
    )
