# TGC_MENTOR
# TGC Mentor (@qofpath)

[English version below](#english)

Автоматический еженедельный ИИ-ментор для телеграм-канала **@qofpath**. Раз в неделю скрипт собирает свежие посты из открытой веб-версии канала, анализирует их с помощью Gemini и присылает короткий разбор в личку Telegram.

Без `Telethon`, без кодов подтверждения и без передачи доступа к личному аккаунту.

## Как это работает

1. GitHub Actions запускает `mentor.py` по расписанию (каждое воскресенье в 17:00 UTC) или вручную кнопкой **Run workflow**.
2. Скрипт парсит публичную страницу `https://t.me/s/qofpath`, пропускает системные пины и пустые посты без текста.
3. Собирает последние 15 публикаций, считает средние просмотры по зрелым постам (старше 48 часов) и подгружает прошлый разбор из файла `last_report.txt`.
4. Отправляет данные в Gemini (с запасными моделями) и получает предметный разбор без воды: главный вывод, что усилить, что убрать и одно действие на неделю.
5. Отправляет сообщение в личный чат через Telegram Bot API и обновляет `last_report.txt`, чтобы в следующий раз учитывать прошлые рекомендации.

## Структура репозитория

* `mentor.py` — сбор постов, фильтрация, работа с памятью, запрос к Gemini и отправка в Telegram.
* `.github/workflows/mentor.yml` — расписание запуска, установка зависимостей и автоматическое сохранение `last_report.txt`.
* `last_report.txt` — память ментора (создаётся и обновляется автоматически).

## Настройка (GitHub Secrets)

В разделе **Settings → Secrets and variables → Actions** добавь три секрета:

* `GEMINI_API_KEY` — API-ключ Google AI Studio (Gemini).
* `TG_BOT_TOKEN` — токен телеграм-бота от `@BotFather`.
* `TG_MY_CHAT_ID` — твой числовой ID чата (бот должен быть предварительно запущен командой `/start`).

Для автоматического обновления `last_report.txt` в `.github/workflows/mentor.yml` уже включено право `permissions: contents: write`.

## Ручной запуск

Открой вкладку **Actions → Weekly Mentor for qofpath → Run workflow**.

---

<a name="english"></a>

# TGC Mentor (@qofpath)

An automated weekly AI mentor for the **@qofpath** Telegram channel. Once a week, the script fetches recent posts from the channel's public web view, analyzes them with Gemini, and sends a concise report directly to Telegram.

No `Telethon`, no login codes, and no personal session strings required.

## How It Works

1. GitHub Actions runs `mentor.py` on a schedule (every Sunday at 17:00 UTC) or manually via **Run workflow**.
2. The script parses `https://t.me/s/qofpath`, filtering out service/pinned messages and empty media posts.
3. It collects the last 15 real posts, calculates average views for mature posts (older than 48 hours), and loads the previous report from `last_report.txt`.
4. It sends the context to Gemini (with automatic model fallback) to get a direct, actionable review: main takeaway, what to double down on, what to simplify, and one concrete step for the week.
5. It delivers the report via the Telegram Bot API and saves it back to `last_report.txt` so future runs remember prior suggestions.

## Repository Structure

* `mentor.py` — scraping, filtering, memory handling, Gemini API request, and Telegram delivery.
* `.github/workflows/mentor.yml` — cron schedule, dependency installation, and automatic commit of `last_report.txt`.
* `last_report.txt` — mentor memory (created and updated automatically).

## Setup (GitHub Secrets)

Add these three secrets under **Settings → Secrets and variables → Actions**:

* `GEMINI_API_KEY` — Google AI Studio (Gemini) API key.
* `TG_BOT_TOKEN` — Telegram bot token from `@BotFather`.
* `TG_MY_CHAT_ID` — your numeric Telegram chat ID (make sure to press `/start` in the bot first).

Automatic updates to `last_report.txt` are enabled via `permissions: contents: write` in `.github/workflows/mentor.yml`.

## Manual Run

Go to **Actions → Weekly Mentor for qofpath → Run workflow**.
