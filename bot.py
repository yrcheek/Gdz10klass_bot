import asyncio
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN environment variable with your token from @BotFather")

BASE = Path(__file__).parent
ANIMATION = BASE / "anime_laugh.gif"
OWNER_PHOTO = BASE / "isaev_photo.png"
LAUGH = next((BASE / name for name in ("funny_laugh.ogg", "funny_laugh.wav") if (BASE / name).exists()), None)

bot = Bot(TOKEN)
dp = Dispatcher()
waiting_for_selfie = set()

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
    await message.answer("Нажми «НАЖАТЬ», затем добровольно отправь селфи. Фото используется только для этого пранка.")

@dp.callback_query(F.data == "begin_prank")
async def begin_prank(callback: CallbackQuery):
    waiting_for_selfie.add(callback.from_user.id)
    await callback.answer()
    await callback.message.answer(
        "Отправь своё селфи сюда одним сообщением 📸\n"
        "Нажимая «НАЖАТЬ», ты сам решаешь отправить фото боту. "
        "Бот не может тайно включить камеру."
    )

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
    await bot.download_file(file.file_path, destination=temp_path)

    await message.answer("Фото получено… 😏")
    # The user's own selfie is echoed back as the first reveal stage.
    await message.answer_photo(FSInputFile(temp_path), caption="ЗАГРУЗКА…")
    await asyncio.sleep(1.5)

    if LAUGH and LAUGH.suffix == ".ogg":
        await message.answer_voice(FSInputFile(LAUGH))
    elif LAUGH:
        await message.answer_document(FSInputFile(LAUGH), caption="😂")

    await message.answer_animation(
        FSInputFile(ANIMATION),
        caption="😂😂😂"
    )
    await asyncio.sleep(1.2)

    await message.answer_photo(
        FSInputFile(OWNER_PHOTO),
        caption="ВАС ПРАНКАНУЛ ИСАЕВ 😈"
    )

    # Remove the temporary selfie after the prank flow.
    try:
        temp_path.unlink(missing_ok=True)
    except OSError:
        pass

@dp.message()
async def other_messages(message: Message):
    await message.answer("Нажми /start, чтобы начать пранк.")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
