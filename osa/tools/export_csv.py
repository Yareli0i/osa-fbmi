"""Експортує поточні групи і викладачів у CSV (для звірки головою СР).

Запуск:  python -m osa.tools.export_csv [тека]
За замовчуванням пише у data/roster_export/
"""

import asyncio
import csv
import sys
from pathlib import Path

from osa import config
from osa.db import commands
from osa.db.base import dispose, init_db

TYPE_MAP = {'both': '+', 'lecture': 'л', 'practice': 'п'}


async def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else config.DATA_DIR / 'roster_export'
    folder.mkdir(parents=True, exist_ok=True)

    await init_db()
    groups = await commands.get_all_groups()
    teachers = await commands.get_all_teachers()

    with open(folder / 'Групи.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Групи'])
        for group in groups:
            writer.writerow([group.name])

    with open(folder / 'Викладачі.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['ПІБ', 'Тип', 'Групи...'])
        for teacher in teachers:
            if ',' in teacher.full_name:
                print(f'Увага: кома в ПІБ «{teacher.full_name}» (id={teacher.id})')
            writer.writerow([
                teacher.full_name,
                TYPE_MAP.get(teacher.type, ''),
                *sorted(g.name for g in teacher.groups),
            ])

    print(f'Експортовано {len(groups)} груп і {len(teachers)} викладачів у {folder}')
    await dispose()


if __name__ == '__main__':
    asyncio.run(main())
