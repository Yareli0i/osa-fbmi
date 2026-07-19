import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

BOT_TOKEN = os.getenv('BOT_TOKEN', '')
FEEDBACK_BOT_TOKEN = os.getenv('FEEDBACK_BOT_TOKEN', '')
SUPPORT_CHAT_ID = int(os.getenv('SUPPORT_CHAT_ID') or 0)

DATABASE_URL = os.getenv('DATABASE_URL') or f"sqlite+aiosqlite:///{BASE_DIR / 'osa.db'}"

ANTIFLOOD_RATE = float(os.getenv('ANTIFLOOD_RATE') or 0.7)

BACKEND_HOST = os.getenv('BACKEND_HOST', '127.0.0.1')
BACKEND_PORT = int(os.getenv('BACKEND_PORT') or 8000)

FACULTY = os.getenv('FACULTY', 'ФБМІ')

PHOTOS_DIR = Path(os.getenv('PHOTOS_DIR') or BASE_DIR / 'photos')
DATA_DIR = Path(os.getenv('DATA_DIR') or BASE_DIR / 'data')
