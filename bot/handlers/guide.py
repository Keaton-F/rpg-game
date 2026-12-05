from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards import class_details_kb, guide_classes_kb, guide_menu_kb
from src.characters import CHARACTER_CLASSES, CLASS_DESCRIPTIONS, STARTING_WEAPONS
from src.item_data import ITEM_DATA

router = Router()


def build_class_info_text(class_key: str) -> str:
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


@router.callback_query(F.data == "guide:about")
async def open_guide_about(callback: CallbackQuery) -> None:
    if not isinstance(callback.message, Message):
        return
    about_text = (
        "<b>О БОТЕ И МЕХАНИКАХ ИГРЫ</b>\n\n"
        "Пошаговая дуэльная RPG\n\n"
        "<b>Режимы игры:</b>\n"
        "- <b>В личных сообщениях:</b> создание героя, управление инвентарём и дуэли против ботов (PvE).\n"
        "- <b>В групповых чатах:</b> текстовые PvP-дуэли против других игроков (команда <code>дуэль @username</code>)."
        "\n\n"
        "<b>Объяснение параметров:</b>\n"
        "- <b>Сила</b> влияет на физический урон.\n"
        "- <b>Интеллект</b> влияет на магический урон.\n"
        "- <b>Броня</b> снижает входящий физический урон.\n"
        "- <b>Сопротивление</b> снижает входящий магический урон.\n"
        "- <b>Скорость</b> влияет на уклонение и шанс контратаки.\n"
        "- <b>Навык</b> повышает меткость и шанс критического удара.\n"
        "- <b>Удача</b> даёт небольшой бонус к меткости и криту.\n"
        "- <b>Очки здоровья (ОЗ)</b> показывают текущую живучесть бойца."
    )
    await callback.message.edit_text(
        about_text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="guide")]]
        ),
        parse_mode="HTML",
    )
    await callback.answer()
