from collections import defaultdict
import threading
import schedule
import time
import telebot
import os
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from telebot import types
from datetime import datetime, timedelta, timezone
from googleapiclient.discovery import build
from quickstart import SCOPES

load_dotenv()

TOKEN = os.getenv('TOKEN')
bot = telebot.TeleBot(TOKEN)

kz = timezone(timedelta(hours=6))
reminders = {}
groups = {}

def get_sch(start_dt, end_dt, mode='day'):
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    service = build('calendar', 'v3', credentials=creds)

    today = datetime.today()
    start_week = today - timedelta(days=today.weekday())
    end_week = start_week + timedelta(days=6,hours=23,minutes=59)

    sch_results = service.events().list(
        calendarId='primary',
        timeMin=start_dt.isoformat() + 'Z',
        timeMax=end_dt.isoformat() + 'Z',
        singleEvents=True,
        orderBy='startTime'
    ).execute()

    schedule = sch_results.get('items', [])

    if not schedule:
        return 'Пар нет'

    days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    week_sch = defaultdict(list)

    for s in schedule:

        start = s['start'].get('dateTime', s['start'].get('date'))
        end = s['end'].get('dateTime', s['end'].get('date'))

        start_dt_obj = datetime.fromisoformat(start.replace('Z','+00:00')).astimezone(kz)
        end_dt_obj = datetime.fromisoformat(end.replace('Z', '+00:00')).astimezone(kz)
        day = days[start_dt_obj.weekday()]

        time_str = f'{start_dt_obj.strftime("%H:%M")} - {end_dt_obj.strftime("%H:%M")}'
        summary = s.get('summary','Нет названия')
        location = s.get('location','Неизвестно')

        week_sch[day].append(f' |{time_str}\n |{summary}\n | {location}')

    if mode == 'week':
        text = ''
        for d in days:
            text += f'\n{d}\n\n'
            if week_sch[d]:
                text += '\n\n'.join(week_sch[d]) + '\n\n'
            else:
                text += 'Нет пар\n\n'
        return text.strip()
    else:
        for d in week_sch.values():
            return '\n\n'.join(d) if d else 'Пар нет'

def send_reminders():
    def send():
        now = datetime.now().strftime('%H:%M')
        for chat_id,t in reminders.items():
            if now == t:
                start = datetime.now()
                end = start + timedelta(days=1)
                les =get_sch(start, end)
                bot.send_message(chat_id, f'Не забудь про пары!\n\n{les}')

    schedule.every(1).minutes.do(send)
    while True:
        schedule.run_pending()
        time.sleep(1)

threading.Thread(target=send_reminders,daemon=True).start()


@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.send_message(message.chat.id,'Привет,этот бот покажет тебе расписание и поможет не опоздать ❤️')

@bot.message_handler(commands=['help'])
def send_help(message):
    bot.send_message(message.chat.id,'/start - Запуск бота\n'
                     '/schedule - покажет тебе расписание на сегодня\n'
                     '/tomorrow - покажет тебе расписание на завтра\n'
                     '/week - покажет расписание на всю неделю\n'
                     '/links - Полезные ссылки\n'
                     '/reminder - настрой время напоминаний\n'
                     '/today - Покажет расписание для определенного дня',
                     parse_mode='Markdown')

@bot.message_handler(commands=['schedule'])
def show_schedule(message):
    now = datetime.now()

    start_dt = datetime.combine(now.date(), datetime.min.time())
    end_dt = datetime.combine(now.date(), datetime.max.time())
    les = get_sch(start_dt, end_dt)
    bot.send_message(message.chat.id, f'Пары на сегодня:\n' + les)

@bot.message_handler(commands=['tomorrow'])
def show_tomorrow(message):
    tomorrow = datetime.now() + timedelta(days=1)

    start_dt = datetime.combine(tomorrow.date(), datetime.min.time())
    end = datetime.combine(tomorrow.date(), datetime.max.time())
    les = get_sch(start_dt, end)
    bot.send_message(message.chat.id,f'Пары на завтра:\n' + les)

