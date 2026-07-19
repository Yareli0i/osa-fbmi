"""Імпортує групи і викладачів із CSV-файлів (формат сумісний зі старою ОСА).

Очікує теку з двома файлами:
    Групи.csv      — заголовок 'Групи', далі по одній назві групи в рядку
    Викладачі.csv  — заголовок 'ПІБ,Тип,...', далі: ПІБ, тип (+/л/п),
                     і далі назви груп викладача по одній в колонці

Запуск:  python -m osa.tools.import_csv <тека> [--wipe]
Приклад: python -m osa.tools.import_csv data/roster_2025-05 --wipe
"""

import asyncio
import csv
import sys
from pathlib import Path

from sqlalchemy import select

from osa.db import commands
from osa.db.base import Session, dispose, init_db
from osa.db.models import Group, Teacher

TYPE_MAP = {'+': 'both', 'л': 'lecture', 'п': 'practice'}


async def main():
    args = [a for a in sys.argv[1:] if a != '--wipe']
    wipe = '--wipe' in sys.argv
    if not args:
        raise SystemExit(__doc__)
    folder = Path(args[0])

    groups_file = folder / 'Групи.csv'
    teachers_file = folder / 'Викладачі.csv'
    for f in (groups_file, teachers_file):
        if not f.exists():
            raise SystemExit(f'Не знайдено файл {f}')

    await init_db()
    async with Session() as session:
        existing = await session.scalar(select(Group).limit(1))
    if existing is not None:
        if not wipe:
            raise SystemExit(
                'У базі вже є групи. Запустіть з --wipe, щоб замінити дані '
                '(це також видалить голоси!)'
            )
        await commands.wipe_roster()
        print('Старі дані видалено.')

    with open(groups_file, newline='', encoding='utf-8') as f:
        reader = csv.reader(f)
        next(reader, None)
        group_names = [row[0].strip() for row in reader if row and row[0].strip()]

    async with Session() as session:
        group_rows = {name.lower(): Group(name=name) for name in group_names}
        session.add_all(group_rows.values())

        with open(teachers_file, newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader, None)
            n_teachers = 0
            for row in reader:
                if not row or not row[0].strip():
                    continue
                full_name = row[0].strip()
                ttype = TYPE_MAP.get(row[1].strip().lower() if len(row) > 1 else '', '')
                teacher = Teacher(full_name=full_name, type=ttype)
                n_teachers += 1
                for cell in row[2:]:
                    group = group_rows.get(cell.strip().lower())
                    if group is not None:
                        teacher.groups.append(group)
                    elif cell.strip():
                        print(f'Увага: групи «{cell.strip()}» немає у Групи.csv '
                              f'(викладач {full_name})')
                session.add(teacher)

        await session.commit()

    print(f'Збережено: {len(group_names)} груп, {n_teachers} викладачів')
    await dispose()


if __name__ == '__main__':
    asyncio.run(main())
