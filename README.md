# ОСА — Опитування Студентів про Академічну діяльність (ФБМІ)

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0_async-D71F00)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Telegram-бот анонімного опитування студентів про якість викладання,
погодженого деканатом ФБМІ КПІ ім. Ігоря Сікорського. Студент обирає
викладачів своєї групи, оцінює їх за 15 критеріями — результати
зберігаються без прив'язки відповідей до особи.

```mermaid
flowchart LR
    S([Студент]) --> B[Бот опитування<br>aiogram 3]
    M([Модератори]) <--> F[Бот підтримки]
    B --> DB[(PostgreSQL 16<br>SQLAlchemy 2 async)]
    F --> J[ban-list]
    W([Сайт факультету]) --> A[FastAPI backend] --> DB
    K[schedule.kpi.ua] -->|імпорт розкладу| T[CLI-інструменти] --> DB
```

Повністю переписана версія старих
`osa_bot` / `osa_utils` / `osa_backend` / `osa-feedback-bot`:

- **aiogram 3** (замість aiogram 2), **SQLAlchemy 2 async** (замість покинутого Gino)
- один факультет — **ФБМІ** (налаштовується через `FACULTY` у `.env`)
- одна база без пофакультетних схем; анкети зберігаються **без прив'язки до
  користувача** (окремо лише позначка «вже голосував» для захисту від повторів)
- питання беруться з `data/questions.csv` (15 офіційних питань зі старої бази)

## Структура

| Що | Де | Запуск |
|---|---|---|
| Бот опитування | `osa/bot/` | `python -m osa.bot.main` |
| API для сайту | `osa/backend/` | `python -m osa.backend.main` |
| Бот підтримки | `osa/feedback/` | `python -m osa.feedback.main` |
| Сід питань | `osa/tools/seed_questions.py` | `python -m osa.tools.seed_questions` |
| Імпорт розкладу з КПІ | `osa/tools/fetch_schedule.py` | `python -m osa.tools.fetch_schedule --wipe` |
| Імпорт ростера з CSV | `osa/tools/import_csv.py` | `python -m osa.tools.import_csv <тека> --wipe` |
| Експорт ростера в CSV | `osa/tools/export_csv.py` | `python -m osa.tools.export_csv` |

## Локальний запуск (розробка)

Без Docker і Postgres — база буде у файлі `osa.db` (SQLite):

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
cp .env.example .env        # вписати BOT_TOKEN
./.venv/bin/python -m osa.tools.seed_questions
./.venv/bin/python -m osa.tools.import_csv data/roster_2025-05 --wipe
./.venv/bin/python -m osa.bot.main
```

## Продакшн (Zomro VPS)

Потрібен VPS з Docker (Ubuntu 22.04+, від 1 ГБ RAM).

```bash
# на сервері
git clone <репозиторій> osa && cd osa      # або скопіювати теку scp/rsync
cp .env.example .env                        # вписати токени і POSTGRES_PASSWORD
docker compose up -d --build

# наповнити базу (один раз)
docker compose run --rm bot python -m osa.tools.seed_questions
docker compose run --rm bot python -m osa.tools.fetch_schedule --wipe
# або з CSV від студради:
docker compose run --rm bot python -m osa.tools.import_csv data/roster --wipe
```

Бекап бази: `./scripts/backup.sh` (варто додати в cron).

## Оновлення даних перед запуском опитування

1. **Розклад ще актуальний** (семестр триває): `fetch_schedule --wipe` — і все.
   Влітку КПІ чистить розклад, тому тягнути дані треба **під час семестру**.
2. **Звірка зі студрадою**: `export_csv` → віддати голові СР `Викладачі.csv` і
   `Групи.csv` на перевірку → виправлений файл завантажити `import_csv --wipe`.
3. `--wipe` видаляє і голоси! Робити тільки до старту опитування.

## Фото викладачів

`photos/<id викладача>.jpg`; якщо файла немає — використовується
`photos/default.jpg`. id можна подивитись у `data/roster_export/Викладачі.csv`
після `export_csv` (або в таблиці `teachers`).

## Анонімність

- в анкеті (`votes`) немає `user_id` — лише викладач, оцінки і текстові відповіді;
- окремо зберігається факт «користувач X оцінив викладача Y» (`voted_marks`) —
  без самих відповідей; це потрібно проти повторного голосування;
- `username` користувача не зберігається, логи не містять зв'язки
  «хто за кого голосував».

Тобто адміністратор бази може дізнатися, **кого** студент оцінював, але не
**як**. Відкриті відповіді анонімні, але текст може видати автора — про це
варто чесно попереджати студентів (у питанні «відкритий мікрофон» це вже є).
