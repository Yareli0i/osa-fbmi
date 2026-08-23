import hashlib
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)

from osa import config
from osa.bot import keyboards, texts
from osa.bot.keyboards import AnswerCb, GroupConfirmCb, OpenConfirmCb, TeacherTypeCb
from osa.bot.states import Poll, Registration
from osa.db import commands

logger = logging.getLogger(__name__)

router = Router()


# --- Загальні команди ---

@router.message(Command('cancel'), StateFilter('*'))
async def cancel_handler(message: Message, state: FSMContext):
    if await state.get_state() is None:
        await message.answer(texts.NOTHING_TO_CANCEL)
    else:
        await state.clear()
        await message.answer(texts.CANCELLED)


@router.message(Command('start'), StateFilter(None))
async def start_handler(message: Message, state: FSMContext):
    user = await commands.get_user_by_tg_id(message.from_user.id)
    if user is not None:
        await message.answer(texts.START_SEARCH, reply_markup=keyboards.start_inline_search())
    else:
        await state.set_state(Registration.group)
        await message.answer(texts.WELCOME_UNREGISTERED)


@router.message(Command('group'), StateFilter(None))
async def change_group_handler(message: Message, state: FSMContext):
    user = await commands.get_user_by_tg_id(message.from_user.id)
    if user is None:
        await state.set_state(Registration.group)
        await message.answer(texts.WELCOME_UNREGISTERED)
        return
    # Група фіксується з першим голосом, інакше можна було б обійти всі групи
    # й оцінити викладачів, яких студент ніколи не мав.
    if await commands.has_any_vote(user.id):
        await message.answer(texts.GROUP_LOCKED)
        return
    group = await commands.get_group(user.group_id) if user.group_id else None
    await state.set_state(Registration.group)
    await message.answer(texts.CHANGE_GROUP.format(group_name=group.name if group else '—'))


@router.message(Command('start', 'list', 'ls', 'start_poll', 'group'), ~StateFilter(None))
async def busy_handler(message: Message):
    await message.answer(
        'Ви зараз проходите опитування або реєстрацію.\n'
        'Натисніть /cancel щоб відмінити поточну дію.'
    )


# --- Реєстрація ---

@router.message(Registration.group, F.text)
async def group_reg_handler(message: Message, state: FSMContext):
    group = await commands.get_group_by_name(message.text)
    if group is None:
        await message.answer(texts.GROUP_NOT_FOUND)
        return
    await state.update_data(group_id=group.id)
    await state.set_state(Registration.confirm)
    await message.answer(
        texts.CONFIRM_GROUP.format(group_name=group.name),
        reply_markup=keyboards.group_confirmation(),
    )


@router.callback_query(GroupConfirmCb.filter(), Registration.confirm)
async def confirm_group_handler(call: CallbackQuery, callback_data: GroupConfirmCb, state: FSMContext):
    await call.message.edit_reply_markup(reply_markup=None)
    if callback_data.confirm:
        data = await state.get_data()
        await state.clear()
        group = await commands.get_group(data['group_id'])
        if await commands.get_user_by_tg_id(call.from_user.id) is None:
            # username свідомо не зберігаємо — опитування анонімне
            await commands.add_user(tg_id=call.from_user.id, group_id=data['group_id'])
            await call.message.answer(texts.REGISTERED)
        else:
            await commands.set_user_group(call.from_user.id, data['group_id'])
            await call.message.answer(texts.GROUP_CHANGED.format(group_name=group.name))
    else:
        await state.set_state(Registration.group)
        await call.message.answer(texts.SEND_GROUP_AGAIN)
    await call.answer()


# --- Пошук викладача (inline) ---

@router.inline_query()
async def teacher_search_handler(inline_query: InlineQuery):
    user = await commands.get_user_by_tg_id(inline_query.from_user.id)
    if user is None or user.group_id is None:
        await inline_query.answer([], cache_time=1, is_personal=True)
        return

    teachers = await commands.search_group_teachers(user.group_id, inline_query.query or '')
    items = [
        InlineQueryResultArticle(
            id=hashlib.md5(teacher.full_name.encode()).hexdigest(),
            title=teacher.full_name,
            input_message_content=InputTextMessageContent(
                message_text=f'/start_poll {teacher.full_name}'
            ),
        )
        for teacher in teachers[:20]
    ]
    await inline_query.answer(items, cache_time=1, is_personal=True)


