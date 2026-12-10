# movie-alert

Every 10 minutes GitHub Actions checks the Star Cineplex movie list and sends a phone
notification (ntfy app) when tickets open for a film or a new film is announced.

- `check.py` - the checker
- `.github/workflows/check.yml` - the schedule
- `state.json` - what was seen last time (updated automatically)
- Secret `NTFY_TOPIC` - the ntfy channel name to subscribe to in the app
