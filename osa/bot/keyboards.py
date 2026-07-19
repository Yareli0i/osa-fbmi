from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from osa.db.models import Teacher


class GroupConfirmCb(CallbackData, prefix='grp'):
    confirm: bool


class TeacherTypeCb(CallbackData, prefix='ttype'):
    teacher_id: int
    teacher_type: str  # 'lecture' / 'practice' / 'both'


class AnswerCb(CallbackData, prefix='ans'):
    question_id: int
    answer: int
    fmt: str  # '1_5' / 'yn'


class OpenConfirmCb(CallbackData, prefix='opq'):
    confirm: bool


def yes_no(cb_factory) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='Так', callback_data=cb_factory(confirm=True).pack()),
                InlineKeyboardButton(text='Ні', callback_data=cb_factory(confirm=False).pack()),
            ]
        ]
    )


def group_confirmation() -> InlineKeyboardMarkup:
    return yes_no(GroupConfirmCb)


def open_answer_confirmation() -> InlineKeyboardMarkup:
    return yes_no(OpenConfirmCb)


def teacher_type(teacher: Teacher) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if teacher.type in ('lecture', 'both'):
        builder.row(InlineKeyboardButton(
            text='Лекції',
            callback_data=TeacherTypeCb(teacher_id=teacher.id, teacher_type='lecture').pack(),
        ))
    if teacher.type in ('practice', 'both', ''):
        builder.row(InlineKeyboardButton(
            text='Практики',
            callback_data=TeacherTypeCb(teacher_id=teacher.id, teacher_type='practice').pack(),
        ))
    if teacher.type == 'both':
        builder.row(InlineKeyboardButton(
            text='Лек+Прак',
            callback_data=TeacherTypeCb(teacher_id=teacher.id, teacher_type='both').pack(),
        ))
    return builder.as_markup()


def start_inline_search() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='Обрати викладача', switch_inline_query_current_chat='')]
        ]
    )


def poll_1_5(question_id: int, selected: int | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i in range(1, 6):
        text = f'{i}✅' if selected == i else str(i)
        builder.add(InlineKeyboardButton(
            text=text,
            callback_data=AnswerCb(question_id=question_id, answer=i, fmt='1_5').pack(),
        ))
    builder.adjust(5)
    return builder.as_markup()


def poll_yes_no(question_id: int, selected: int | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for value, label in ((1, 'Так'), (0, 'Ні')):
        text = f'{label}✅' if selected == value else label
        builder.row(InlineKeyboardButton(
            text=text,
            callback_data=AnswerCb(question_id=question_id, answer=value, fmt='yn').pack(),
        ))
    return builder.as_markup()


def question_markup(answer_format: str, question_id: int, selected: int | None = None) -> InlineKeyboardMarkup:
    if answer_format == '1_5':
        return poll_1_5(question_id, selected)
    return poll_yes_no(question_id, selected)