# --- Початок опитування ---

@router.message(Command('start_poll'), StateFilter(None))
async def start_poll_handler(message: Message, command: CommandObject, state: FSMContext):
    user = await commands.get_user_by_tg_id(message.from_user.id)
    if user is None:
        await message.answer(texts.NOT_REGISTERED)
        return
    if not command.args:
        await message.answer(texts.WRONG_POLL_FORMAT)
        return

    teacher = await commands.get_teacher_by_name(command.args)
    if teacher is None:
        await message.answer(texts.TEACHER_NOT_FOUND)
        return

    group = await commands.get_group(user.group_id) if user.group_id else None
    if group is None or teacher.id not in {t.id for t in group.teachers}:
        await message.answer(texts.TEACHER_NOT_IN_GROUP)
        return

    if await commands.has_voted(user.id, teacher.id):
        await message.answer(texts.ALREADY_VOTED)
        return

    await state.set_state(Poll.choosing_type)
    await state.update_data(teacher_id=teacher.id)

    photo = config.PHOTOS_DIR / f'{teacher.id}.jpg'
    if not photo.exists():
        photo = config.PHOTOS_DIR / 'default.jpg'
    if photo.exists():
        await message.answer_photo(FSInputFile(photo))

    await message.answer(
        texts.CHOOSE_TEACHER_TYPE.format(full_name=teacher.full_name),
        reply_markup=keyboards.teacher_type(teacher),
    )


@router.callback_query(TeacherTypeCb.filter(), Poll.choosing_type)
async def teacher_type_handler(call: CallbackQuery, callback_data: TeacherTypeCb, state: FSMContext):
    data = await state.get_data()
    if callback_data.teacher_id != data.get('teacher_id'):
        await call.answer()
        return

    await call.message.edit_reply_markup(reply_markup=None)
    teacher_type = callback_data.teacher_type
    await call.message.answer(texts.FILLING_AS[teacher_type])
    await call.answer()

    closed = await commands.get_closed_questions(teacher_type)
    open_questions = await commands.get_open_questions()
    await state.update_data(
        teacher_type=teacher_type,
        answers={str(q.id): None for q in closed},
        closed_qids=[q.id for q in closed],
        closed_idx=0,
        open_qids=[q.id for q in open_questions],
        open_idx=0,
        open_answers={},
    )
    await state.set_state(Poll.answering)
    await _send_next_closed_question(call.message, state)


async def _send_next_closed_question(message: Message, state: FSMContext):
    """Питання надсилаються по одному: наступне — після відповіді на поточне."""
    data = await state.get_data()
    closed_qids = data['closed_qids']
    closed_idx = data['closed_idx']

    if closed_idx < len(closed_qids):
        question = await commands.get_question(closed_qids[closed_idx])
        await message.answer(
            f'({closed_idx + 1}/{len(closed_qids)}) {question.question_text}',
            reply_markup=keyboards.question_markup(question.answer_format, question.id),
        )
    else:
        await _send_open_question(message, state)


# --- Закриті питання (кнопки) ---

@router.callback_query(AnswerCb.filter(), StateFilter(Poll.answering, Poll.confirming_open))
async def answer_handler(call: CallbackQuery, callback_data: AnswerCb, state: FSMContext):
    data = await state.get_data()
    answers = data.get('answers', {})
    if str(callback_data.question_id) not in answers:
        await call.answer()
        return

    answers[str(callback_data.question_id)] = callback_data.answer
    await state.update_data(answers=answers)

    fmt = '1_5' if callback_data.fmt == '1_5' else 'yes/no'
    try:
        await call.message.edit_reply_markup(
            reply_markup=keyboards.question_markup(fmt, callback_data.question_id, callback_data.answer)
        )
    except TelegramBadRequest:
        pass  # повторне натискання тієї самої кнопки
    await call.answer()

    # рухаємо чергу далі, лише якщо відповіли на поточне питання
    # (зміна відповіді на попереднє питання чергу не зсуває)
    closed_qids = data.get('closed_qids', [])
    closed_idx = data.get('closed_idx', 0)
    if closed_idx < len(closed_qids) and callback_data.question_id == closed_qids[closed_idx]:
        await state.update_data(closed_idx=closed_idx + 1)
        await _send_next_closed_question(call.message, state)


