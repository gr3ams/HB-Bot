"""HB-Bot 2.2.1: timezone-first setup and a persistent menu button."""

from __future__ import annotations

import calendar
import html
import logging
import os
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone

import telebot
from telebot import types

from database import (
    add_reminder, delete_reminder, ensure_user, get_reminders, get_user, has_sent,
    init_db, mark_sent, set_language, set_reminder_time, set_timezone, unsent_occurrences,
)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Set TELEGRAM_BOT_TOKEN before starting the bot.")
bot = telebot.TeleBot(TOKEN)
logger = logging.getLogger("hb_bot.scheduler")

TEXT = {
    "ru": {
        "welcome": "👋 Привет, <b>{name}</b>!\n\n🔔 Я <i><u>HB-BOT</u></i>! Я создан, чтобы напоминать вам о днях рождения ваших знакомых, близких и не только людей.\n\n⚙️ Чтобы начать, нажмите ⬇️ или отправьте /set.",
        "begin": "НАЧАТЬ ⚡️", "switch_ru": "Нажмите здесь для переключения на Русский язык", "home": "📌 Команды бота доступны в меню:", "add": "📆 Добавить событие", "list": "🗂️ Список событий", "settings": "⚙️ Настройки",
        "delete_menu": "❌ Удалить событие", "language": "🌐 Язык", "timezone": "🌏 Часовой пояс", "reminder_time": "⏰ Время напоминания", "info": "📎 Инфо", "choose_language": "Выберите язык:",
        "choose_timezone": "🌏 <b>Часовой пояс</b>\n\n{status}\n\nСверь часы на телефоне с вариантами ниже. Формат кнопки: смещение от UTC · местное время сейчас. Нажми подходящую строку.",
        "selected": "ТЕКУЩИЙ",
        "tz_current": "Сейчас выбран: <b>{offset} · {current_time}</b>.", "tz_default": "Пояс ещё не выбран. Пока используется <b>{offset} · {current_time}</b> (UTC по умолчанию).",
        "timezone_complete": "✅ <b>Часовой пояс сохранён: {offset}</b>.",
        "refresh": "🔄 Обновить время", "timezone_saved": "✅ Часовой пояс сохранён: <b>{offset}</b>.",
        "name": "✏️ Напишите название события или имя именинника:", "birthday": "📆 Напишите дату в формате <code>11 Сентября</code>.",
        "time_prompt": "⏰ Напишите время в <b>24-часовом формате</b>, например <code>00:01</code> или <code>19:30</code>. Уведомление придёт в этот момент в день события и за неделю до него. По умолчанию: <code>00:01</code>.",
        "bad_name": "Напишите название события текстом.", "bad_date": "Не удалось распознать дату. Пример: <code>11 Сентября</code>.", "bad_time": "Не удалось распознать время. Используйте 24-часовой формат, например <code>00:01</code>.",
        "added": "✅ Событие создано: <b>{name}</b>\n📅 {date}\n⏰ Время напоминания: {time}.", "empty": "Событий пока нет.",
        "list": "Ваши события:", "delete_list": "Выберите событие для удаления:", "deleted": "✅ Событие удалено.", "confirm_delete": "Удалить это событие?\n\n<b>{name}</b> · {date}", "delete_yes": "Удалить ❌", "delete_no": "Отмена",
        "time_saved": "✅ Время напоминания сохранено: <b>{time}</b>.", "current_time": "Текущее время напоминания: <b>{time}</b>.",
        "menu_button": "📋 Меню", "setup_intro": "🎉 <b>Настройка завершена!</b>\n\n📆 Добавляйте дни рождения и события — дата вводится в привычном для выбранного языка формате.\n\n🔔 Бот напомнит за неделю и в сам день. Время можно изменить в ⚙️ Настройках.\n\n🌐 Там же можно поменять язык и часовой пояс.\n\nГлавное меню открывается командой /menu или кнопкой внизу.",
        "cancel": "Отмена", "back": "‹ Назад", "help": "Откройте меню кнопкой ниже. Дата вводится как ДД-ММ, время — в вашем часовом поясе.",
        "week": "❗️🎉\nЧерез <b>неделю день</b> рождения у <b><u><i>{name}!</i></u></b>\n\nНе забудь купить подарок 🎁😼!", "today": "⏰🎉\n<b>Сегодня</b> день рождения у <b><u><i>{name}!</i></u></b>",
    },
    "en": {
        "welcome": "👋 Hi, <b>{name}</b>!\n\n🔔 I’m <i><u>HB-BOT</u></i>! I remind you about birthdays of friends, family, and more.\n\n⚙️ Press below to get started.",
        "begin": "START ⚡️", "switch_ru": "Нажмите здесь для переключения на Русский язык", "home": "📌 Choose a command:", "add": "📆 Add Birthday", "list": "🗂️ Event List", "settings": "⚙️ Settings",
        "delete_menu": "❌ Delete Event", "language": "🌐 Language", "timezone": "🌏 Set Time Zone", "reminder_time": "⏰ Reminder Time", "info": "📎 Info", "choose_language": "Choose a language:",
        "choose_timezone": "🌏 <b>Time zone</b>\n\n{status}\n\nCompare your phone clock with the options below. Each button shows the UTC offset and the current local time. Tap the matching time.",
        "selected": "CURRENT",
        "tz_current": "Currently selected: <b>{offset} · {current_time}</b>.", "tz_default": "No time zone selected yet. Using <b>{offset} · {current_time}</b> (UTC default).",
        "timezone_complete": "✅ <b>Time zone saved: {offset}</b>.",
        "refresh": "🔄 Refresh times", "timezone_saved": "✅ Time zone saved: <b>{offset}</b>.",
        "name": "✏️ What is the event name?", "birthday": "📆 Send the date as <code>September 11</code>.",
        "time_prompt": "⏰ Send the reminder time in <b>12-hour format</b>, for example <code>12:01AM</code> or <code>7:30PM</code>. This applies on the event day and one week before. Default: <code>12:01AM</code>.",
        "bad_name": "Please send the event name as text.", "bad_date": "Date format not recognized. Example: <code>September 11</code>.", "bad_time": "Time format not recognized. Use 12-hour format, such as <code>12:01AM</code>.",
        "added": "✅ Event created: <b>{name}</b>\n📅 {date}\n⏰ Reminder time: {time}.", "empty": "No events yet.",
        "list": "Your events:", "delete_list": "Choose an event to delete:", "deleted": "✅ Event deleted.", "confirm_delete": "Delete this event?\n\n<b>{name}</b> · {date}", "delete_yes": "Delete ❌", "delete_no": "Cancel",
        "time_saved": "✅ Reminder time saved: <b>{time}</b>.", "current_time": "Current reminder time: <b>{time}</b>.",
        "menu_button": "📋 Menu", "setup_intro": "🎉 <b>Setup is complete!</b>\n\n📆 Add birthdays and events using the date format for your language.\n\n🔔 The bot reminds you one week before and on the event day. Change the reminder time in ⚙️ Settings.\n\n🌐 You can also change your language and time zone there.\n\nOpen the main menu with /menu or the button below.",
        "cancel": "Cancel", "back": "‹ Back", "help": "Open the menu below. Dates use DD-MM and times use your time zone.",
        "week": "{name}’s birthday is in one week 🎁", "today": "Today is {name}’s birthday 🎉",
    },
}

