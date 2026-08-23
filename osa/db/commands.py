from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from osa.db.base import Session
from osa.db.models import Group, Question, Teacher, User, Vote, VotedMark


# --- Користувачі ---

async def get_user_by_tg_id(tg_id: int) -> User | None:
    async with Session() as session:
        return await session.scalar(select(User).where(User.tg_id == tg_id))


async def add_user(tg_id: int, group_id: int, username: str | None = None) -> User:
    async with Session() as session:
        user = User(tg_id=tg_id, username=username, group_id=group_id)
        session.add(user)
        await session.commit()
        return user


async def set_user_group(tg_id: int, group_id: int) -> None:
    async with Session() as session:
        user = await session.scalar(select(User).where(User.tg_id == tg_id))
        if user is not None:
            user.group_id = group_id
            await session.commit()


# --- Групи ---

async def get_group(group_id: int) -> Group | None:
    async with Session() as session:
        return await session.get(Group, group_id)


async def get_group_by_name(name: str) -> Group | None:
    # порівняння без регістру робимо в Python: lower() у SQLite не вміє кирилицю
    name = name.lower().strip()
    for group in await get_all_groups():
        if group.name.lower().strip() == name:
            return group
    return None


async def get_all_groups() -> list[Group]:
    async with Session() as session:
        return list(await session.scalars(select(Group).order_by(Group.name)))


# --- Викладачі ---

async def get_teacher(teacher_id: int) -> Teacher | None:
    async with Session() as session:
        return await session.get(Teacher, teacher_id)


async def get_teacher_by_name(full_name: str) -> Teacher | None:
    full_name = full_name.lower().strip()
    for teacher in await get_all_teachers():
        if teacher.full_name.lower().strip() == full_name:
            return teacher
    return None


async def get_all_teachers() -> list[Teacher]:
    async with Session() as session:
        return list(await session.scalars(select(Teacher).order_by(Teacher.full_name)))


async def search_group_teachers(group_id: int, query: str) -> list[Teacher]:
    group = await get_group(group_id)
    if group is None:
        return []
    query = query.lower().strip()
    return [t for t in group.teachers if query in t.full_name.lower()]


# --- Питання ---

async def get_closed_questions(teacher_type: str) -> list[Question]:
    """Закриті питання для обраного типу викладання.

    teacher_type 'both' означає, що студент оцінює і лекції, і практики —
    тоді підходять усі закриті питання.
    """
    async with Session() as session:
        stmt = select(Question).where(Question.type != 'open').order_by(Question.position, Question.id)
        questions = list(await session.scalars(stmt))
    if teacher_type == 'both':
        return questions
    return [q for q in questions if q.type in ('both', teacher_type)]


async def get_open_questions() -> list[Question]:
    async with Session() as session:
        stmt = select(Question).where(Question.type == 'open').order_by(Question.position, Question.id)
        return list(await session.scalars(stmt))


async def get_question(question_id: int) -> Question | None:
    async with Session() as session:
        return await session.get(Question, question_id)


# --- Голосування ---

async def has_any_vote(user_id: int) -> bool:
    async with Session() as session:
        mark = await session.scalar(
            select(VotedMark).where(VotedMark.user_id == user_id).limit(1)
        )
        return mark is not None


async def has_voted(user_id: int, teacher_id: int) -> bool:
    async with Session() as session:
        mark = await session.scalar(
            select(VotedMark).where(
                VotedMark.user_id == user_id, VotedMark.teacher_id == teacher_id
            )
        )
        return mark is not None


async def add_vote(
    user_id: int, teacher_id: int, results: dict, open_answers: dict
) -> bool:
    """Зберігає анкету і позначку про голосування однією транзакцією.

    Повертає False, якщо користувач уже голосував за цього викладача.
    """
    async with Session() as session:
        session.add(VotedMark(user_id=user_id, teacher_id=teacher_id))
        session.add(
            Vote(teacher_id=teacher_id, results=results, open_answers=open_answers)
        )
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return False
        return True


async def get_votes_by_teacher(teacher_id: int) -> list[Vote]:
    async with Session() as session:
        return list(
            await session.scalars(select(Vote).where(Vote.teacher_id == teacher_id))
        )


# --- Наповнення бази (для інструментів) ---

async def replace_questions(rows: list[dict]) -> int:
    async with Session() as session:
        await session.execute(delete(Question))
        for i, row in enumerate(rows):
            session.add(Question(position=i, **row))
        await session.commit()
        return len(rows)


async def wipe_roster() -> None:
    """Видаляє групи і викладачів (разом з голосами — каскадно)."""
    async with Session() as session:
        await session.execute(delete(Group))
        await session.execute(delete(Teacher))
        await session.commit()
