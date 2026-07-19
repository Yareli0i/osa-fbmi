from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Column, ForeignKey, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from osa.db.base import Base

# Викладач може вести і лекції, і практики — типи: 'lecture', 'practice', 'both', ''
# (порожній тип означає, що з розкладу не вдалося визначити).

group_teachers = Table(
    'group_teachers',
    Base.metadata,
    Column('group_id', ForeignKey('groups.id', ondelete='CASCADE'), primary_key=True),
    Column('teacher_id', ForeignKey('teachers.id', ondelete='CASCADE'), primary_key=True),
)


class Group(Base):
    __tablename__ = 'groups'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    schedule_id: Mapped[str | None] = mapped_column(Text)

    teachers: Mapped[list['Teacher']] = relationship(
        secondary=group_teachers, back_populates='groups', lazy='selectin'
    )


class Teacher(Base):
    __tablename__ = 'teachers'

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(Text, default='')
    schedule_id: Mapped[str | None] = mapped_column(Text, unique=True)

    groups: Mapped[list[Group]] = relationship(
        secondary=group_teachers, back_populates='teachers', lazy='selectin'
    )


class User(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str | None] = mapped_column(Text)
    group_id: Mapped[int | None] = mapped_column(ForeignKey('groups.id'))


class Question(Base):
    __tablename__ = 'questions'

    id: Mapped[int] = mapped_column(primary_key=True)
    question_text: Mapped[str] = mapped_column(Text)
    # 'lecture' / 'practice' / 'both' — закриті питання; 'open' — відкрита відповідь
    type: Mapped[str] = mapped_column(Text)
    # '1_5' / 'yes/no' для закритих; NULL для відкритих
    answer_format: Mapped[str | None] = mapped_column(Text)
    # тип діаграми у звіті ('radar' / 'histogram'), успадковано зі старої бази
    chart: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(default=0)


class Vote(Base):
    """Анкета без прив'язки до користувача — хто саме голосував, зберігається
    окремо у VotedMark і не з'єднується з відповідями."""

    __tablename__ = 'votes'

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey('teachers.id', ondelete='CASCADE'))
    # {'lecture': {question_id: mark}, 'practice': {question_id: mark}}
    results: Mapped[dict] = mapped_column(JSON)
    # {question_id: 'текст відповіді'}
    open_answers: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )


class VotedMark(Base):
    """Факт «користувач X вже оцінив викладача Y» — лише для захисту від
    повторного голосування."""

    __tablename__ = 'voted_marks'
    __table_args__ = (UniqueConstraint('user_id', 'teacher_id'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    teacher_id: Mapped[int] = mapped_column(ForeignKey('teachers.id', ondelete='CASCADE'))
