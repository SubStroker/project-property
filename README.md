# PROJECT PROPERTY — private accountability app

A starter Flask web app with private accounts, randomized task assignment, written evidence submission, optional AI review, and configurable boundaries. The visual language is modern corporate / executive compliance.

## Run locally
1. Install Python 3.10+.
2. `python -m venv .venv` and activate it.
3. `pip install -r requirements.txt`
4. Set a strong `SECRET_KEY`.
5. Optional: set `OPENAI_API_KEY` for AI text review.
6. `python app.py`, then visit http://localhost:5000.

Without an API key, submissions are saved for manual review; the app does not pretend AI checked them.

## Deploy
Push this folder to a private GitHub repository and create a Render Web Service using the included `render.yaml`. Set `OPENAI_API_KEY` in Render's environment settings. Keep the persistent disk enabled for SQLite. Use a unique, high-entropy `SECRET_KEY`.

## Current scope
- Private username/password login (password hashes; session cookie).
- Server-side random task scheduling and deadline tracking.
- Written evidence only; no intimate-image collection.
- Optional AI review of ordinary task evidence.
- Boundary and personal-inventory notes.
- Supervisor page placeholder; no shareable access link yet.

## Important production hardening before public use
This is an MVP starter, not a security-audited service. Before storing sensitive information or inviting anyone:
- Add CSRF protection, login rate limiting, email/account recovery, secure cookie settings, database backups, and monitoring.
- Use managed Postgres rather than SQLite if scaling beyond one instance.
- Add a proper timezone setting (current schedule and displayed deadlines use UTC).
- Implement supervisor access with expiring, single-use invitation tokens, reviewer-only permissions, and revocation.
- Add data export/deletion and retention controls.
- Keep tasks and consequences voluntary, reversible, and non-injurious. The AI reviewer is fallible and must not be used for safety-critical verification.

The app deliberately does not automate physical punishments, sexual instructions, restraint, deprivation, coercion, blackmail, or non-consensual scenarios. You can stop using it at any time.