# --- Відкриті питання ---

async def _send_open_question(message: Message, state: FSMContext):
    data = await state.get_data()
    open_qids = data['open_qids']
    open_idx = data['open_idx']

    if open_idx < len(open_qids):
        question = await commands.get_question(open_qids[open_idx])
        await message.answer(f'{question.question_text}\n\n{texts.SKIP_HINT}')
    else:
        await _finish_poll(message, state)


async def _finish_poll(message: Message, state: FSMContext):
    data = await state.get_data()
    teacher_type = data['teacher_type']
    answers = data['answers']
    open_answers = {qid: text for qid, text in data['open_answers'].items() if text.strip()}

    user = await commands.get_user_by_tg_id(message.chat.id)
    if user is None:
        await state.clear()
        await message.answer(texts.NOT_REGISTERED)
        return

    closed = await commands.get_closed_questions(teacher_type)
    results = {'lecture': {}, 'practice': {}}
    for question in closed:
        answer = answers.get(str(question.id))
        if question.type in ('lecture', 'both') and teacher_type in ('lecture', 'both'):
            results['lecture'][str(question.id)] = answer
        if question.type in ('practice', 'both') and teacher_type in ('practice', 'both'):
            results['practice'][str(question.id)] = answer
    results = {section: qa for section, qa in results.items() if qa}

    saved = False
    try:
        saved = await commands.add_vote(user.id, data['teacher_id'], results, open_answers)
    except Exception:
        logger.exception('Не вдалося зберегти анкету')

    await state.clear()
    if saved:
        await message.answer(texts.POLL_SAVED)
    else:
        await message.answer(texts.POLL_SAVE_ERROR)


def _unanswered_count(data: dict) -> int:
    return sum(1 for answer in data.get('answers', {}).values() if answer is None)


@router.message(Poll.answering, Command('skip'))
async def skip_open_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    if _unanswered_count(data) > 0:
        await message.answer(texts.ANSWER_ALL_FIRST)
        return
    await state.update_data(open_idx=data['open_idx'] + 1)
    await _send_open_question(message, state)


@router.message(Poll.answering, F.text)
async def open_answer_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    if _unanswered_count(data) > 0:
        await message.answer(texts.ANSWER_ALL_FIRST)
        return
    await state.update_data(pending_text=message.text)
    await state.set_state(Poll.confirming_open)
    await message.answer(
        texts.CONFIRM_OPEN_ANSWER.format(answer=message.text),
        reply_markup=keyboards.open_answer_confirmation(),
    )


@router.callback_query(OpenConfirmCb.filter(), Poll.confirming_open)
async def confirm_open_handler(call: CallbackQuery, callback_data: OpenConfirmCb, state: FSMContext):
    await call.message.edit_reply_markup(reply_markup=None)
    await call.answer()

    data = await state.get_data()
    if callback_data.confirm:
        open_answers = data['open_answers']
        open_answers[str(data['open_qids'][data['open_idx']])] = data['pending_text']
        await state.update_data(
            open_answers=open_answers, open_idx=data['open_idx'] + 1, pending_text=None
        )
        await state.set_state(Poll.answering)
        await call.message.answer(texts.ANSWER_ACCEPTED)
        await _send_open_question(call.message, state)
    else:
        await state.set_state(Poll.answering)
        await call.message.answer(texts.ENTER_NEW_ANSWER)


# --- Список викладачів ---

@router.message(Command('list', 'ls'), StateFilter(None))
async def list_handler(message: Message):
    user = await commands.get_user_by_tg_id(message.from_user.id)
    if user is None:
        await message.answer(texts.NOT_REGISTERED)
        return

    group = await commands.get_group(user.group_id) if user.group_id else None
    if group is None or not group.teachers:
        await message.answer(texts.NO_TEACHERS_IN_GROUP)
        return

    names = sorted({t.full_name for t in group.teachers})
    await message.answer(texts.TEACHERS_LIST.format(teachers='\n'.join(names)))


# --- Все інше ---

@router.message(StateFilter(None), F.text)
async def other_msg_handler(message: Message):
    await message.answer(texts.START_SUGGESTION)
