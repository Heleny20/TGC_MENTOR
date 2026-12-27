import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from google import genai

# --- НАСТРОЙКИ (нужны только 3 секрета!) ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TG_BOT_TOKEN"]
MY_CHAT_ID = os.environ["TG_MY_CHAT_ID"]

CHANNEL_URL = "https://t.me/s/qofpath"
POSTS_LIMIT = 15  # Сколько последних постов анализировать


# --- СБОР ДАННЫХ С ПУБЛИЧНОЙ СТРАНИЦЫ КАНАЛА ---
def fetch_channel_posts():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    resp = requests.get(CHANNEL_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    wraps = soup.find_all("div", class_="tgme_widget_message_wrap")

    # Берём последние POSTS_LIMIT сообщений с конца страницы
    recent_wraps = wraps[-POSTS_LIMIT:]
    posts_data = []

    for wrap in recent_wraps:
        # Текст поста
        text_div = wrap.find("div", class_="tgme_widget_message_text")
        if text_div:
            text = text_div.get_text(separator="\n").strip()
        else:
            text = "[Пост с картинкой или медиа без текста]"

        if len(text) > 1200:
            text = text[:1200] + "..."

        # Дата
        time_tag = wrap.find("time", class_="time")
        date_str = time_tag["datetime"][:16].replace("T", " ") if time_tag and time_tag.has_attr("datetime") else "неизвестно"

        # Просмотры
        views_span = wrap.find("span", class_="tgme_widget_message_views")
        views = views_span.get_text(strip=True) if views_span else "0"

        # Реакции
        reactions_list = []
        for r_span in wrap.find_all("span", class_="tgme_reaction"):
            r_text = r_span.get_text(" ", strip=True)
            if r_text:
                reactions_list.append(r_text)
        reactions_str = ", ".join(reactions_list) if reactions_list else "нет реакций"

        posts_data.append(
            f"Дата: {date_str}\n"
            f"Просмотры: {views}\n"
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
Сегодня {today}. Ты — аналитический ментор телеграм-канала @qofpath.
О канале: автор Елена (Лета) пишет о народных куклах-мотанках, колоде метафорических карт МАК37, книге «37 граней смысла», сгулот, праздниках и житейских смыслах. Есть свой ИИ-бот @Mac37_bot и профиль в Pinterest (@leta_q).

Вот последние {POSTS_LIMIT} постов из канала с датами, просмотрами и реакциями:

{posts_summary}

Твоя задача — дать сухой, содержательный и предметный разбор по делу.

Правила стиля и подачи:
1. Никакой лирики, общих комплиментов, вступлений про «уютное пространство» и финальных пожеланий «береги себя и побольше света». Начинай сразу с фактов.
2. Обязательно указывай точные даты постов (в формате ДД.ММ) и реальные цифры (просмотры и количество реакций) для каждого упоминаемого поста.
3. Чередуй короткие и длинные предложения. Пиши ясно, без канцелярита и без таблиц.
4. Обязательно проставляй букву «ё», где она нужна.
5. Не используй слова: психологическое зеркало, эпистемический, состояние джокера, хаос мыслей, когнитивная система, тупик, фатализм, замкнутый круг, автопилот, психология, тревожный хаос.
6. Объём — до 1200–1500 символов. Лаконично и плотно.
7. Не делай выводы о проседании по постам, которым меньше 48 часов (просто отмечай, что они ещё свежие).
8. Не используй звёздочки ** для жирного шрифта — пиши обычным текстом, без markdown-разметки.

Строгая структура ответа:
— **Точки роста.** 2–3 конкретных поста с точными датами, просмотрами и реакциями, которые сработали лучше среднего по выборке. По 1–2 предложения на каждый: что именно зацепило (тема, подача, формат) и почему.
— **Проседания и перекосы.** Конкретные посты (с датами и цифрами), где были просмотры без реакций или явный спад охвата. Что могло сработать против текста (частота публикаций, тяжёлая тема, нехватка входа или перегруз ссылками).
— **План на неделю (1 шаг).** Одно конкретное, измеримое действие с опорой на уже написанный пост (укажи дату поста и что именно с ним сделать: перенести в Pinterest, вынести в @Mac37_bot или дописать продолжение).
"""


    models_to_try = [
      "gemini-3.6-flash",       # основная
    "gemini-3.5-flash-lite",  # запасная 1 (быстрая, редко ловит 503)
    "gemini-3.1-flash-lite",  # запасная 2
    "gemini-3.8-flash",       # запасная 3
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
    for i in range(0, len(text), 4000):
        chunk = text[i:i + 4000]
        payload = {
            "chat_id": MY_CHAT_ID,
            "text": chunk,
        }
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()


def main():
    print("Собираю посты с t.me/s/qofpath...")
    posts_summary = fetch_channel_posts()
    if not posts_summary:
        print("Посты не найдены.")
        return

    print("Отправляю ментору на разбор...")
    mentor_reply = ask_mentor(posts_summary)

    print("Отправляю письмо в Telegram...")
    send_to_telegram(mentor_reply)
    print("Готово!")


if __name__ == "__main__":
    main()