@bot.message_handler(commands=['week'])
def show_week(message):
    today = datetime.now()
    start_week = today - timedelta(days=today.weekday())
    end_week = start_week + timedelta(days=6,hours=23,minutes=59)
    les = get_sch(start_week, end_week, mode='week')
    bot.send_message(message.chat.id,f'Расписание на неделю:\n' + les)

@bot.message_handler(commands=['reminder'])
def reminder(message):
    bot.send_message(message.chat.id,'Введи время напоминания в формате ЧЧ:ММ(например 15:00)')
    bot.register_next_step_handler(message, save_reminders)

def save_reminders(message):
    try:
        reminder_time = message.text
        datetime.strptime(reminder_time, '%H:%M')
        reminders[message.chat.id] = reminder_time
        bot.send_message(message.chat.id,f'Напоминание установлено на: {reminder_time}')
    except ValueError:
        bot.send_message(message.chat.id,'Неверный формат, попробуй снова через /reminder')

@bot.message_handler(commands=['links'])
def show_links(message):
    keyboard = types.ReplyKeyboardMarkup()
    btn1 = types.KeyboardButton('Сайт колледжа')
    btn2 = types.KeyboardButton('Платформа для загрузки заданий')
    btn3 = types.KeyboardButton('Сайт для просмотра оценок')
    btn4 = types.KeyboardButton('Образовательные платформы')

    keyboard.add(btn1, btn2, btn3, btn4)

    bot.send_message(message.chat.id,'Выбери полезную ссылку: ', reply_markup=keyboard)
    bot.register_next_step_handler(message, send_links)

def send_links(message):
    links = ['Сайт колледжа','Платформа для загрузки заданий','Сайт для просмотра оценок','Образовательные платформы']

    select_link = message.text

    if select_link not in links:
        bot.send_message(message.chat.id,'Такой кнопки нет, попробуй снова через /links')
        return

    if select_link == links[0]:
        bot.send_message(message.chat.id,'Сайт колледжа:\n'
                                         'https://ccu.edu.kz/')
    elif select_link == links[1]:
        bot.send_message(message.chat.id,'Платформа для загрузки заданий:\n'
                                         'http://caspianlms.pythonanywhere.com/')
    elif select_link == links[2]:
        bot.send_message(message.chat.id,'Сайт для просмотра оценок:\n'
                                         'https://college.smartnation.kz/ru/tko/login')
    elif select_link == links[3]:
        bot.send_message(message.chat.id,'Образовательные платформы:\n'
                                         'https://stepik.org\n'
                                         'https://www.lektorium.tv/\n'
                                         'https://www.coursera.org/\n'
                                         'https://timeweb.com/go?url=https%3A%2F%2Fwww.duolingo.com%2F&hash=3231764d5a790664c72d6d25da21a316ab2d7404',
                         reply_markup=types.ReplyKeyboardRemove())


@bot.message_handler(commands=['today'])
def today(message):
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton('Понедельник')
    btn2 = types.KeyboardButton('Вторник')
    btn3 = types.KeyboardButton('Среда')
    btn4 = types.KeyboardButton('Четверг')
    btn5 = types.KeyboardButton('Пятница')
    btn6 = types.KeyboardButton('Суббота')
    keyboard.add(btn1, btn2, btn3, btn4, btn5, btn6)
    bot.send_message(message.chat.id, 'Выбери день недели', reply_markup=keyboard)
    bot.register_next_step_handler(message, all_sch)

def all_sch(message):
    days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    select_day = message.text

    if select_day not in days:
        bot.send_message(message.chat.id,'Такого дня нет, выбери день из списка')
        return

    today = datetime.now()
    start_week = today - timedelta(days=today.weekday())
    target_date = start_week + timedelta(days=days.index(select_day))

    start_dt = datetime.combine(target_date.date(), datetime.min.time())
    end_dt = datetime.combine(target_date.date(), datetime.max.time())

    sch_text = get_sch(start_dt, end_dt)

    if not sch_text:
        sch_text = 'Пар нет'

    bot.send_message(message.chat.id, f'Расписание на {select_day}:\n' + sch_text, reply_markup=types.ReplyKeyboardRemove())

bot.polling(none_stop=True)