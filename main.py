"""Telegram birthday reminder bot."""

from __future__ import annotations

import calendar
import html
import os
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta, timezone

import telebot
from telebot import types

from database import add_reminder, delete_reminder, get_reminders, get_user, has_sent, init_db, set_language, set_timezone, unsent_occurrences, mark_sent


TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your environment before starting the bot.")

bot = telebot.TeleBot(TOKEN)

TEXT = {
    "ru": {
        "hello": "👋 Привет, {name}! Я напомню о днях рождения за неделю и в сам день.",
        "menu": "Выберите действие:", "add": "➕ Добавить день рождения",
        "list": "📋 Мои напоминания", "settings": "⚙️ Настройки",
        "language": "🌐 Язык", "timezone": "🕒 Часовой пояс",
        "language_prompt": "Выберите язык:", "timezone_prompt": "Отправьте смещение от UTC, например <code>+03:00</code> или <code>-05:30</code>.",
        "timezone_saved": "Часовой пояс сохранён: UTC{offset}.", "bad_timezone": "Не понял смещение. Пример: <code>+03:00</code> или <code>-05:30</code>.",
        "name_prompt": "Как зовут именинника?", "date_prompt": "Введите дату и время напоминания в формате <code>ДД-ММ ЧЧ:ММ</code>, например <code>10-09 09:30</code>.",
        "added": "✅ Напоминание для <b>{name}</b> добавлено.", "bad_date": "Не получилось разобрать дату. Используйте формат <code>ДД-ММ ЧЧ:ММ</code>, например <code>10-09 09:30</code>.",
        "empty": "Пока напоминаний нет.", "list_title": "Ваши напоминания:", "deleted": "Удалено.",
        "cancel": "Отменить", "unknown": "Не понял сообщение. Используйте меню или /help.",
        "week": "Через неделю день рождения у <b>{name}</b> 🎁", "today": "Сегодня день рождения у <b>{name}</b> 🎉",
        "help": "Команды: /start, /add, /list, /settings. В настройках можно выбрать язык и часовой пояс.",
    },
    "en": {
        "hello": "👋 Hi, {name}! I’ll remind you a week before and on each birthday.",
        "menu": "Choose an action:", "add": "➕ Add a birthday",
        "list": "📋 My reminders", "settings": "⚙️ Settings",
        "language": "🌐 Language", "timezone": "🕒 Time zone",
        "language_prompt": "Choose a language:", "timezone_prompt": "Send your UTC offset, for example <code>+03:00</code> or <code>-05:30</code>.",
        "timezone_saved": "Time zone saved: UTC{offset}.", "bad_timezone": "Invalid offset. Example: <code>+03:00</code> or <code>-05:30</code>.",
        "name_prompt": "What is the birthday person’s name?", "date_prompt": "Send the birthday and reminder time as <code>DD-MM HH:MM</code>, for example <code>10-09 09:30</code>.",
        "added": "✅ Reminder for <b>{name}</b> added.", "bad_date": "I couldn’t read that date. Use <code>DD-MM HH:MM</code>, for example <code>10-09 09:30</code>.",
        "empty": "You don’t have any reminders yet.", "list_title": "Your reminders:", "deleted": "Deleted.",
        "cancel": "Cancel", "unknown": "I didn’t understand. Use the menu or /help.",
        "week": "{name}’s birthday is in one week 🎁", "today": "Today is {name}’s birthday 🎉",
        "help": "Commands: /start, /add, /list, /settings. Choose language and time zone in Settings.",
    },
}


def tr(chat_id: int, key: str, **kwargs: object) -> str:
    user = get_user(chat_id)
    language = user["language"] if user else "ru"
    return TEXT.get(language, TEXT["ru"])[key].format(**kwargs)


def main_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "add"), callback_data="add"),
        types.InlineKeyboardButton(tr(chat_id, "list"), callback_data="list"),
        types.InlineKeyboardButton(tr(chat_id, "settings"), callback_data="settings"),
    )
    return keyboard


