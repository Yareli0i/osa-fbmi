"""Імпортує групи і викладачів факультету з розкладу КПІ (api.campus.kpi.ua).

Запуск:  python -m osa.tools.fetch_schedule [--wipe]
    --wipe  — очистити наявні групи/викладачів перед імпортом
              (без цього прапорця скрипт відмовиться писати в непорожню базу)

Тип викладача визначається з типів пар у розкладі:
    Лек → lecture, Прак/Лаб → practice, обидва → both
"""

import asyncio
import sys

import aiohttp
from sqlalchemy import select

from osa import config
from osa.db import commands
from osa.db.base import Session, dispose, init_db
from osa.db.models import Group, Teacher

API = 'https://api.campus.kpi.ua'


def pair_teacher_type(pair_type: str) -> str | None:
    if 'Лек' in pair_type:
        return 'lecture'
    if 'Прак' in pair_type or 'Лаб' in pair_type:
        return 'practice'
    return None


def merge_types(current: str, new: str) -> str:
    if not current:
        return new
    if current != new:
        return 'both'
    return current


async def fetch_faculty_groups(http: aiohttp.ClientSession) -> list[dict]:
    async with http.get(f'{API}/group/all', allow_redirects=True) as resp:
        resp.raise_for_status()
        all_groups = await resp.json(content_type=None)
    return [g for g in all_groups if g['faculty'] == config.FACULTY]


async def fetch_group_lessons(http: aiohttp.ClientSession, schedule_id: int) -> list[dict]:
    async with http.get(f'{API}/schedule/lessons', params={'groupId': schedule_id}) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    pairs = []
    for week in ('scheduleFirstWeek', 'scheduleSecondWeek'):
        for day in data.get(week) or []:
            pairs.extend(day.get('pairs') or [])
    return pairs


async def main():
    wipe = '--wipe' in sys.argv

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

    # teachers: schedule_id -> {'full_name': ..., 'type': ...}
    teachers: dict[str, dict] = {}
    # groups: name -> {'schedule_id': ..., 'teacher_sids': set()}
    groups: dict[str, dict] = {}

    timeout = aiohttp.ClientTimeout(total=30)
    semaphore = asyncio.Semaphore(5)

    async with aiohttp.ClientSession(timeout=timeout) as http:
        faculty_groups = await fetch_faculty_groups(http)
        print(f'{config.FACULTY}: {len(faculty_groups)} груп у розкладі')

        async def process_group(g: dict):
            async with semaphore:
                try:
                    pairs = await fetch_group_lessons(http, g['id'])
                except Exception as e:
                    print(f"  {g['name']}: помилка завантаження ({e})")
                    return
            entry = groups.setdefault(
                g['name'], {'schedule_id': str(g['id']), 'teacher_sids': set()}
            )
            for pair in pairs:
                lecturer = pair.get('lecturer') or {}
                sid, name = lecturer.get('id'), (lecturer.get('name') or '').strip()
                ttype = pair_teacher_type(pair.get('type') or '')
                if not sid or not name or ttype is None:
                    continue
                teacher = teachers.setdefault(sid, {'full_name': name, 'type': ''})
                teacher['type'] = merge_types(teacher['type'], ttype)
                entry['teacher_sids'].add(sid)

        await asyncio.gather(*(process_group(g) for g in faculty_groups))

    async with Session() as session:
        teacher_rows = {
            sid: Teacher(full_name=t['full_name'], type=t['type'], schedule_id=sid)
            for sid, t in teachers.items()
        }
        session.add_all(teacher_rows.values())

        for name, entry in groups.items():
            group = Group(
                name=name,
                schedule_id=entry['schedule_id'],
                teachers=[teacher_rows[sid] for sid in entry['teacher_sids']],
            )
            session.add(group)
        await session.commit()

    empty = sorted(n for n, e in groups.items() if not e['teacher_sids'])
    print(f'Збережено: {len(groups)} груп, {len(teachers)} викладачів')
    if empty:
        print(f'Груп без викладачів у розкладі: {len(empty)}: {", ".join(empty)}')

    await dispose()


if __name__ == '__main__':
    asyncio.run(main())
