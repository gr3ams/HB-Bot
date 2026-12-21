"""HB-Bot 2.1: compact, message-editing Telegram interface."""

from __future__ import annotations

import calendar
import html
import os
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone

import telebot
from telebot import types

from database import (
    add_reminder, delete_reminder, get_reminders, get_user, has_sent,
    init_db, mark_sent, set_language, set_timezone, unsent_occurrences,
)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Set TELEGRAM_BOT_TOKEN before starting the bot.")
bot = telebot.TeleBot(TOKEN)

TEXT = {
    "ru": {
        "welcome": "👋 Привет, <b>{name}</b>!\n\n🔔 Я <i><u>HB-BOT</u></i>! Я создан, чтобы напоминать вам о днях рождения ваших знакомых, близких и не только людей.\n\n⚙️ Чтобы начать, нажмите ⬇️ или отправьте /set.",
        "begin": "НАЧАТЬ ⚡️", "home": "📌 Команды бота, теперь доступны в меню:", "add": "📆 Добавить День Рождения", "list": "🗂️ Список ДР", "settings": "⚙️ Настройки",
        "delete_menu": "❌ Удалить День Рождения", "language": "🌐 Язык", "timezone": "🌏 Установка Часового Пояса", "info": "📎 Инфо", "choose_language": "Выберите язык:",
        "choose_timezone": "🌏 Сначала уточним, в каком ты живёшь часовом поясе.\n\n<b>🕓 Выбери вариант, где указано такое же время, как у тебя сейчас:</b>",
        "timezone_complete": "✅ <b>Настройка завершена!</b>\n\n🌏 Установлен часовой пояс: <b><i>{offset}</i></b>!\n\n{menu}",
        "refresh": "🔄 Обновить время", "timezone_saved": "✅ Часовой пояс сохранён: <b>{offset}</b>.",
        "name": "✏️ Напишите, у кого будет день рождения:", "birthday": "📆 Введите <b>дату</b> дня рождения\n\n🕓 И <b>время</b>, когда вы хотите получать напоминание:\n\n<i>Пример:</i> <b><u>10-Сентября 09:30</u></b>\n\n❌<s><b>9:30</b></s> ✅<u><b>09:30</b></u>",
        "bad_name": "Напишите имя текстом, пожалуйста.", "bad_date": "Формат не распознан. Пример: <code>10-09 09:30</code>.",
        "added": "✅ <b>Успешно создана запись для:</b>\n<u>{name}</u>!\n\n🕓 <b>Уведомление будет приходить каждый год:</b>\n<u>{date}</u>, в <u>{time}</u>.", "empty": "❌ <b>У вас ещё нет добавленных дней рождения!</b>\n\nЧтобы добавить запись, нажмите 📆 ниже.",
        "list": "✅ <b>Вот список всех ваших добавленных записей:</b>", "deleted": "✅ <b>Запись была успешно удалена</b>", "confirm_delete": "📌 Вы выбрали эту запись:\n\n<b>У кого:</b> <i><u>{name}</u></i>\n<b>Когда:</b> <i><u>{date}</u></i>\n<b>Время напоминания:</b> <i><u>{time}</u></i>\n\n❗️Подтверждаете удаление?", "delete_yes": "Удалить запись ❌", "delete_no": "Оставить",
        "cancel": "Отмена", "back": "‹ Назад", "help": "Откройте меню кнопкой ниже. Дата вводится как ДД-ММ, время — в вашем часовом поясе.",
        "week": "❗️🎉\nЧерез <b>неделю день</b> рождения у <b><u><i>{name}!</i></u></b>\n\nНе забудь купить подарок 🎁😼!", "today": "⏰🎉\n<b>Сегодня</b> день рождения у <b><u><i>{name}!</i></u></b>",
    },
    "en": {
        "welcome": "👋 Hi, <b>{name}</b>!\n\n🔔 I’m <i><u>HB-BOT</u></i>! I remind you about birthdays of friends, family, and more.\n\n⚙️ Press below to get started.",
        "begin": "START ⚡️", "home": "📌 Choose a command:", "add": "📆 Add Birthday", "list": "🗂️ Birthday List", "settings": "⚙️ Settings",
        "delete_menu": "❌ Delete Birthday", "language": "🌐 Language", "timezone": "🌏 Set Time Zone", "info": "📎 Info", "choose_language": "Choose a language:",
        "choose_timezone": "🌏 Let’s set your time zone.\n\n<b>🕓 Choose the option that shows the same time as your clock right now:</b>",
        "timezone_complete": "✅ <b>Setup complete!</b>\n\n🌏 Time zone set to <b><i>{offset}</i></b>.\n\n{menu}",
        "refresh": "🔄 Refresh times", "timezone_saved": "✅ Time zone saved: <b>{offset}</b>.",
        "name": "✏️ Who is celebrating a birthday?", "birthday": "📆 Send the birthday date\n\n🕓 And the time for the reminder:\n\n<i>Example:</i> <b><u>10-September 09:30</u></b>",
        "bad_name": "Please send the name as text.", "bad_date": "I couldn’t read that. Example: <code>10-09 09:30</code>.",
        "added": "✅ <b>Birthday reminder created for:</b>\n<u>{name}</u>!\n\n🕓 <b>Every year:</b>\n<u>{date}</u> at <u>{time}</u>.", "empty": "❌ <b>You don’t have any birthdays yet.</b>\n\nPress 📆 below to add one.",
        "list": "✅ <b>Here are your saved birthdays:</b>", "deleted": "✅ <b>Reminder deleted</b>", "confirm_delete": "📌 Selected birthday:\n\n<b>Who:</b> <i><u>{name}</u></i>\n<b>Date:</b> <i><u>{date}</u></i>\n<b>Reminder time:</b> <i><u>{time}</u></i>\n\n❗️Confirm deletion?", "delete_yes": "Delete ❌", "delete_no": "Keep it",
        "cancel": "Cancel", "back": "‹ Back", "help": "Open the menu below. Dates use DD-MM and times use your time zone.",
        "week": "{name}’s birthday is in one week 🎁", "today": "Today is {name}’s birthday 🎉",
    },
}

