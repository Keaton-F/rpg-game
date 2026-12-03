from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from src.characters import CHARACTER_CLASSES
from src.items import Weapon


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Дуэль с ботом (PvE)", callback_data="battle_pve")],
            [InlineKeyboardButton(text="Статистика", callback_data="stats")],
            [InlineKeyboardButton(text="Инвентарь", callback_data="inv:open")],
        ]
    )


def sex_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Мужской", callback_data="sex:male"),
                InlineKeyboardButton(text="Женский", callback_data="sex:female"),
            ]
        ]
    )


def classes_kb() -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for class_key, class_cls in CHARACTER_CLASSES.items():
        ru_name = class_cls("").unit_class
        row.append(InlineKeyboardButton(text=ru_name, callback_data=f"class:{class_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def back_to_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="В меню", callback_data="menu")]]
    )


def battle_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Удар", callback_data="pve:attack"),
                InlineKeyboardButton(text="Инвентарь", callback_data="inv:open"),
            ],
            [
                InlineKeyboardButton(text="Анализ врага", callback_data="pve:analyze"),
                InlineKeyboardButton(text="Побег", callback_data="pve:flee"),
            ],
        ]
    )


def inventory_kb(player) -> InlineKeyboardMarkup:
    buttons = []
    for i, item in enumerate(player.inventory.slots):
        label = f"{i + 1}. {item.name}" if item else f"{i + 1}. [Пусто]"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"inv:slot:{i}")])

    buttons.append([InlineKeyboardButton(text="Закрыть инвентарь", callback_data="inv:close")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def item_details_kb(slot_index: int, item) -> InlineKeyboardMarkup:
    action_text = "🗡 Экипировать" if isinstance(item, Weapon) else "Использовать"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=action_text, callback_data=f"inv:use:{slot_index}")],
            [InlineKeyboardButton(text="Назад к слотам", callback_data="inv:open")],
        ]
    )


def empty_slot_kb(slot_index: int, has_hands: bool) -> InlineKeyboardMarkup:
    buttons = []
    if has_hands:
        buttons.append([InlineKeyboardButton(text="Убрать оружие сюда", callback_data=f"inv:put:{slot_index}")])
    buttons.append([InlineKeyboardButton(text="Назад к слотам", callback_data="inv:open")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
