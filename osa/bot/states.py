from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    group = State()
    confirm = State()


class Poll(StatesGroup):
    choosing_type = State()
    answering = State()
    confirming_open = State()