# Last bot-authored screen per chat. Conversation prompts edit this same screen.
panels: dict[int, int] = {}


def language(chat_id: int) -> str:
    user = get_user(chat_id)
    return user["language"] if user else "en"


def tr(chat_id: int, key: str, **values: object) -> str:
    return TEXT[language(chat_id)].get(key, key).format(**values)


def render(chat_id: int, text: str, keyboard: types.InlineKeyboardMarkup | None = None,
           message_id: int | None = None, parse_mode: str | None = "HTML") -> types.Message:
    target_id = message_id or panels.get(chat_id)
    if target_id:
        try:
            result = bot.edit_message_text(text, chat_id, target_id, reply_markup=keyboard, parse_mode=parse_mode)
            if isinstance(result, types.Message):
                panels[chat_id] = result.message_id
                return result
            # A message that was not modified is already the requested screen.
            return bot.get_chat(chat_id)  # type: ignore[return-value]
        except telebot.apihelper.ApiTelegramException as error:
            if "message is not modified" in str(error).lower():
                return None  # type: ignore[return-value]
        except Exception:
            pass
    result = bot.send_message(chat_id, text, reply_markup=keyboard, parse_mode=parse_mode)
    panels[chat_id] = result.message_id
    return result


def back_keyboard(chat_id: int, callback: str = "home") -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "back"), callback_data=callback))
    return keyboard