# Last bot-authored screen per chat. Conversation prompts edit this same screen.
panels: dict[int, int] = {}


def language(chat_id: int) -> str:
    user = get_user(chat_id)
    return user["language"] if user else "ru"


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
        types.InlineKeyboardButton(tr(chat_id, "delete_menu"), callback_data="list"),
        types.InlineKeyboardButton(tr(chat_id, "timezone"), callback_data="timezone"),
        types.InlineKeyboardButton(tr(chat_id, "list"), callback_data="list"),
        types.InlineKeyboardButton(tr(chat_id, "info"), callback_data="info"),
        types.InlineKeyboardButton(tr(chat_id, "settings"), callback_data="settings"),
    )
    return keyboard


def welcome_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "begin"), callback_data="begin"))
    return keyboard


def settings_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "language"), callback_data="language"),
        types.InlineKeyboardButton(tr(chat_id, "timezone"), callback_data="timezone"),
        types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="home"),
    )
    return keyboard


def show_list(chat_id: int) -> None:
    entries = get_reminders(chat_id)
    if not entries:
        render(chat_id, tr(chat_id, "empty"), home_keyboard(chat_id))
        return
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    month_names = ("Января Февраля Марта Апреля Мая Июня Июля Августа Сентября Октября Ноября Декабря" if language(chat_id) == "ru" else "January February March April May June July August September October November December").split()
    for index, item in enumerate(entries, 1):
        date_label = f"{item['day']} {month_names[item['month'] - 1]}"
        keyboard.add(types.InlineKeyboardButton(f"📌 {index} · {date_label} · {item['name']}"[:60], callback_data=f"delete:{item['id']}"))
    keyboard.add(types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="home"))
    render(chat_id, tr(chat_id, "list") + "\n\n" + "\n\n".join(
        f"📌{index} -\n<b>У кого:</b> <i><u>{html.escape(item['name'])}</u></i>\n<b>Когда:</b> <i><u>{item['day']} {month_names[item['month'] - 1]}</u></i>\n<b>Время напоминания:</b> <i><u>{item['remind_at']}</u></i>"
        for index, item in enumerate(entries, 1)
    ), keyboard)


def timezone_keyboard(chat_id: int) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=3)
    now = datetime.now(timezone.utc)
    choices = []
    for offset in range(-12, 15):
        local = now.astimezone(timezone(timedelta(hours=offset)))
        sign = "+" if offset >= 0 else "−"
        label = f"UTC{sign}{abs(offset):02d} · {local:%H:%M}"
        choices.append(types.InlineKeyboardButton(label, callback_data=f"tz:{offset * 60}"))
    keyboard.add(*choices)
    keyboard.add(
        types.InlineKeyboardButton(tr(chat_id, "refresh"), callback_data="timezone"),
        types.InlineKeyboardButton(tr(chat_id, "back"), callback_data="settings"),
    )
    return keyboard


def start_add(chat_id: int, message_id: int | None = None) -> None:
    prompt = render(chat_id, tr(chat_id, "name"), back_keyboard(chat_id), message_id)
    bot.register_next_step_handler(prompt, receive_name)


