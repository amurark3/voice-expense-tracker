"""Settings that would only show later that they are missing. Checked before the app starts."""
from collections.abc import Mapping


def check_environment(env: Mapping[str, str]) -> None:
    if not (env.get("DATABASE_URL") or env.get("EXPENSES_DB")):
        raise RuntimeError("Set DATABASE_URL to use Postgres. To keep expenses in a file on this computer instead,"
                           " set EXPENSES_DB to its path")
    pair = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY")
    missing = [name for name in pair if not env.get(name)]
    if len(missing) == 1:
        raise RuntimeError(f"{missing[0]} is missing. Sign-in needs both {' and '.join(pair)}, or neither")
