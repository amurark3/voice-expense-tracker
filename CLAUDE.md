# Current scope

Keep Bahi Khata usable as a guest from the first tap. Do not add or enable login, signup, account prompts, email collection, or an authentication step for any feature. Leave the existing optional auth backend alone. This supersedes the older sign-in plans in docs/superpowers.

First visit goes from a short welcome to **Get started**, then language selection. Show the confirmation button in the selected language. Save the choice and open the ledger only after confirmation. The plain address opens Home for everyone, new or returning. A refresh keeps the page that was open. Only ask for microphone access when the person taps the mic.

Review [the Save More Money proposals](docs/save-more-money-review.md) before planning the next feature. These are ideas for review, not an instruction to build them all.

## Commits

Make a local commit for each meaningful, tested change. Follow the existing short `feat:`, `fix:`, `docs:` or `chore:` style. Explain the user-visible effect and any important reasoning. Stage only the files or hunks you worked on. Leave unrelated edits alone.

# Secrets

Never read, print, edit, source, copy or inspect `.env` files by any means, including scripts, masked output or length checks. Never print environment variables that hold secrets. If a command needs values from `.env`, give it to the user to run.

The Sarvam key lives in 1Password. Use it only through `op run` with an `op://` reference, to run this project's own code. Never reveal it (`op read`, `op item get`, `op inject`, `--no-masking`, or printing the environment under `op run`), and never access items in other vaults.
