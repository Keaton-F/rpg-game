from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.characters import BASE_CHARACTER_CLASSES, PROMOTED_CHARACTER_CLASSES
from src.guide_data import STAT_DESCRIPTIONS, WEAPON_CATEGORIES_DATA
from src.items import Weapon


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Дуэль с ботом (PvE)", callback_data="battle_pve")],
            [InlineKeyboardButton(text="Статистика", callback_data="stats")],
            [InlineKeyboardButton(text="Инвентарь", callback_data="inv:open")],
            [InlineKeyboardButton(text="Магазин", callback_data="shop:open")],
            [InlineKeyboardButton(text="Справочник", callback_data="guide")],
            [InlineKeyboardButton(text="Удалить персонажа", callback_data="delete:ask")],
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
    for class_key, class_cls in BASE_CHARACTER_CLASSES.items():
        ru_name = class_cls("").unit_class
        row.append(InlineKeyboardButton(text=ru_name, callback_data=f"class:{class_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def back_to_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="В меню", callback_data="menu")]])


def battle_kb(can_ranged_shot: bool = False, sniper_only_ranged: bool = False) -> InlineKeyboardMarkup:
    if sniper_only_ranged:
        attack_row = [InlineKeyboardButton(text="Выстрел", callback_data="pve:ranged")]
    else:
        attack_row = [InlineKeyboardButton(text="Удар", callback_data="pve:attack")]
        if can_ranged_shot:
            attack_row.append(InlineKeyboardButton(text="Выстрел", callback_data="pve:ranged"))
    attack_row.append(InlineKeyboardButton(text="Инвентарь", callback_data="inv:open"))

    return InlineKeyboardMarkup(
        inline_keyboard=[
            attack_row,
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


def item_details_kb(slot_index: int, item, in_battle: bool = False) -> InlineKeyboardMarkup:
    action_text = "🗡 Экипировать" if isinstance(item, Weapon) else "Использовать"
    buttons = [[InlineKeyboardButton(text=action_text, callback_data=f"inv:use:{slot_index}")]]

    if not in_battle:
        sell_price = item.get_sell_price()
        buttons.append(
            [InlineKeyboardButton(text=f"Продать (+{sell_price} зол.)", callback_data=f"inv:sell:{slot_index}")]
        )

    buttons.append([InlineKeyboardButton(text="Назад к слотам", callback_data="inv:open")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def empty_slot_kb(slot_index: int, has_hands: bool) -> InlineKeyboardMarkup:
    buttons = []
    if has_hands:
        buttons.append([InlineKeyboardButton(text="Убрать оружие сюда", callback_data=f"inv:put:{slot_index}")])
    buttons.append([InlineKeyboardButton(text="Назад к слотам", callback_data="inv:open")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_delete_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, удалить навсегда", callback_data="delete:confirm")],
            [InlineKeyboardButton(text="Отмена", callback_data="menu")],
        ]
    )


def guide_menu_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру главного меню справочника."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Классы", callback_data="guide:classes"),
                InlineKeyboardButton(text="Характеристики", callback_data="guide:stats"),
            ],
            [
                InlineKeyboardButton(text="Оружие", callback_data="guide:weapons"),
                InlineKeyboardButton(text="Команды бота", callback_data="guide:commands"),
            ],
            [
                InlineKeyboardButton(text="О боте", callback_data="guide:about"),
                InlineKeyboardButton(text="В меню", callback_data="menu"),
            ],
        ]
    )


def guide_classes_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора категории классов (Базовые / Продвинутые)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Базовые классы", callback_data="guide:tier:base"),
                InlineKeyboardButton(text="Продвинутые классы", callback_data="guide:tier:promoted"),
            ],
            [InlineKeyboardButton(text="Назад", callback_data="guide")],
        ]
    )


def guide_classes_list_kb(tier: str = "base") -> InlineKeyboardMarkup:
    """Возвращает клавиатуру со списком классов выбранного ранга."""
    source = PROMOTED_CHARACTER_CLASSES if tier == "promoted" else BASE_CHARACTER_CLASSES
    buttons = []
    row = []
    for class_key, class_cls in source.items():
        ru_name = class_cls("").unit_class
        row.append(InlineKeyboardButton(text=ru_name, callback_data=f"guide:class:{class_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="Назад", callback_data="guide:classes")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def guide_stats_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру со списком всех игровых характеристик."""
    buttons = []
    row = []
    for stat_key, stat_info in STAT_DESCRIPTIONS.items():
        row.append(InlineKeyboardButton(text=stat_info["name"], callback_data=f"guide:stat:{stat_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="Назад", callback_data="guide")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def stat_details_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру возврата из описания характеристики к их списку."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Назад к характеристикам", callback_data="guide:stats")],
        ]
    )


def class_details_kb(class_key: str, is_creating: bool) -> InlineKeyboardMarkup:
    if is_creating:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Подтвердить выбор", callback_data=f"class_confirm:{class_key}")],
                [InlineKeyboardButton(text="Назад к выбору класса", callback_data="class_back")],
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Назад к классам", callback_data="guide:classes")],
        ]
    )


def guide_weapons_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру со списком всех категорий оружия."""
    buttons = []
    row = []
    for cat_key, cat_info in WEAPON_CATEGORIES_DATA.items():
        row.append(InlineKeyboardButton(text=cat_info["name"], callback_data=f"guide:weapon_cat:{cat_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="Назад", callback_data="guide")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def weapon_cat_details_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру возврата из описания категории оружия к их списку."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Назад к категориям оружия", callback_data="guide:weapons")],
        ]
    )


def promotion_choices_kb(slot_index: int, target_keys: list[str]) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру выбора одного из доступных продвинутых классов."""
    buttons = []
    for key in target_keys:
        ru_name = PROMOTED_CHARACTER_CLASSES[key]("").unit_class
        buttons.append([InlineKeyboardButton(text=ru_name, callback_data=f"promote:preview:{slot_index}:{key}")])
    buttons.append([InlineKeyboardButton(text="Отмена", callback_data="inv:open")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def promotion_confirm_kb(slot_index: int, target_key: str) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру подтверждения перехода в выбранный продвинутый класс."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Подтвердить возвышение", callback_data=f"promote:confirm:{slot_index}:{target_key}"
                )
            ],
            [InlineKeyboardButton(text="Назад к выбору", callback_data=f"inv:use:{slot_index}")],
        ]
    )