def receive_name(message: types.Message) -> None:
    chat_id = message.chat.id
    name = (message.text or "").strip()[:100]
    if not name or name.startswith("/"):
        prompt = render(chat_id, tr(chat_id, "bad_name"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_name)
        return
    prompt = render(chat_id, tr(chat_id, "birthday"), back_keyboard(chat_id))
    bot.register_next_step_handler(prompt, receive_date, name)


def receive_date(message: types.Message, name: str) -> None:
    chat_id = message.chat.id
    match = re.fullmatch(r"\s*(\d{1,2})[-.](\d{1,2})\s+(\d{1,2}):(\d{2})\s*", message.text or "")
    if not match:
        prompt = render(chat_id, tr(chat_id, "bad_date"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_date, name)
        return
    day, month, hour, minute = map(int, match.groups())
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        prompt = render(chat_id, tr(chat_id, "bad_date"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_date, name)
        return
    try:
        date(2024, month, day)
    except ValueError:
        prompt = render(chat_id, tr(chat_id, "bad_date"), back_keyboard(chat_id))
        bot.register_next_step_handler(prompt, receive_date, name)
        return
    add_reminder(chat_id, name, month, day, f"{hour:02d}:{minute:02d}")
    render(chat_id, tr(chat_id, "added", name=html.escape(name), date=f"{day:02d}-{month:02d}", time=f"{hour:02d}:{minute:02d}"), home_keyboard(chat_id))


@bot.message_handler(commands=["start", "set", "settings", "add", "reminder", "list", "delete_reminder", "help"])
def commands(message: types.Message) -> None:
    chat_id = message.chat.id
    command = (message.text or "").split()[0].split("@")[0].lower()
    if command == "/start":
        text = tr(chat_id, "welcome", name=html.escape(message.from_user.first_name or ""))
        render(chat_id, text, welcome_keyboard(chat_id))
    elif command == "/set":
        render(chat_id, tr(chat_id, "choose_timezone"), timezone_keyboard(chat_id))
    elif command == "/settings":
        render(chat_id, tr(chat_id, "settings"), settings_keyboard(chat_id))
    elif command in ("/add", "/reminder"):
        start_add(chat_id)
    elif command in ("/list", "/delete_reminder"):
        show_list(chat_id)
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
        render(chat_id, tr(chat_id, "home"), home_keyboard(chat_id), call.message.message_id)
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
    elif data.startswith("lang:"):
        choice = data.split(":", 1)[1]
        if choice in TEXT:
            set_language(chat_id, choice)
            render(chat_id, tr(chat_id, "settings"), settings_keyboard(chat_id), call.message.message_id)
    elif data == "timezone":
        render(chat_id, tr(chat_id, "choose_timezone"), timezone_keyboard(chat_id), call.message.message_id)
    elif data.startswith("tz:"):
        try:
            offset = int(data.split(":", 1)[1])
            if not -720 <= offset <= 840 or offset % 60:
                raise ValueError
            set_timezone(chat_id, offset)
            sign = "+" if offset >= 0 else "−"
            label = f"UTC{sign}{abs(offset) // 60:02d}:00"
            render(chat_id, tr(chat_id, "timezone_complete", offset=label, menu=tr(chat_id, "home")), home_keyboard(chat_id), call.message.message_id)
        except ValueError:
            render(chat_id, tr(chat_id, "choose_timezone"), timezone_keyboard(chat_id), call.message.message_id)
    elif data == "add":
        start_add(chat_id, call.message.message_id)
    elif data == "list":
        show_list(chat_id)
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
    render(message.chat.id, tr(message.chat.id, "help"), home_keyboard(message.chat.id))


def birthday_date(year: int, month: int, day: int) -> date:
    if month == 2 and day == 29 and not calendar.isleap(year):
        return date(year, 3, 1)
    return date(year, month, day)


def scheduler() -> None:
    while True:
        now_utc = datetime.now(timezone.utc)
        for reminder in unsent_occurrences():
            local_now = now_utc.astimezone(timezone(timedelta(minutes=reminder["utc_offset_minutes"])))
            birthday = birthday_date(local_now.year, reminder["month"], reminder["day"])
            if birthday < local_now.date():
                birthday = birthday_date(local_now.year + 1, reminder["month"], reminder["day"])
            for kind, target in (("week", birthday - timedelta(days=7)), ("today", birthday)):
                if target == local_now.date() and reminder["remind_at"] == local_now.strftime("%H:%M") and not has_sent(reminder["id"], birthday.year, kind):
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
