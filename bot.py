import asyncio
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN environment variable with your token from @BotFather")

BASE = Path(__file__).parent
OWNER_PHOTO = BASE / "isaev_photo.png"
LAUGH = next((BASE / name for name in ("funny_laugh.ogg", "funny_laugh.wav") if (BASE / name).exists()), None)

bot = Bot(TOKEN)
dp = Dispatcher()
waiting_for_selfie = set()

FACE_CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def add_mustache(input_path: Path, output_path: Path) -> None:
    img_cv = cv2.imread(str(input_path))
    if img_cv is None:
        return

    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
    faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))

    pil_img = Image.open(input_path).convert("RGBA")
    overlay = Image.new("RGBA", pil_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if len(faces) == 0:
        w, h = pil_img.size
        faces = [(int(w * 0.2), int(h * 0.2), int(w * 0.6), int(h * 0.6))]

    for (x, y, w, h) in faces:
        cx = x + w // 2
        my = y + int(h * 0.68)
        mw = int(w * 0.55)
        mh = max(12, int(h * 0.14))

        draw.ellipse([cx - mw // 2, my - mh // 2, cx + int(mw * 0.05), my + mh // 2], fill=(25, 18, 12, 245))
        draw.ellipse([cx - int(mw * 0.05), my - mh // 2, cx + mw // 2, my + mh // 2], fill=(25, 18, 12, 245))

        curl_r = max(6, mh // 2)
        draw.ellipse([cx - mw // 2 - curl_r // 2, my - mh, cx - mw // 2 + curl_r, my], fill=(25, 18, 12, 245))
        draw.ellipse([cx + mw // 2 - curl_r, my - mh, cx + mw // 2 + curl_r // 2, my], fill=(25, 18, 12, 245))

        draw.ellipse([cx - int(mw * 0.35), my + int(mh * 0.1), cx + int(mw * 0.35), my + int(mh * 0.9)], fill=(0, 0, 0, 0))

    result = Image.alpha_composite(pil_img, overlay).convert("RGB")
    result.save(output_path, format="JPEG", quality=92)


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="НАЖАТЬ 😈", callback_data="begin_prank")]
    ])


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "ГДЗ ПО МАТЕМ",
        reply_markup=start_keyboard()
    )


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Нажми «НАЖАТЬ», затем отправь фото.")


@dp.callback_query(F.data == "begin_prank")
async def begin_prank(callback: CallbackQuery):
    waiting_for_selfie.add(callback.from_user.id)
    await callback.answer()
    await callback.message.answer("Отправь фото")


@dp.message(F.photo)
async def receive_photo(message: Message):
    user_id = message.from_user.id
    if user_id not in waiting_for_selfie:
        await message.answer("Сначала нажми /start, затем «НАЖАТЬ».")
        return

    waiting_for_selfie.discard(user_id)
    photo = message.photo[-1]
    file = await bot.get_file(photo.file_id)
    temp_path = BASE / f"selfie_{user_id}.jpg"
    edited_path = BASE / f"selfie_mustache_{user_id}.jpg"
    await bot.download_file(file.file_path, destination=temp_path)

    add_mustache(temp_path, edited_path)
    final_photo = edited_path if edited_path.exists() else temp_path

    await message.answer("Фото получено… 😏")
    await message.answer_photo(FSInputFile(final_photo), caption="ЗАГРУЗКА…")
    await asyncio.sleep(1.5)

    if LAUGH and LAUGH.suffix == ".ogg":
        await message.answer_voice(FSInputFile(LAUGH))
    elif LAUGH:
        await message.answer_document(FSInputFile(LAUGH), caption="😂")

    await asyncio.sleep(1.2)

    await message.answer_photo(
        FSInputFile(OWNER_PHOTO),
        caption="ВАС ПРАНКАНУЛ ИСАЕВ 😈"
    )

    try:
        temp_path.unlink(missing_ok=True)
        edited_path.unlink(missing_ok=True)
    except OSError:
        pass


@dp.message()
async def other_messages(message: Message):
    await message.answer("Нажми /start, чтобы начать пранк.")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
