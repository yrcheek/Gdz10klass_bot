# Telegram Mini App: камера + Google Drive

## Что делает
- Бот показывает кнопку открытия Mini App.
- В Mini App пользователь сам разрешает камеру, делает снимок и отдельно подтверждает отправку.
- Сервер проверяет подпись Telegram `initData`, отправляет фото тому же пользователю в чат с ботом и сохраняет копию в Google Drive.

## Файлы
- `bot.py` — бот и HTTP-сервер (заменяет старый bot.py; сначала сохрани резервную копию).
- `camera.html` — интерфейс Mini App.
- `requirements.txt` — зависимости.

## Railway Variables
1. `BOT_TOKEN` — токен бота.
2. `WEBAPP_URL` — публичный HTTPS URL Railway, например `https://имя-приложения.up.railway.app`.
3. `GOOGLE_SERVICE_ACCOUNT_JSON` — весь JSON ключа Google Service Account одной строкой.
4. `GOOGLE_DRIVE_FOLDER_ID` — ID папки Google Drive.

## Google Drive
1. Создай проект в Google Cloud и включи Google Drive API.
2. Создай Service Account и скачай JSON-ключ.
3. Поделись целевой папкой Google Drive с email сервисного аккаунта (роль Editor).
4. В `GOOGLE_DRIVE_FOLDER_ID` укажи ID папки из URL вида `https://drive.google.com/drive/folders/FOLDER_ID`.

## Запуск
Укажи Railway Start Command:
`python bot.py`

Не запускай одновременно второй экземпляр старого polling-бота с тем же токеном. В репозитории должны лежать `bot.py`, `camera.html`, `requirements.txt`.

## Важно
Mini App должна открываться по HTTPS и именно через кнопку бота. Камера не может включиться до разрешения ОС/браузера. Снимок не отправляется автоматически: пользователь сначала видит предпросмотр и нажимает отдельную кнопку отправки.