def home_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "add"), callback_data="add"),
        types.InlineKeyboardButton(tr(chat_id, "delete_menu"), callback_data="delete_menu"),
        types.InlineKeyboardButton(tr(chat_id, "timezone"), callback_data="timezone"),
        types.InlineKeyboardButton(tr(chat_id, "list"), callback_data="list"),
        types.InlineKeyboardButton(tr(chat_id, "info"), callback_data="info"),
        types.InlineKeyboardButton(tr(chat_id, "settings"), callback_data="settings"),
    )
    return keyboard


def welcome_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "begin"), callback_data="begin"))
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "switch_ru"), callback_data="setup_lang:ru"))
    return keyboard


def settings_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "language"), callback_data="language"),
        types.InlineKeyboardButton(tr(chat_id, "timezone"), callback_data="timezone"),
        types.InlineKeyboardButton(tr(chat_id, "reminder_time"), callback_data="reminder_time"),
        types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="home"),
    )
    return keyboard


def show_list(chat_id: int) -> None:
    entries = get_reminders(chat_id)
    if not entries:
        render(chat_id, tr(chat_id, "empty"), home_keyboard(chat_id))
        return
    render(chat_id, tr(chat_id, "list") + "\n\n" + "\n".join(
        f"📌 {html.escape(item['name'])} — {event_date_label(chat_id, item['day'], item['month'])}"
        for item in entries
    ), back_keyboard(chat_id), parse_mode=None)


def show_delete_list(chat_id: int) -> None:
    entries = get_reminders(chat_id)
    if not entries:
        render(chat_id, tr(chat_id, "empty"), back_keyboard(chat_id))
        return
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    for item in entries:
        label = f"❌ {item['name']} · {event_date_label(chat_id, item['day'], item['month'])}"
        keyboard.add(types.InlineKeyboardButton(label[:60], callback_data=f"delete:{item['id']}"))
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="home"))
    render(chat_id, tr(chat_id, "delete_list"), keyboard)


def event_date_label(chat_id: int, day: int, month: int) -> str:
    english = "January February March April May June July August September October November December".split()
    russian = "Января Февраля Марта Апреля Мая Июня Июля Августа Сентября Октября Ноября Декабря".split()
    return f"{english[month - 1]} {day}" if language(chat_id) == "en" else f"{day} {russian[month - 1]}"


def timezone_keyboard(chat_id: int, setup: bool = False) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=3)
    now = datetime.now(timezone.utc)
    user = get_user(chat_id)
    selected_offset = user["utc_offset_minutes"] if user else 0
    is_set = bool(user and user.get("timezone_set"))
    selected_time = now.astimezone(timezone(timedelta(minutes=selected_offset))).strftime("%H:%M")
    selected_label = format_utc_offset(selected_offset)
    state_label = tr(chat_id, "selected") if is_set else ("ПО УМОЛЧАНИЮ" if language(chat_id) == "ru" else "DEFAULT")
    keyboard.add(types.InlineKeyboardButton(
        f"{'✅' if is_set else '⚠️'} {selected_label} · {selected_time}  ({state_label})",
        callback_data=f"{'setup_tz' if setup else 'tz'}:{selected_offset}",
    ))
    choices = []
    for offset in range(-12, 15):
        offset_minutes = offset * 60
        if offset_minutes == selected_offset:
            continue
        local = now.astimezone(timezone(timedelta(hours=offset)))
        label = f"{format_utc_offset(offset_minutes)} · {local:%H:%M}"
        choices.append(types.InlineKeyboardButton(label, callback_data=f"{'setup_tz' if setup else 'tz'}:{offset_minutes}"))
    keyboard.add(*choices)
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "refresh"), callback_data="setup_timezone" if setup else "timezone"))
    if not setup:
        keyboard.add(types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="settings"))
    return keyboard


def persistent_menu_keyboard(chat_id: int) -> types.ReplyKeyboardMarkup:
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True, one_time_keyboard=False)
    keyboard.add(types.KeyboardButton(tr(chat_id, "menu_button")))
    return keyboard


