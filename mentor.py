import os
import asyncio
import requests
from datetime import datetime, timezone
from telethon import TelegramClient
from telethon.sessions import StringSession
from google import genai

# --- НАСТРОЙКИ (берутся из переменных окружения / GitHub Secrets) ---
API_ID = int(os.environ["TG_API_ID"])
API_HASH = os.environ["TG_API_HASH"]
SESSION_STRING = os.environ["TG_SESSION_STRING"]

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TG_BOT_TOKEN"]      # Токен твоего бота, который пишет в личку
MY_CHAT_ID = os.environ["TG_MY_CHAT_ID"]    # Твой личный chat_id в Telegram

CHANNEL_USERNAME = "qofpath"
POSTS_LIMIT = 15  # Сколько последних постов анализировать

# --- СБОР ДАННЫХ ИЗ КАНАЛА ---
async def fetch_channel_posts():
    posts_data = []
    async with TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH) as client:
        async for message in client.iter_messages(CHANNEL_USERNAME, limit=POSTS_LIMIT):
            # Пропускаем чисто сервисные сообщения без текста и медиа
            if not message.text and not message.media:
                continue

            text = (message.text or "[Пост с картинкой/медиа без текста]").strip()
            # Слегка обрезаем слишком длинные посты, чтобы не перегружать контекст
            if len(text) > 1200:
                text = text[:1200] + "..."

            date_str = message.date.strftime("%Y-%m-%d %H:%M") if message.date else "неизвестно"
            views = message.views or 0
            forwards = message.forwards or 0
            comments = message.replies.replies if message.replies else 0

            # Собираем реакции с разбивкой по эмодзи
            reactions_list = []
            if message.reactions and message.reactions.results:
                for r in message.reactions.results:
                    emoji = getattr(r.reaction, "emoticon", "custom")
                    reactions_list.append(f"{emoji}: {r.count}")
            reactions_str = ", ".join(reactions_list) if reactions_list else "нет реакций"

            posts_data.append(
                f"Дата: {date_str}\n"
                f"Просмотры: {views} | Репосты: {forwards} | Комментарии: {comments}\n"
                f"Реакции: {reactions_str}\n"
                f"Текст:\n{text}\n"
                f"{'-' * 40}"
            )

    return "\n\n".join(posts_data)

# --- АНАЛИЗ С ПОМОЩЬЮ GEMINI ---
def ask_mentor(posts_summary):
    client = genai.Client(api_key=GEMINI_API_KEY)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    prompt = f"""
Сегодня {today}. Ты — бережный, внимательный и трезвый ментор телеграм-канала @qofpath.
О канале: автор Елена (Лета) пишет о народных куклах-мотанках, колоде метафорических карт МАК37, книге «37 граней смысла», сгулот, праздниках и житейских смыслах. Есть свой ИИ-бот @Mac37_bot и профиль в Pinterest.

Вот последние {POSTS_LIMIT} постов из канала с реальными цифрами (просмотры, репосты, реакции, комментарии):

{posts_summary}

Твоя задача — написать автору короткое, живое и предметное письмо в личку.

Правила тона и стиля:
1. Пиши по-человечески, тепло, но без лести, пафоса и инфобизнесового давления. Никаких «ты молодец, давай рвать охваты».
2. Чередуй короткие и длинные предложения. Пиши просто, без канцелярита и таблиц.
3. Обязательно проставляй букву «ё», где она нужна.
4. Не используй слова: психологическое зеркало, эпистемический, состояние джокера, хаос мыслей, когнитивная система, тупик, фатализм, замкнутый круг, автопилот, психология, тревожный хаос.
5. Укладывайся в 1500–2000 символов, чтобы письмо было легко прочитать с телефона.

Структура разбора:
— **Что реально сработало.** Назови 1–2 конкретных поста, где лучше всего откликнулись репостами, реакциями или просмотрами. Коротко объясни почему.
— **Где тишина или перекос.** Аккуратно отметь, если какие-то темы собрали просмотры без реакций или если подряд вышло слишком много тяжёлых/однотипных постов.
— **Один спокойный шаг на неделю.** Предложи ровно одно конкретное и посильное действие (на 10–15 минут), которое поможет каналу расти: например, перенести сильный абзац в Pinterest, дать лёгкое продолжение успешной теме или мягко связать свежий пост с @Mac37_bot.
"""

    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    ]

    last_error = None
    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return response.text
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"Не удалось получить ответ от Gemini: {last_error}")

# --- ОТПРАВКА В ЛИЧКУ TELEGRAM ---
def send_to_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    # Режем на куски, если вдруг ответ длиннее лимита Telegram
    for i in range(0, len(text), 4000):
        chunk = text[i:i + 4000]
        payload = {
            "chat_id": MY_CHAT_ID,
            "text": chunk,
        }
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()

async def main():
    print("Собираю посты из @qofpath...")
    posts_summary = await fetch_channel_posts()
    if not posts_summary:
        print("Посты не найдены.")
        return

    print("Отправляю ментору на разбор...")
    mentor_reply = ask_mentor(posts_summary)

    print("Отправляю письмо в Telegram...")
    send_to_telegram(mentor_reply)
    print("Готово!")

if __name__ == "__main__":
    asyncio.run(main())
