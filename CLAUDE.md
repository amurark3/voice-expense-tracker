# Secrets

Never read, print, edit, source, copy or inspect `.env` files by any means, including scripts, masked output or length checks. Never print environment variables that hold secrets. If a command needs values from `.env`, give it to the user to run.

The Sarvam key lives in 1Password. Use it only through `op run` with an `op://` reference, to run this project's own code. Never reveal it (`op read`, `op item get`, `op inject`, `--no-masking`, or printing the environment under `op run`), and never access items in other vaults.
