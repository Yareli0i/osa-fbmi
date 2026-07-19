"""Завантажує питання опитування з CSV у базу (замінює наявні).

Формат data/questions.csv: id,question_text,type,answer_format,chart
    type: lecture / practice / both / open
    answer_format: 1_5 / yes/no (порожньо для відкритих)
    chart: radar / histogram (тип діаграми у звіті, може бути порожнім)

Запуск:  python -m osa.tools.seed_questions [шлях/до/questions.csv]
"""

import asyncio
import csv
import sys

from osa import config
from osa.db import commands
from osa.db.base import dispose, init_db


async def main():
    path = sys.argv[1] if len(sys.argv) > 1 else config.DATA_DIR / 'questions.csv'

    rows = []
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            rows.append({
                'id': int(row['id']),
                'question_text': row['question_text'].strip(),
                'type': row['type'].strip(),
                'answer_format': row['answer_format'].strip() or None,
                'chart': (row.get('chart') or '').strip() or None,
            })

    if not rows:
        raise SystemExit(f'У файлі {path} немає питань')

    await init_db()
    count = await commands.replace_questions(rows)
    await dispose()
    print(f'Збережено {count} питань із {path}')


if __name__ == '__main__':
    asyncio.run(main())
