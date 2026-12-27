import os
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from google import genai

# --- НАСТРОЙКИ ---
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TG_BOT_TOKEN"]
MY_CHAT_ID = os.environ["TG_MY_CHAT_ID"]

CHANNEL_URL = "https://t.me/s/qofpath"
POSTS_LIMIT = 15  # Сколько последних настоящих постов анализировать
MEMORY_FILE = "last_report.txt"


def parse_number(raw: str) -> int:
    """Переводит строки вида '1.2K' или '17' в целое число."""
    if not raw:
        return 0
    s = raw.strip().upper().replace(" ", "")
    try:
        if s.endswith("K"):
            return int(float(s[:-1]) * 1000)
        if s.endswith("M"):
            return int(float(s[:-1]) * 1_000_000)
        digits = re.sub(r"[^\d]", "", s)
        return int(digits) if digits else 0
    except ValueError:
        return 0


def fetch_channel_posts():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    resp = requests.get(CHANNEL_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    wraps = soup.find_all("div", class_="tgme_widget_message_wrap")

    now = datetime.now(timezone.utc)
    valid_posts = []

    # Идём с конца, чтобы набрать ровно POSTS_LIMIT настоящих постов
    for wrap in reversed(wraps):
        if len(valid_posts) >= POSTS_LIMIT:
            break

        # 1. Пропускаем системные сообщения (пины, смена фото и т.п.)
        if wrap.find("div", class_="tgme_widget_message_service_message"):
            continue

        # 2. Пропускаем пустые посты без текста
        text_div = wrap.find("div", class_="tgme_widget_message_text")
        if not text_div:
            continue
        text = text_div.get_text(separator="\n").strip()
        if not text:
            continue

        if len(text) > 1200:
            text = text[:1200] + "..."

        # 3. Дата и возраст поста в часах
        time_tag = wrap.find("time", class_="time")
        date_str = "неизвестно"
        age_hours = None
        if time_tag and time_tag.has_attr("datetime"):
            raw_dt = time_tag["datetime"]
            try:
                dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
                date_str = dt.strftime("%d.%m")
                age_hours = int((now - dt).total_seconds() // 3600)
            except ValueError:
                date_str = raw_dt[:10]

        # 4. Просмотры
        views_span = wrap.find("span", class_="tgme_widget_message_views")
        views = parse_number(views_span.get_text(strip=True)) if views_span else 0

        # Если 0 просмотров и это старый пост — скорее всего, это технический дубль/пин
        if views == 0 and (age_hours is None or age_hours > 24):
            continue

        # 5. Реакции и расчёт ERR
        reactions_total = 0
        reactions_list = []
        for r_span in wrap.find_all("span", class_="tgme_reaction"):
            r_text = r_span.get_text(" ", strip=True)
            if r_text:
                reactions_list.append(r_text)
                nums = re.findall(r"\d+(?:\.\d+)?[KMkm]?", r_text)
                if nums:
                    reactions_total += parse_number(nums[-1])

        reactions_str = ", ".join(reactions_list) if reactions_list else "нет"
        err = round((reactions_total / views) * 100, 1) if views > 0 else 0.0
        fresh_mark = " [СВЕЖИЙ, <48ч]" if (age_hours is not None and age_hours < 48) else ""

        valid_posts.append({
            "date": date_str,
            "fresh": fresh_mark,
            "views": views,
            "reactions_total": reactions_total,
            "reactions_str": reactions_str,
            "err": err,
            "text": text,
        })

    if not valid_posts:
        return "", 0, 0.0

    # Возвращаем в хронологическом порядке (от старых к новым)
    valid_posts.reverse()

    # Считаем средние только по не-свежим постам
    mature_posts = [p for p in valid_posts if not p["fresh"] and p["views"] > 0]
    if mature_posts:
        avg_views = round(sum(p["views"] for p in mature_posts) / len(mature_posts), 1)
        avg_err = round(sum(p["err"] for p in mature_posts) / len(mature_posts), 1)
    else:
        avg_views = 0
        avg_err = 0.0

    formatted = []
    for p in valid_posts:
        formatted.append(
            f"Дата: {p['date']}{p['fresh']}\n"
            f"Просмотры: {p['views']} | Реакций всего: {p['reactions_total']} ({p['reactions_str']}) | ERR: {p['err']}%\n"
            f"Текст:\n{p['text']}\n"
            f"{'-' * 40}"
        )

    return "\n\n".join(formatted), avg_views, avg_err


def load_last_report():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""


def save_last_report(text):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        f.write(text.strip())


def ask_mentor(posts_summary, avg_views, avg_err, last_report=""):
    client = genai.Client(api_key=GEMINI_API_KEY)
    today = datetime.now(timezone.utc).strftime("%d.%m.%Y")

    memory_block = ""
    if last_report:
        memory_block = f"""
Вот твой прошлый разбор (с прошлого запуска):
---
{last_report}
---
Обязательно учти его: в начале или в плане на неделю коротко проверь, сдвинулось ли то, что ты предлагал раньше (появился ли обещанный пост, изменилась ли подача, пропал ли шаблонный подвал). Не повторяй один и тот же совет слово в слово.
"""

    prompt = f"""
Сегодня {today}. Ты — аналитический ментор телеграм-канала @qofpath.
О канале: автор Елена (Лета) пишет о народных куклах-мотанках, колоде метафорических карт МАК37, книге «37 граней смысла», сгулот, праздниках и житейских смыслах. Есть свой ИИ-бот @Mac37_bot и профиль в Pinterest (@leta_q).

Средние просмотры по зрелым постам (старше 48 часов): {avg_views}.
{memory_block}
Вот последние {POSTS_LIMIT} настоящих постов из канала (без системных пинов и пустых картинок):

{posts_summary}

Важное ограничение по данным: канал небольшой, поэтому на 3–15 просмотрах одна случайная реакция искажает процент ERR. Не делай выводов на основе голых процентов — смотри на связку «охваты + тема + сама подача».

Твоя задача — дать не пересказ цифр, а внятный ответ на вопрос «что из этого следует и что делать дальше».

Правила стиля и подачи:
1. Никакой лирики, общих комплиментов и финальных пожеланий. Начинай сразу с главного вывода.
2. Указывай точные даты (ДД.ММ) и реальные просмотры, когда ссылаешься на посты.
3. Не делай выводы о проседании по постам с пометкой [СВЕЖИЙ, <48ч].
4. Не предлагай искусственно склеивать несвязанные темы (например, ремесло с ботом) ради «единой нити» — это разные грани канала, и это нормально.
5. Чередуй короткие и длинные предложения. Пиши ясно, без канцелярита и без таблиц.
6. Обязательно проставляй букву «ё», где она нужна.
7. Не используй слова: психологическое зеркало, эпистемический, состояние джокера, хаос мыслей, когнитивная система, тупик, фатализм, замкнутый круг, автопилот, психология, тревожный хаос.
8. Не используй звёздочки ** для жирного шрифта — пиши обычным текстом, без markdown-разметки.
9. Объём — до 1400 символов. Плотно и по делу.

Строгая структура ответа:
Главный вывод.
В 2 предложениях сформулируй, что сейчас реально происходит с каналом и какие темы собирают живое внимание (с опорой на даты и просмотры).

Что оставить и усилить.
Один конкретный формат или тема, которые хорошо сработали. Объясни, почему стоит сделать продолжение.

Что убрать или упростить.
Одна конкретная вещь, которая сейчас мешает (например, перегруз ссылками, шаблонный подвал, слишком частые посты подряд или однотипные анонсы).

Одно действие на неделю.
Конкретная идея для нового поста или понятного шага вне Telegram (например, вынести сильный текст/схему в Pinterest @leta_q). Не предлагай править уже вышедшие старые посты.
"""

    models_to_try = [
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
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


def send_to_telegram(text):
    clean_token = BOT_TOKEN.strip()
    clean_chat_id = MY_CHAT_ID.strip()
    url = f"https://api.telegram.org/bot{clean_token}/sendMessage"
    for i in range(0, len(text), 4000):
        chunk = text[i:i + 4000]
        payload = {
            "chat_id": clean_chat_id,
            "text": chunk,
        }
        r = requests.post(url, json=payload, timeout=30)
        if not r.ok:
            print("Ответ Telegram:", r.text)
        r.raise_for_status()


def main():
    print("Собираю посты с t.me/s/qofpath...")
    posts_summary, avg_views, avg_err = fetch_channel_posts()
    if not posts_summary:
        print("Настоящие посты не найдены.")
        return

    last_report = load_last_report()
    if last_report:
        print("Загружена память прошлого разбора.")
    else:
        print("Прошлого разбора пока нет — начинаем с чистого листа.")

    print(f"Средние по выборке: {avg_views} просмотров, ERR {avg_err}%.")
    print("Отправляю ментору на разбор...")
    mentor_reply = ask_mentor(posts_summary, avg_views, avg_err, last_report)

    print("Отправляю письмо в Telegram...")
    send_to_telegram(mentor_reply)

    save_last_report(mentor_reply)
    print("Готово! Память обновлена.")


if __name__ == "__main__":
    main()
