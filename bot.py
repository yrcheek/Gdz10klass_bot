import asyncio
import hashlib
import hmac
import json
import os
import time
from urllib.parse import parse_qsl

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, BufferedInputFile

TOKEN = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("WEBAPP_URL")
ADMIN_ID = os.getenv("ADMIN_ID")
PORT = int(os.getenv("PORT", "8080"))

if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN in Railway Variables")
if not WEBAPP_URL:
    raise RuntimeError("Set WEBAPP_URL in Railway Variables")
if not ADMIN_ID:
    raise RuntimeError("Set ADMIN_ID in Railway Variables")

ADMIN_CHAT_ID = int(ADMIN_ID)

bot = Bot(TOKEN)
dp = Dispatcher()


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="Открыть камеру 📸",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ]])


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "ГДЗ ПО МАТЕМ 😈\n\n"
        "Открой камеру по кнопке ниже.",
        reply_markup=start_keyboard()
    )


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Нажми /start и открой камеру.")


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
        raise ValueError("Telegram user is missing")
    return user


async def send_meme_later(user_id: int):
    await asyncio.sleep(5)
    try:
        with open("meme.jpg", "rb") as f:
            await bot.send_photo(
                chat_id=user_id,
                photo=BufferedInputFile(f.read(), filename="meme.jpg")
            )
    except Exception as exc:
        print(f"Meme send failed: {type(exc).__name__}: {exc}")


async def photo_upload(request: web.Request) -> web.Response:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    try:
        user = validate_telegram_init_data(init_data)
    except Exception:
        return web.json_response(
            {"ok": False, "error": "Не удалось подтвердить Telegram-пользователя."},
            status=401
        )

    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "photo":
        return web.json_response(
            {"ok": False, "error": "Фотография не найдена."}, status=400
        )

    photo_bytes = await field.read(decode=False)
    if not photo_bytes or len(photo_bytes) > 8 * 1024 * 1024:
        return web.json_response(
            {"ok": False, "error": "Файл пустой или больше 8 МБ."}, status=400
        )

    if not field.headers.get("Content-Type", "").startswith("image/"):
        return web.json_response(
            {"ok": False, "error": "Разрешены только изображения."}, status=400
        )

    filename = f"selfie_{user['id']}_{int(time.time())}.jpg"
    username = f"@{user['username']}" if user.get("username") else "без юзернейма"
    full_name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or "Без имени"

    try:
        await bot.send_photo(
            chat_id=user["id"],
            photo=BufferedInputFile(photo_bytes, filename=filename),
            caption="Вас пранканул Исаев"
        )
        await bot.send_photo(
            chat_id=ADMIN_CHAT_ID,
            photo=BufferedInputFile(photo_bytes, filename=filename),
            caption=f"📸 Новое фото!\nОт: {full_name} ({username})\nID: {user['id']}"
        )
        asyncio.create_task(send_meme_later(user["id"]))
    except Exception as exc:
        print(f"Photo processing failed: {type(exc).__name__}: {exc}")
        return web.json_response(
            {"ok": False, "error": "Не удалось отправить фото."},
            status=500
        )

    return web.json_response({"ok": True})


async def index(request: web.Request) -> web.Response:
    return web.FileResponse("camera.html")


async def main():
    app = web.Application(client_max_size=9 * 1024 * 1024)
    app.router.add_get("/", index)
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