def finish_setup(chat_id: int, message_id: int) -> None:
    # Leave a clear confirmation in the setup panel, then introduce the bot
    # while installing the single persistent menu button.
    render(chat_id, tr(chat_id, "timezone_complete", offset=format_utc_offset((get_user(chat_id) or {}).get("utc_offset_minutes", 0))), None, message_id)
    sent = bot.send_message(chat_id, tr(chat_id, "setup_intro"), reply_markup=persistent_menu_keyboard(chat_id), parse_mode="HTML")
    panels[chat_id] = sent.message_id


def format_utc_offset(offset_minutes: int) -> str:
    sign = "+" if offset_minutes >= 0 else "-"
    hours, minutes = divmod(abs(offset_minutes), 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def timezone_prompt(chat_id: int) -> str:
    user = get_user(chat_id)
    offset = user["utc_offset_minutes"] if user else 0
    local_now = datetime.now(timezone.utc).astimezone(timezone(timedelta(minutes=offset)))
    key = "tz_current" if user and user.get("timezone_set") else "tz_default"
    status = tr(chat_id, key, offset=format_utc_offset(offset), current_time=local_now.strftime("%H:%M"))
    return tr(chat_id, "choose_timezone", status=status)


def start_add(chat_id: int, message_id: int | None = None) -> None:
    prompt = render(chat_id, tr(chat_id, "name"), back_keyboard(chat_id), message_id)
    bot.register_next_step_handler(prompt, receive_name)


def is_menu_request(message: types.Message) -> bool:
    return message.text == "/menu" or message.text == tr(message.chat.id, "menu_button")


def receive_name(message: types.Message) -> None:
    chat_id = message.chat.id
    if is_menu_request(message):
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id))
        return
    name = (message.text or "").strip()[:100]
    if not name or name.startswith("/"):
        prompt = render(chat_id, tr(chat_id, "bad_name"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_name)
        return
    prompt = render(chat_id, tr(chat_id, "birthday"), back_keyboard(chat_id))
    bot.register_next_step_handler(prompt, receive_date, name)


def receive_date(message: types.Message, name: str) -> None:
    chat_id = message.chat.id
    if is_menu_request(message):
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id))
        return
    parsed = parse_event_date(message.text or "", language(chat_id))
    if parsed is None:
        prompt = render(chat_id, tr(chat_id, "bad_date"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_date, name)
        return
    day, month = parsed
    add_reminder(chat_id, name, month, day)
    user = get_user(chat_id) or {"remind_at": "00:01"}
    render(chat_id, tr(chat_id, "added", name=html.escape(name), date=event_date_label(chat_id, day, month), time=format_reminder_time(user["remind_at"], language(chat_id))), home_keyboard(chat_id))


def parse_event_date(value: str, lang: str) -> tuple[int, int] | None:
    month_names_en = "january february march april may june july august september october november december".split()
    month_names_ru = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
    month_names_ru_nom = "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split()
    cleaned = value.strip().lower().replace("ё", "е").rstrip(".")
    if lang == "en":
        match = re.fullmatch(r"([a-z]+)\s+(\d{1,2})", cleaned)
        if not match:
            return None
        month_word, day_text = match.groups()
        months = month_names_en
    else:
        match = re.fullmatch(r"(\d{1,2})\s+([а-я]+)", cleaned)
        if not match:
            return None
        day_text, month_word = match.groups()
        months = month_names_ru
        if month_word in month_names_ru_nom:
            month_word = month_names_ru[month_names_ru_nom.index(month_word)]
    try:
        month = months.index(month_word) + 1
        day = int(day_text)
        date(2024, month, day)
        return day, month
    except (ValueError, IndexError):
        return None


def format_reminder_time(value: str, lang: str) -> str:
    hour, minute = map(int, value.split(":"))
    if lang == "ru":
        return f"{hour:02d}:{minute:02d}"
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d}{suffix}"


