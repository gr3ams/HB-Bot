# HB-Bot 2.2.1

A Telegram bot for birthday reminders in Russian and English. Each person can
choose a language and time zone in Settings. The time zone picker shows the
current time in each UTC offset. Menus and prompts update in place to keep the
chat tidy. Event dates are entered in the natural order for each language.
Reminder time is configured once in Settings and defaults to 00:01. English
uses 12-hour input (for example `12:01AM`); Russian uses 24-hour input (for
example `00:01`). The chosen time is used for both reminders, on the event day
and one week earlier. Set the time zone in Settings so the reminder follows
your local clock; a new account defaults to UTC. New users see English first
and can switch to Russian from the welcome screen. `/start` opens the time-zone
step first; after saving it, the bot explains its features and adds one
persistent Menu button at the bottom of the chat. Use `/menu` or that button
to open the main menu.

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

- `/start` — begin setup with the time-zone picker
- `/menu` — open the main menu
- `/add` — add an event by name and date
- `/list` — show events
- `/delete_reminder` — choose an event to delete
- `/settings` — choose language, time zone, and reminder time
- `/help` — show help

The bot creates an empty `birthdays.sqlite3` database on first launch.
February 29 birthdays are treated as March 1 in non-leap years. The database
path can be changed with `HB_BOT_DB`. Keep the SQLite database private; it
contains personal data.
