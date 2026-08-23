import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from osa import config
from osa.bot.handlers import router
from osa.bot.middlewares import ThrottleMiddleware
from osa.db.base import dispose, init_db

# Логи навмисно не містять зв'язки «користувач → викладач», щоб не
# деанонімізовувати учасників опитування.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s',
)


async def main():
    if not config.BOT_TOKEN:
        raise SystemExit('BOT_TOKEN не заданий. Заповніть .env (див. .env.example)')

    logging.info('Підключення до БД...')
    await init_db()
    logging.info('БД готова. Запуск бота...')

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.message.outer_middleware(ThrottleMiddleware(config.ANTIFLOOD_RATE))
    dp.include_router(router)

    await bot.set_my_commands([
        BotCommand(command='start', description='Обрати викладача'),
        BotCommand(command='list', description='Список викладачів групи'),
        BotCommand(command='group', description='Змінити групу'),
        BotCommand(command='cancel', description='Скасувати поточну дію'),
    ])

    try:
        await dp.start_polling(bot)
    finally:
        await dispose()


if __name__ == '__main__':
    asyncio.run(main())