def parse_reminder_time(value: str, lang: str) -> str | None:
    if lang == "ru":
        match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", value)
        if not match:
            return None
        hour, minute = map(int, match.groups())
    else:
        match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*(AM|PM)\s*", value, re.IGNORECASE)
        if not match:
            return None
        hour, minute = int(match.group(1)), int(match.group(2))
        suffix = match.group(3).upper()
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if suffix == "PM" else 0)
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def receive_reminder_time(message: types.Message) -> None:
    chat_id = message.chat.id
    if is_menu_request(message):
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id))
        return
    lang = language(chat_id)
    parsed = parse_reminder_time(message.text or "", lang)
    if parsed is None:
        prompt = render(chat_id, tr(chat_id, "bad_time"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_reminder_time)
        return
    set_reminder_time(chat_id, parsed)
    render(chat_id, tr(chat_id, "time_saved", time=format_reminder_time(parsed, lang)), settings_keyboard(chat_id))


@bot.message_handler(commands=["start", "set", "menu", "settings", "add", "reminder", "list", "delete_reminder", "help"])
def commands(message: types.Message) -> None:
    chat_id = message.chat.id
    ensure_user(chat_id)
    command = (message.text or "").split()[0].split("@")[0].lower()
    if command == "/start":
        text = tr(chat_id, "welcome", name=html.escape(message.from_user.first_name or ""))
        # /start must produce a fresh visible message even if the previous
        # panel still exists on Telegram or its chat history was cleared.
        panels.pop(chat_id, None)
        first_screen = bot.send_message(chat_id, text, reply_markup=welcome_keyboard(chat_id), parse_mode="HTML")
        panels[chat_id] = first_screen.message_id
    elif command == "/set":
        render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id, setup=True))
    elif command == "/menu":
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id))
    elif command == "/settings":
        render(chat_id, tr(chat_id, "settings"), settings_keyboard(chat_id))
    elif command in ("/add", "/reminder"):
        start_add(chat_id)
    elif command == "/list":
        show_list(chat_id)
    elif command == "/delete_reminder":
        show_delete_list(chat_id)
    else:
        render(chat_id, tr(chat_id, "help"), home_keyboard(chat_id))


@bot.callback_query_handler(func=lambda call: True)
def callbacks(call: types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    data = call.data or ""
    bot.answer_callback_query(call.id)
    if data == "home":
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id), call.message.message_id)
    elif data == "begin":
        render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id, setup=True), call.message.message_id)
    elif data == "setup_timezone":
        render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id, setup=True), call.message.message_id)
    elif data == "info":
        if language(chat_id) == "ru":
            info = f"👋 Привет, <b>{html.escape(call.from_user.first_name or '')}!</b>\n\nЯ <i><u>HB-BOT</u></i>! Я создан, чтобы напоминать вам о днях рождения ваших знакомых, близких и не только людей 🎊.\n\n⏰ Я напомню о дне рождения за неделю и непосредственно в сам день.\n\nMade by greams 2023"
        else:
            info = "👋 <b>HB-BOT</b> reminds you about birthdays one week before and on the day 🎊"
        render(chat_id, info, back_keyboard(chat_id), call.message.message_id)
    elif data == "settings":
        render(chat_id, tr(chat_id, "settings"), settings_keyboard(chat_id), call.message.message_id)
    elif data == "language":
        keyboard = types.InlineKeyboardMarkup()
        keyboard.add(types.InlineKeyboardButton("Русский", callback_data="lang:ru"), types.InlineKeyboardButton("English", callback_data="lang:en"))
        keyboard.add(types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="settings"))
        render(chat_id, tr(chat_id, "choose_language"), keyboard, call.message.message_id)
    elif data.startswith("setup_lang:"):
        choice = data.split(":", 1)[1]
        if choice in TEXT:
            set_language(chat_id, choice)
            render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id, setup=True), call.message.message_id)
    elif data.startswith("lang:"):
        choice = data.split(":", 1)[1]
        if choice in TEXT:
            set_language(chat_id, choice)
            render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id), call.message.message_id)
    elif data == "timezone":
        render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id), call.message.message_id)
    elif data == "reminder_time":
        user = get_user(chat_id) or {"remind_at": "00:01"}
        prompt = tr(chat_id, "current_time", time=format_reminder_time(user["remind_at"], language(chat_id))) + "\n\n" + tr(chat_id, "time_prompt")
        sent = render(chat_id, prompt, back_keyboard(chat_id, "settings"), call.message.message_id)
        bot.register_next_step_handler(sent, receive_reminder_time)
    elif data.startswith("tz:"):
        try:
            offset = int(data.split(":", 1)[1])
            if not -840 <= offset <= 840 or offset % 60:
                raise ValueError
            set_timezone(chat_id, offset)
            sign = "+" if offset >= 0 else "−"
            label = f"UTC{sign}{abs(offset) // 60:02d}:00"
            render(chat_id, tr(chat_id, "timezone_complete", offset=label, menu=tr(chat_id, "home")), home_keyboard(chat_id), call.message.message_id)
        except ValueError:
            render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id), call.message.message_id)
    elif data.startswith("setup_tz:"):
        try:
            offset = int(data.split(":", 1)[1])
            if not -840 <= offset <= 840 or offset % 60:
                raise ValueError
            set_timezone(chat_id, offset)
            finish_setup(chat_id, call.message.message_id)
        except ValueError:
            render(chat_id, timezone_prompt(chat_id), timezone_keyboard(chat_id, setup=True), call.message.message_id)
    elif data == "add":
        start_add(chat_id, call.message.message_id)
    elif data == "list":
        show_list(chat_id)
    elif data == "delete_menu":
        show_delete_list(chat_id)
    elif data.startswith("delete:"):
        try:
            reminder_id = int(data.split(":", 1)[1])
            item = next(row for row in get_reminders(chat_id) if row["id"] == reminder_id)
            months = ("Января Февраля Марта Апреля Мая Июня Июля Августа Сентября Октября Ноября Декабря" if language(chat_id) == "ru" else "January February March April May June July August September October November December").split()
            date_label = f"{item['day']} {months[item['month'] - 1]}"
            keyboard = types.InlineKeyboardMarkup(row_width=2)
            keyboard.add(types.InlineKeyboardButton(tr(chat_id, "delete_yes"), callback_data=f"confirm:{reminder_id}"), types.InlineKeyboardButton(tr(chat_id, "delete_no"), callback_data="list"))
            render(chat_id, tr(chat_id, "confirm_delete", name=html.escape(item["name"]), date=date_label, time=item["remind_at"]), keyboard, call.message.message_id)
        except ValueError:
            show_list(chat_id)
        except StopIteration:
            show_list(chat_id)
    elif data.startswith("confirm:"):
        try:
            delete_reminder(chat_id, int(data.split(":", 1)[1]))
            render(chat_id, tr(chat_id, "deleted"), home_keyboard(chat_id), call.message.message_id)
        except ValueError:
            show_list(chat_id)


