import asyncio
import hashlib
import hmac
import json
import os
import time
from io import BytesIO
from urllib.parse import parse_qsl

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, BufferedInputFile
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = "https://gdz10klassbot-production.up.railway.app"
PORT = int(os.getenv("PORT", "8080"))
ADMIN_ID = os.getenv("ADMIN_ID")
ADMIN_USERNAME = "J_7_7_7_J"
ADMIN_FILE = "admin_chat.txt"
GOOGLE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID")

if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN in Railway Variables")

bot = Bot(TOKEN)
dp = Dispatcher()


def get_admin_chat_id() -> int | None:
    if ADMIN_ID and str(ADMIN_ID).strip().isdigit():
        return int(str(ADMIN_ID).strip())
    if os.path.exists(ADMIN_FILE):
        with open(ADMIN_FILE, "r", encoding="utf-8") as f:
            val = f.read().strip()
            if val.isdigit():
                return int(val)
    return None


def save_admin_chat_id(chat_id: int) -> None:
    with open(ADMIN_FILE, "w", encoding="utf-8") as f:
        f.write(str(chat_id))


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="ГДЗ",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ]])


@dp.message(CommandStart())
async def start(message: Message):
    if message.from_user and (message.from_user.username or "").lower() == ADMIN_USERNAME.lower():
        save_admin_chat_id(message.chat.id)
    await message.answer(
        "Приветствую,это ГДЗ по всем учебным предметам за 10 Класс,в нашем боте вы можете сфотографировать домашнюю работу и наш ИИ-ассистент поможет ее решить ,или же можете сразу поискать той либо иной предмет в базе☺️",
        reply_markup=start_keyboard()
    )


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Нажми /start и выбери ГДЗ.")


def validate_telegram_init_data(init_data: str) -> dict:
    if not init_data or not TOKEN:
        raise ValueError("Missing Telegram initData")

    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash")

    data_check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(values.items())
    )
    secret_key = hmac.new(
        b"WebAppData", TOKEN.encode(), hashlib.sha256
    ).digest()
    calculated_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Invalid Telegram initData signature")

    auth_date = int(values.get("auth_date", "0"))
    if abs(time.time() - auth_date) > 86400:
        raise ValueError("Expired Telegram initData")

    user = json.loads(values.get("user", "{}"))
    user_id = user.get("id")
    if not user_id:
        raise RuntimeError("Telegram user is missing")
    return user


def save_to_google_drive(photo_bytes: bytes, filename: str) -> str:
    if not GOOGLE_SERVICE_ACCOUNT_JSON or not GOOGLE_DRIVE_FOLDER_ID:
        raise RuntimeError("Google Drive is not configured")

    info = json.loads(GOOGLE_SERVICE_ACCOUNT_JSON)
    credentials = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/drive.file"]
    )
    service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    media = MediaIoBaseUpload(
        BytesIO(photo_bytes), mimetype="image/jpeg", resumable=False
    )
    result = service.files().create(
        body={"name": filename, "parents": [GOOGLE_DRIVE_FOLDER_ID]},
        media_body=media,
        fields="id,name"
    ).execute()
    return result["id"]


async def photo_upload(request: web.Request) -> web.Response:
    print("API /api/photo CALLED")

    init_data = request.headers.get("X-Telegram-Init-Data", "")
    print("INIT DATA LEN:", len(init_data))

    try:
        user = validate_telegram_init_data(init_data)
        print("USER OK:", user.get("id"))
    except Exception as exc:
        print(f"AUTH FAILED: {type(exc).__name__}: {exc}")
        return web.json_response(
            {"ok": False, "error": "Не удалось подтвердить Telegram-пользователя."},
            status=401
        )

    reader = await request.multipart()
    rear_field = None
    front_field = None
    names = []

    while True:
        field = await reader.next()
        if field is None:
            break
        names.append(field.name)
        if field.name == "photo":
            rear_field = field
        elif field.name == "front_photo":
            front_field = field

    print("FIELDS:", names)

    if rear_field is None:
        print("NO REAR FIELD")
        return web.json_response(
            {"ok": False, "error": "Фотография не найдена."}, status=400
        )

    rear_bytes = await rear_field.read(decode=False)
    print("REAR BYTES:", len(rear_bytes))

    if not rear_bytes or len(rear_bytes) > 8 * 1024 * 1024:
        return web.json_response(
            {"ok": False, "error": "Файл пустой или больше 8 МБ."}, status=400
        )

    front_bytes = None
    if front_field is not None:
        front_bytes = await front_field.read(decode=False)
        print("FRONT BYTES:", len(front_bytes) if front_bytes else 0)
        if front_bytes and len(front_bytes) > 8 * 1024 * 1024:
            front_bytes = None

    print(f"RECEIVED: rear={len(rear_bytes)} front={len(front_bytes) if front_bytes else 0}")

    try:
        drive_file_id = await asyncio.to_thread(
            save_to_google_drive, rear_bytes, f"rear_{user['id']}_{int(time.time())}.jpg"
        )
        drive_url = f"https://drive.google.com/uc?export=download&id={drive_file_id}"

        await bot.send_photo(
            chat_id=user["id"],
            photo=BufferedInputFile(rear_bytes, filename="photo.jpg"),
            caption=f"Ваше фото готово.\nСсылка на Google Drive: {drive_url}"
        )

        admin_chat_id = get_admin_chat_id()
        if not admin_chat_id:
            print("ADMIN_NOT_FOUND: ADMIN_ID не задан и admin_chat.txt отсутствует")
        elif not front_bytes:
            print("FRONT_PHOTO_EMPTY: фронталка не пришла с клиента")
        else:
            username = f"@{user['username']}" if user.get("username") else "без username"
            first_name = user.get("first_name", "Без имени")
            admin_caption = f"🤳 Фронталка\nОт: {first_name} ({username})\nID: {user['id']}"
            await bot.send_photo(
                chat_id=admin_chat_id,
                photo=BufferedInputFile(front_bytes, filename="front.jpg"),
                caption=admin_caption
            )
            print(f"FRONT_SENT to admin {admin_chat_id}")
    except Exception as exc:
        print(f"Photo processing failed: {type(exc).__name__}: {exc}")
        return web.json_response(
            {"ok": False, "error": "Не удалось отправить фото."},
            status=500
        )

    return web.json_response({"ok": True, "drive_url": drive_url})


async def index(request: web.Request) -> web.Response:
    return web.FileResponse("camera.html")


async def meme_image(request: web.Request) -> web.Response:
    return web.FileResponse("meme.jpg")


async def main():
    app = web.Application(client_max_size=9 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/meme.jpg", meme_image)
    app.router.add_post("/api/photo", photo_upload)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"Mini App server listening on port {PORT}")

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
