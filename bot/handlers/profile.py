from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.db import Database
from bot.formatting import format_stats_card
from bot.handlers.guide import build_class_info_text
from bot.keyboards import back_to_menu_kb, class_details_kb, classes_kb, confirm_delete_kb, main_menu_kb, sex_kb
from bot.state import ACTIVE_BATTLES, ACTIVE_PVP
from src.characters import CHARACTER_CLASSES
from src.factories import create_item, create_player

router = Router()


class CreateHero(StatesGroup):
    choosing_sex = State()
    entering_name = State()
    choosing_class = State()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db: Database) -> None:
    if not message.from_user:
        return
    await state.clear()
    ACTIVE_BATTLES.pop(message.from_user.id, None)
    player = await db.load_player(message.from_user.id)
    await db.update_username(message.from_user.id, message.from_user.username)

    if player:
        await message.answer(
            f"С возвращением, <b>{player.name}</b> ({player.unit_class}, ур. {player.lvl})!",
            reply_markup=main_menu_kb(),
            parse_mode="HTML",
        )
    else:
        await state.set_state(CreateHero.choosing_sex)
        await message.answer(
            "Добро пожаловать, дорогой искатель приключений!\nДля начала выбери пол персонажа:",
            reply_markup=sex_kb(),
        )


@router.callback_query(CreateHero.choosing_sex, F.data.startswith("sex:"))
async def process_sex(callback: CallbackQuery, state: FSMContext) -> None:
    if not isinstance(callback.message, Message) or not callback.data:
        return
    sex = callback.data.split(":")[1]
    await state.update_data(sex=sex)
    await state.set_state(CreateHero.entering_name)
    await callback.message.edit_text("Как ты хочешь назвать своего персонажа? (Введи имя в чат)")
    await callback.answer()


@router.message(CreateHero.entering_name)
async def process_name(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    name = message.text.strip().capitalize()
    if not name or len(name) > 20:
        await message.answer("Имя должно быть от 1 до 20 символов. Попробуй ещё раз:")
        return

    await state.update_data(name=name)
    await state.set_state(CreateHero.choosing_class)
    await message.answer(f"Отлично, <b>{name}</b>! Теперь выбери класс:", reply_markup=classes_kb(), parse_mode="HTML")


@router.callback_query(CreateHero.choosing_class, F.data.startswith("class:"))
async def preview_class_on_create(callback: CallbackQuery) -> None:
    if not isinstance(callback.message, Message) or not callback.data:
        return
    class_key = callback.data.split(":")[1]
    text = build_class_info_text(class_key)
    await callback.message.edit_text(
        text,
        reply_markup=class_details_kb(class_key, is_creating=True),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(CreateHero.choosing_class, F.data == "class_back")
async def back_to_class_choice(callback: CallbackQuery, state: FSMContext) -> None:
    if not isinstance(callback.message, Message):
        return
    data = await state.get_data()
    await callback.message.edit_text(
        f"Отлично, <b>{data['name']}</b>! Выбери класс:",
        reply_markup=classes_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(CreateHero.choosing_class, F.data.startswith("class_confirm:"))
async def process_class(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not isinstance(callback.message, Message) or not callback.data:
        return
    class_key = callback.data.split(":")[1]
    data = await state.get_data()

    selected_class = CHARACTER_CLASSES[class_key]
    player = create_player(selected_class, data["name"], data["sex"])
    player.inventory.slots[0] = create_item("healing_potion")

    await db.save_player(callback.from_user.id, player, callback.from_user.username)
    await state.clear()

    hands_name = player.hands.name if player.hands else "Пусто"
    slot_name = player.inventory.slots[0].name if player.inventory.slots[0] else "Пусто"

    await callback.message.edit_text(
        f"Персонаж <b>{player.name}</b> ({player.unit_class}) успешно создан!\n"
        f"В руках: {hands_name}\nВ сумке: {slot_name}",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "menu")
async def show_menu(callback: CallbackQuery, db: Database) -> None:
    if not isinstance(callback.message, Message):
        return
    player = await db.load_player(callback.from_user.id)
    if not player:
        return
    await callback.message.edit_text(
        f"Главное меню — <b>{player.name}</b> (ур. {player.lvl}):",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery, db: Database) -> None:
    if not isinstance(callback.message, Message):
        return
    player = await db.load_player(callback.from_user.id)
    if not player:
        return
    await callback.message.edit_text(
        format_stats_card(player),
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "delete:ask")
async def ask_delete_character(callback: CallbackQuery, db: Database) -> None:
    if not isinstance(callback.message, Message):
        return
    user_id = callback.from_user.id
    if user_id in ACTIVE_PVP or user_id in ACTIVE_BATTLES:
        await callback.answer("Нельзя удалить персонажа во время активного боя!", show_alert=True)
        return

    player = await db.load_player(user_id)
    if not player:
        await callback.answer("Персонаж не найден.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Ты точно хочешь удалить персонажа <b>{player.name}</b> ({player.unit_class}, ур. {player.lvl})?\n"
        f"Весь прогресс, уровень и предметы в инвентаре исчезнут безвозвратно.",
        reply_markup=confirm_delete_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "delete:confirm")
async def confirm_delete_character(callback: CallbackQuery, db: Database) -> None:
    if not isinstance(callback.message, Message):
        return
    user_id = callback.from_user.id
    if user_id in ACTIVE_PVP or user_id in ACTIVE_BATTLES:
        await callback.answer("Нельзя удалить персонажа во время активного боя!", show_alert=True)
        return

    deleted = await db.delete_player(user_id)
    if deleted:
        await callback.message.edit_text("Персонаж успешно удалён.\nЧтобы создать нового героя, нажми /start.")
    else:
        await callback.message.edit_text("Персонаж уже был удалён. Нажми /start для создания нового.")
    await callback.answer()