def settings_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "language"), callback_data="language"),
        types.InlineKeyboardButton(tr(chat_id, "timezone"), callback_data="timezone"),
        types.InlineKeyboardButton("⬅️", callback_data="home"),
    )
    return keyboard


def show_list(chat_id: int) -> None:
    reminders = get_reminders(chat_id)
    if not reminders:
        bot.send_message(chat_id, tr(chat_id, "empty"), reply_markup=main_keyboard(chat_id))
        return
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    for reminder in reminders:
        label = f"{reminder['name']} — {reminder['day']:02d}-{reminder['month']:02d} {reminder['remind_at']}"
        keyboard.add(types.InlineKeyboardButton(label[:60], callback_data=f"delete:{reminder['id']}"))
    keyboard.add(types.InlineKeyboardButton("⬅️", callback_data="home"))
    bot.send_message(chat_id, tr(chat_id, "list_title"), reply_markup=keyboard)


@bot.message_handler(commands=["start"])
def start(message: types.Message) -> None:
    bot.send_message(message.chat.id, tr(message.chat.id, "hello", name=html.escape(message.from_user.first_name or "")), reply_markup=main_keyboard(message.chat.id))


@bot.message_handler(commands=["settings"])
def settings(message: types.Message) -> None:
    bot.send_message(message.chat.id, tr(message.chat.id, "menu"), reply_markup=settings_keyboard(message.chat.id))


@bot.message_handler(commands=["add"])
def add_command(message: types.Message) -> None:
    prompt = bot.send_message(message.chat.id, tr(message.chat.id, "name_prompt"))
    bot.register_next_step_handler(prompt, receive_name)


def receive_name(message: types.Message) -> None:
    if not message.text or message.text.startswith("/"):
        bot.send_message(message.chat.id, tr(message.chat.id, "unknown"), reply_markup=main_keyboard(message.chat.id))
        return
    name = message.text.strip()[:100]
    prompt = bot.send_message(message.chat.id, tr(message.chat.id, "date_prompt"))
    bot.register_next_step_handler(prompt, receive_date, name)


def receive_date(message: types.Message, name: str) -> None:
    match = re.fullmatch(r"\s*(\d{1,2})[-.](\d{1,2})\s+(\d{1,2}):(\d{2})\s*", message.text or "")
    if not match:
        bot.send_message(message.chat.id, tr(message.chat.id, "bad_date"), reply_markup=main_keyboard(message.chat.id))
        return
    day, month, hour, minute = map(int, match.groups())
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        bot.send_message(message.chat.id, tr(message.chat.id, "bad_date"), reply_markup=main_keyboard(message.chat.id))
        return
    try:
        date(2024, month, day)
    except ValueError:
        bot.send_message(message.chat.id, tr(message.chat.id, "bad_date"), reply_markup=main_keyboard(message.chat.id))
        return
    add_reminder(message.chat.id, name, month, day, f"{hour:02d}:{minute:02d}")
    bot.send_message(message.chat.id, tr(message.chat.id, "added", name=html.escape(name)), reply_markup=main_keyboard(message.chat.id), parse_mode="HTML")


@bot.message_handler(commands=["list"])
def list_command(message: types.Message) -> None:
    show_list(message.chat.id)


@bot.message_handler(commands=["help"])
def help_command(message: types.Message) -> None:
    bot.send_message(message.chat.id, tr(message.chat.id, "help"), reply_markup=main_keyboard(message.chat.id))


