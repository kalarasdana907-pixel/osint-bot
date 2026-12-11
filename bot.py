import telebot
import requests
import re
import csv
import phonenumbers
from phonenumbers import geocoder, carrier, timezone
from telebot import types
import os

# Токен берется из настроек сервера (Environment Variables)
TOKEN = os.environ.get('BOT_TOKEN', 'ТВОЙ_ТОКЕН')
bot = telebot.TeleBot(TOKEN)

def search_database(query):
    """Ищет совпадения в CSV-файле (слитой базе)"""
    try:
        with open('base.csv', 'r', encoding='utf-8') as f:
            for line in f:
                if query.lower() in line.lower():
                    parts = line.strip().split(';')
                    if len(parts) >= 5:
                        return (
                            f"🚨 **НАЙДЕНО В БАЗЕ (СЛИВ):**\n"
                            f"👤 ФИО: {parts[0]}\n"
                            f"📞 Тел: {parts[1]}\n"
                            f"📧 Почта: {parts[2]}\n"
                            f"🏠 Адрес: {parts[3]}\n"
                            f"🔑 Пароль: {parts[4]}"
                        )
    except FileNotFoundError:
        return None
    except Exception as e:
        return f"⚠️ Ошибка чтения базы: {e}"
    return None

def osint_phone(number):
    """Глубокий OSINT-анализ номера телефона"""
    try:
        # Очищаем номер от лишних символов
        clean_number = re.sub(r'[^\d+]', '', number)
        if not clean_number.startswith('+'):
            clean_number = '+' + clean_number

        parsed = phonenumbers.parse(clean_number)
        if not phonenumbers.is_valid_number(parsed):
            return ["❌ Неверный формат номера."]

        loc = geocoder.description_for_number(parsed, "ru")
        car = carrier.name_for_number(parsed, "ru")
        tz = timezone.time_zones_for_number(parsed)
        
        # Форматируем для ссылок
        int_format = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164).replace('+', '')
        
        report = [
            f"📞 **Номер:** {phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)}",
            f"🌍 **Регион:** {loc if loc else 'Неизвестно'}",
            f"📡 **Оператор:** {car if car else 'Неизвестно'}",
            f"🕒 **Часовой пояс:** {', '.join(tz)}",
            f"\n**🔗 Зацепки для поиска аккаунтов:**",
            f"✈️ [Telegram](https://t.me/{clean_number})",
            f"🟢 [WhatsApp](https://wa.me/{int_format})",
            f"🟣 [Viber](viber://chat?number=%2B{int_format})",
            f"🔍 [Truecaller](https://www.truecaller.com/search/ru/{int_format})",
            f"🔍 [GetContact](https://getcontact.com/ru/search/{int_format})",
            f"🔍 [Глаз Бога (аналог)](https://t.me/UniversalSearchBot) *(требует ручной проверки)*"
        ]
        return report
    except Exception as e:
        return [f"❌ Ошибка парсинга: {e}"]

def check_socials(username):
    """Поиск по никнейму"""
    sites = {
        "GitHub": f"https://github.com/{username}",
        "Instagram": f"https://instagram.com/{username}",
        "TikTok": f"https://tiktok.com/@{username}",
        "Twitter": f"https://twitter.com/{username}",
        "Telegram": f"https://t.me/{username}",
        "VK": f"https://vk.com/{username}",
        "Steam": f"https://steamcommunity.com/id/{username}"
    }
    found = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for name, url in sites.items():
        try:
            r = requests.get(url, headers=headers, timeout=3, allow_redirects=True)
            if r.status_code == 200:
                found.append(f"✅ **{name}:** {url}")
        except:
            pass
    return found if found else ["❌ Открытых аккаунтов не найдено."]

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(types.KeyboardButton("Начать поиск"))
    bot.send_message(message.chat.id, "Система готова. Отправь мне номер телефона (с +), почту или ник для поиска зацепок.", reply_markup=markup)

@bot.message_handler(func=lambda message: True)
def handle_query(message):
    query = message.text.strip()
    if query == "Начать поиск":
        bot.send_message(message.chat.id, "Введи зацепку:")
        return

    bot.send_message(message.chat.id, f"⏳ **Анализ:** `{query}`...", parse_mode='Markdown')
    report = []
    
    # 1. Проверка по локальной базе (слив)
    db_result = search_database(query)
    if db_result:
        report.append(db_result)
    else:
        report.append("✅ В локальной базе данных совпадений нет.")

    # 2. Определение типа зацепки
    if query.startswith('+') or (query.isdigit() and len(query) > 7):
        report.append("\n**📱 Анализ номера и ссылки:**\n" + "\n".join(osint_phone(query)))
    elif '@' in query and '.' in query:
        report.append(f"\n**📧 Почта:**\n🔍 [HaveIBeenPwned](https://haveibeenpwned.com/account/{query})")
    else:
        report.append("\n**👤 Соцсети:**\n" + "\n".join(check_socials(query)))

    # 3. Общий поиск
    q = requests.utils.quote(query)
    report.append(f"\n**🌐 Поисковики:** [Yandex](https://yandex.ru/search/?text={q}) | [Google](https://www.google.com/search?q={q})")
    
    final_text = "\n\n".join(report)
    
    try:
        bot.send_message(message.chat.id, final_text, parse_mode='Markdown', disable_web_page_preview=True)
    except:
        bot.send_message(message.chat.id, final_text, disable_web_page_preview=True)

print("[T] Бот-OSINT запущен на сервере...")
bot.infinity_polling(timeout=20, long_polling_timeout=15)
