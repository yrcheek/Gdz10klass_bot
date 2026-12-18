import asyncio
import os
from pathlib import Path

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


def add_mustache(input_path: Path, output_path: Path) -> None:
    pil_img = Image.open(input_path).convert("RGBA")
    w, h = pil_img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx = w // 2
    my = int(h * 0.62)
    mw = int(w * 0.36)
    mh = max(16, int(h * 0.08))

    draw.ellipse([cx - mw // 2, my - mh // 2, cx + int(mw * 0.05), my + mh // 2], fill=(25, 18, 12, 245))
    draw.ellipse([cx - int(mw * 0.05), my - mh // 2, cx + mw // 2, my + mh // 2], fill=(25, 18, 12, 245))

    curl_r = max(8, mh // 2)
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