@bot.callback_query_handler(func=lambda call: True)
def callbacks(call: types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    data = call.data or ""
    bot.answer_callback_query(call.id)
    if data == "home":
        bot.send_message(chat_id, tr(chat_id, "menu"), reply_markup=main_keyboard(chat_id))
    elif data == "settings":
        bot.send_message(chat_id, tr(chat_id, "menu"), reply_markup=settings_keyboard(chat_id))
    elif data == "language":
        keyboard = types.InlineKeyboardMarkup()
        keyboard.add(types.InlineKeyboardButton("Русский", callback_data="lang:ru"), types.InlineKeyboardButton("English", callback_data="lang:en"))
        bot.send_message(chat_id, tr(chat_id, "language_prompt"), reply_markup=keyboard)
    elif data.startswith("lang:"):
        language = data.split(":", 1)[1]
        if language in TEXT:
            set_language(chat_id, language)
            bot.send_message(chat_id, tr(chat_id, "menu"), reply_markup=settings_keyboard(chat_id))
    elif data == "timezone":
        sent = bot.send_message(chat_id, tr(chat_id, "timezone_prompt"), parse_mode="HTML")
        bot.register_next_step_handler(sent, receive_timezone)
    elif data == "add":
        sent = bot.send_message(chat_id, tr(chat_id, "name_prompt"))
        bot.register_next_step_handler(sent, receive_name)
    elif data == "list":
        show_list(chat_id)
    elif data.startswith("delete:"):
        try:
            delete_reminder(chat_id, int(data.split(":", 1)[1]))
            bot.send_message(chat_id, tr(chat_id, "deleted"), reply_markup=main_keyboard(chat_id))
        except ValueError:
            bot.send_message(chat_id, tr(chat_id, "empty"), reply_markup=main_keyboard(chat_id))


def receive_timezone(message: types.Message) -> None:
    match = re.fullmatch(r"\s*([+-])(\d{1,2})(?::?(\d{2}))?\s*", message.text or "")
    if not match:
        bot.send_message(message.chat.id, tr(message.chat.id, "bad_timezone"), parse_mode="HTML", reply_markup=settings_keyboard(message.chat.id))
        return
    sign, hours, minutes = match.groups()
    hours, minutes = int(hours), int(minutes or 0)
    total = (hours * 60 + minutes) * (1 if sign == "+" else -1)
    if minutes not in (0, 15, 30, 45) or abs(total) > 14 * 60 or (abs(total) == 14 * 60 and minutes):
        bot.send_message(message.chat.id, tr(message.chat.id, "bad_timezone"), parse_mode="HTML", reply_markup=settings_keyboard(message.chat.id))
        return
    set_timezone(message.chat.id, total)
    offset = f"{sign}{hours:02d}:{minutes:02d}"
    bot.send_message(message.chat.id, tr(message.chat.id, "timezone_saved", offset=offset), reply_markup=settings_keyboard(message.chat.id))


@bot.message_handler(func=lambda message: True, content_types=["text"])
def fallback(message: types.Message) -> None:
    bot.send_message(message.chat.id, tr(message.chat.id, "unknown"), reply_markup=main_keyboard(message.chat.id))


def birthday_date(year: int, month: int, day: int) -> date:
    # Treat Feb 29 birthdays as March 1 in non-leap years.
    if month == 2 and day == 29 and not calendar.isleap(year):
        return date(year, 3, 1)
    return date(year, month, day)


def scheduler() -> None:
    while True:
        now_utc = datetime.now(timezone.utc)
        for reminder in unsent_occurrences():
            offset = timezone(timedelta(minutes=reminder["utc_offset_minutes"]))
            local_now = now_utc.astimezone(offset)
            birthday = birthday_date(local_now.year, reminder["month"], reminder["day"])
            if birthday < local_now.date():
                birthday = birthday_date(local_now.year + 1, reminder["month"], reminder["day"])
            for kind, target in (("week", birthday - timedelta(days=7)), ("today", birthday)):
                if (target == local_now.date() and reminder["remind_at"] == local_now.strftime("%H:%M")
                        and not has_sent(reminder["id"], birthday.year, kind)):
                    try:
                        bot.send_message(reminder["chat_id"], tr(reminder["chat_id"], kind, name=html.escape(reminder["name"])), parse_mode="HTML")
                    except Exception:
                        continue
                    mark_sent(reminder["id"], birthday.year, kind)
        time.sleep(20)


if __name__ == "__main__":
    init_db()
    threading.Thread(target=scheduler, daemon=True, name="birthday-scheduler").start()
    bot.infinity_polling(skip_pending=True)
