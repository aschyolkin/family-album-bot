from aiogram.fsm.state import State, StatesGroup


class EditCaption(StatesGroup):
    waiting_text = State()

class EditDate(StatesGroup):
    waiting_date = State()
