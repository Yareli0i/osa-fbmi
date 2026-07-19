import asyncio
import json
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import Message

from osa import config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s',
)

BAN_FILE = config.DATA_DIR / 'feedback_ban_list.json'

router = Router()


def load_ban_list() -> set[int]:
    try:
        return set(json.loads(BAN_FILE.read_text()))
    except (FileNotFoundError, ValueError):
        return set()


def save_ban_list(ban_list: set[int]) -> None:
    BAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    BAN_FILE.write_text(json.dumps(sorted(ban_list)))


ban_list = load_ban_list()


def extract_user_id(reply: Message) -> int | None:
    """Дістає id користувача з рядка 'User id = X' у пересланому питанні."""
    if reply.text is None:
        return None
    try:
        return int(reply.text.split('=')[-1].strip())
    except ValueError:
        return None


@router.message(Command('start'))
async def start_handler(message: Message):
    if message.chat.id != config.SUPPORT_CHAT_ID:
        await message.answer('Привіт! Напиши своє запитання і модератори його отримають')


@router.message(Command('chat_id'))
async def chat_id_handler(message: Message):
    await message.answer(str(message.chat.id))


@router.message(F.chat.id == config.SUPPORT_CHAT_ID, F.reply_to_message, F.text)
async def moderator_reply_handler(message: Message, bot: Bot):
    user_id = extract_user_id(message.reply_to_message)
    if user_id is None:
        await message.reply('Немає такого користувача!')
        return

    if message.text == '/ban':
        ban_list.add(user_id)
        save_ban_list(ban_list)
        await message.reply(f'Користувача заблоковано.\nid = {user_id}')
        return

    if message.text == '/unban':
        ban_list.discard(user_id)
        save_ban_list(ban_list)
        await message.reply(f'Користувача розблоковано.\nid = {user_id}')
        return

    try:
        await bot.send_message(chat_id=user_id, text=message.text)
        await message.reply('Відповідь надіслана!')
    except Exception as e:
        await message.reply(f'Повідомлення не надіслано!\n\n{e}')


@router.message(F.chat.type == 'private', F.text)
async def question_handler(message: Message, bot: Bot):
    if message.from_user.id in ban_list:
        return
    await bot.send_message(
        chat_id=config.SUPPORT_CHAT_ID,
        text=f'{message.text}\n\nUser id = {message.from_user.id}',
    )
    await message.answer('Ваше повідомлення відправлено! Будь ласка, чекайте на відповідь')


async def main():
    if not config.FEEDBACK_BOT_TOKEN:
        raise SystemExit('FEEDBACK_BOT_TOKEN не заданий. Заповніть .env (див. .env.example)')
    if not config.SUPPORT_CHAT_ID:
        raise SystemExit('SUPPORT_CHAT_ID не заданий. Заповніть .env (див. .env.example)')

    bot = Bot(token=config.FEEDBACK_BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == '__main__':
    asyncio.run(main())