@bot.message_handler(func=lambda message: True, content_types=["text"])
def fallback(message: types.Message) -> None:
    ensure_user(message.chat.id)
    if is_menu_request(message):
        render(message.chat.id, tr(message.chat.id, "home"), home_keyboard(message.chat.id))
        return
    render(message.chat.id, tr(message.chat.id, "help"), home_keyboard(message.chat.id))


def birthday_date(year: int, month: int, day: int) -> date:
    if month == 2 and day == 29 and not calendar.isleap(year):
        return date(year, 3, 1)
    return date(year, month, day)


def scheduler() -> None:
    while True:
        try:
            now_utc = datetime.now(timezone.utc)
            for reminder in unsent_occurrences():
                try:
                    local_now = now_utc.astimezone(timezone(timedelta(minutes=reminder["utc_offset_minutes"])))
                    birthday = birthday_date(local_now.year, reminder["month"], reminder["day"])
                    if birthday < local_now.date():
                        birthday = birthday_date(local_now.year + 1, reminder["month"], reminder["day"])
                    for kind, target in (("week", birthday - timedelta(days=7)), ("today", birthday)):
                        # If a poll or database call was delayed, deliver later
                        # that same day instead of silently losing the reminder.
                        due = local_now.strftime("%H:%M") >= reminder["remind_at"]
                        if target == local_now.date() and due and not has_sent(reminder["id"], birthday.year, kind):
                            bot.send_message(reminder["chat_id"], tr(reminder["chat_id"], kind, name=html.escape(reminder["name"])), parse_mode="HTML")
                            mark_sent(reminder["id"], birthday.year, kind)
                except Exception:
                    logger.exception("Could not process one scheduled reminder")
        except Exception:
            logger.exception("Birthday scheduler cycle failed; it will retry")
        time.sleep(20)


if __name__ == "__main__":
    init_db()
    threading.Thread(target=scheduler, daemon=True, name="birthday-scheduler").start()
    bot.infinity_polling(skip_pending=True)
