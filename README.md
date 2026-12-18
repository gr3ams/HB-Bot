# HB-Bot 2.0

A Telegram bot for birthday reminders in Russian and English. Each person can
choose a language and UTC offset in Settings. The bot sends one reminder a week
before the birthday and another on the day, at the selected local time.

## Setup

1. Install Python 3.10 or newer.
2. Create a virtual environment and install dependencies:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Create a new bot token with BotFather and set it in the environment. Do not
   reuse a token that was ever committed or shared:

   ```sh
   export TELEGRAM_BOT_TOKEN='your-new-token'
   python3 main.py
   ```

   On Windows PowerShell, use `$env:TELEGRAM_BOT_TOKEN = 'your-new-token'`.

## Commands

- `/start` — open the main menu
- `/add` — add a birthday (`DD-MM HH:MM`, for example `10-09 09:30`)
- `/list` — show reminders; tap a reminder to delete it
- `/settings` — choose Russian or English and set a UTC offset such as `+03:00`
- `/help` — show help

The bot creates an empty `birthdays.sqlite3` database on first launch.
February 29 birthdays are treated as March 1 in non-leap years. The database
path can be changed with `HB_BOT_DB`. Keep the SQLite database private; it
contains personal data.
