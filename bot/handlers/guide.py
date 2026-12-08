from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards import (
    class_details_kb,
    guide_classes_kb,
    guide_menu_kb,
    guide_stats_kb,
    guide_weapons_kb,
    stat_details_kb,
    weapon_cat_details_kb,
)
from src.characters import CHARACTER_CLASSES, CLASS_DESCRIPTIONS, STARTING_WEAPONS
from src.guide_data import BOT_COMMANDS_TEXT, STAT_DESCRIPTIONS, build_weapon_category_text
from src.item_data import ITEM_DATA

router = Router()


def build_class_info_text(class_key: str) -> str:
    """Формирует карточку с описанием и базовыми характеристиками выбранного класса."""
    cls = CHARACTER_CLASSES[class_key]
    sample = cls("Герой")
    desc = CLASS_DESCRIPTIONS.get(class_key, "Описание отсутствует.")
    weapon_id = STARTING_WEAPONS.get(class_key)
    weapon_name = str(ITEM_DATA[weapon_id]["name"]) if weapon_id and weapon_id in ITEM_DATA else "Нет"

    return (
        f"<b>Класс: {sample.unit_class}</b>\n\n"
        f"<i>{desc}</i>\n\n"
        f"<b>Базовые характеристики:</b>\n"
        f"ОЗ: {sample.max_health} | Сила: {sample.strength} | Инт: {sample.intelligence}\n"
        f"Броня: {sample.armor} | Сопр: {sample.resistance}\n"
        f"Скор: {sample.speed} | Навык: {sample.skill}\n"
        f"Удача: {sample.luck} | Конст: {sample.constitution}\n"
        f"Стартовое оружие: <b>{weapon_name}</b>"
    )


@router.callback_query(F.data == "guide")
async def open_guide(callback: CallbackQuery) -> None:
    """Открывает главное меню справочника."""
    if not isinstance(callback.message, Message):
        return
    await callback.message.edit_text(
        "<b>СПРАВОЧНИК</b>\nВыбери интересующий раздел:",
        reply_markup=guide_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "guide:classes")
async def open_guide_classes(callback: CallbackQuery) -> None:
    """Показывает список доступных игровых классов."""
    if not isinstance(callback.message, Message):
        return
    await callback.message.edit_text(
        "<b>КЛАССЫ ПЕРСОНАЖЕЙ</b>\nНажми на класс, чтобы посмотреть его описание и базовые характеристики:",
        reply_markup=guide_classes_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("guide:class:"))
async def open_guide_class_details(callback: CallbackQuery) -> None:
    """Показывает подробную информацию о выбранном классе."""
    if not isinstance(callback.message, Message) or not callback.data:
        return
    class_key = callback.data.split(":")[2]
    text = build_class_info_text(class_key)
    await callback.message.edit_text(
        text,
        reply_markup=class_details_kb(class_key, is_creating=False),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "guide:stats")
async def open_guide_stats(callback: CallbackQuery) -> None:
    """Показывает краткое пояснение о параметрах и кнопки выбора каждой характеристики."""
    if not isinstance(callback.message, Message):
        return
    await callback.message.edit_text(
        "<b>ХАРАКТЕРИСТИКИ ПЕРСОНАЖА</b>\n\n"
        "Каждый боец обладает набором параметров, которые определяют его силу в атаке, "
        "защиту, меткость и скорость реакции. Нажми на характеристику, чтобы узнать подробности:",
        reply_markup=guide_stats_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("guide:stat:"))
async def open_guide_stat_details(callback: CallbackQuery) -> None:
    """Показывает подробное описание выбранной характеристики."""
    if not isinstance(callback.message, Message) or not callback.data:
        return
    stat_key = callback.data.split(":")[2]
    stat_info = STAT_DESCRIPTIONS.get(stat_key)
    if not stat_info:
        return

    text = f"<b>{stat_info['name']}</b>\n\n{stat_info['description']}"
    await callback.message.edit_text(
        text,
        reply_markup=stat_details_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "guide:commands")
async def open_guide_commands(callback: CallbackQuery) -> None:
    """Показывает список всех команд бота в ЛС и групповых чатах."""
    if not isinstance(callback.message, Message):
        return
    await callback.message.edit_text(
        BOT_COMMANDS_TEXT,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="guide")]]
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("help"))
async def cmd_help_private(message: Message) -> None:
    """Отправляет список команд бота по команде /help в личных сообщениях."""
    await message.answer(BOT_COMMANDS_TEXT, parse_mode="HTML")


@router.callback_query(F.data == "guide:about")
async def open_guide_about(callback: CallbackQuery) -> None:
    """Показывает общую информацию о проекте и его создателе."""
    if not isinstance(callback.message, Message):
        return
    about_text = (
        "<b>О БОТЕ</b>\n\n"
        "Этот бот представляет собой пошаговую текстовую RPG-игру с тактической боевой системой, "
        "прокачкой персонажей и дуэлями между игроками.\n\n"
        "<b>Автор проекта:</b> @K91_F\n"
        "Проект создан с любовью к классическим тактическим ролевым играм и постоянно развивается."
    )
    await callback.message.edit_text(
        about_text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="guide")]]
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "guide:weapons")
async def open_guide_weapons(callback: CallbackQuery) -> None:
    """Показывает вводное описание категорий оружия и кнопки выбора каждой категории."""
    if not isinstance(callback.message, Message):
        return
    await callback.message.edit_text(
        "<b>КАТЕГОРИИ ОРУЖИЯ</b>\n\n"
        "Всё оружие в игре разделено по типам и специализациям. Бойцы могут свободно владеть оружием "
        "своей категории, с трудом (со штрафом к меткости) использовать смежное оружие своего типа боя, "
        "и вовсе не способны применять чуждую им стихию или стрелковое снаряжение.\n\n"
        "Также учитывай <b>вес оружия</b>: если он превышает телосложение героя, разница снизит Скорость и Навык.\n\n"
        "Выбери категорию, чтобы посмотреть список оружия:",
        reply_markup=guide_weapons_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("guide:weapon_cat:"))
async def open_guide_weapon_cat_details(callback: CallbackQuery) -> None:
    """Показывает подробную информацию о выбранной категории оружия."""
    if not isinstance(callback.message, Message) or not callback.data:
        return
    cat_key = callback.data.split(":")[2]
    text = build_weapon_category_text(cat_key)
    await callback.message.edit_text(
        text,
        reply_markup=weapon_cat_details_kb(),
        parse_mode="HTML",
    )
    await callback.answer()
