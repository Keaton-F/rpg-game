from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db import Database
from bot.state import ACTIVE_BATTLES
from src.factories import create_item
from src.guide_data import WEAPON_CATEGORIES_DATA
from src.item_data import ITEM_DATA
from src.items import Weapon

router = Router()


def shop_categories_kb() -> InlineKeyboardMarkup:
    """Возвращает клавиатуру разделов магазина (категории оружия + расходники)."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for cat_key, cat_info in WEAPON_CATEGORIES_DATA.items():
        row.append(InlineKeyboardButton(text=cat_info["name"], callback_data=f"shop:cat:{cat_key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []

    row.append(InlineKeyboardButton(text="Расходники", callback_data="shop:cat:consumables"))
    buttons.append(row)
    buttons.append([InlineKeyboardButton(text="В меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def shop_items_kb(category_key: str) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру товаров выбранной категории магазина с указанием цены."""
    buttons: list[list[InlineKeyboardButton]] = []

    for item_id, item_info in ITEM_DATA.items():
        if category_key == "consumables":
            if item_info.get("type") == "item":
                label = f"{item_info['name']} — {item_info['price']} зол."
                buttons.append([InlineKeyboardButton(text=label, callback_data=f"shop:item:{item_id}")])
        else:
            if item_info.get("type") == "weapon" and item_info.get("category") == category_key:
                label = f"{item_info['name']} — {item_info['price']} зол."
                buttons.append([InlineKeyboardButton(text=label, callback_data=f"shop:item:{item_id}")])

    buttons.append([InlineKeyboardButton(text="Назад к разделам", callback_data="shop:open")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def shop_confirm_kb(item_id: str, category_key: str, price: int) -> InlineKeyboardMarkup:
    """Возвращает клавиатуру подтверждения покупки товара."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"Купить за {price} зол.", callback_data=f"shop:buy:{item_id}")],
            [InlineKeyboardButton(text="Назад к товарам", callback_data=f"shop:cat:{category_key}")],
        ]
    )


@router.callback_query(F.data == "shop:open")
async def open_shop(callback: CallbackQuery, db: Database) -> None:
    """Открывает главное меню магазина с балансом золота игрока."""
    if not isinstance(callback.message, Message):
        return

    user_id = callback.from_user.id
    if user_id in ACTIVE_BATTLES:
        await callback.answer("Нельзя заходить в магазин во время боя!", show_alert=True)
        return

    player = await db.load_player(user_id)
    if not player:
        return

    await callback.message.edit_text(
        f"<b>МАГАЗИН СНАРЯЖЕНИЯ</b>\n"
        f"Твой баланс: <b>{player.inventory.currency}</b> золота.\n\n"
        f"Выбери раздел товаров:",
        reply_markup=shop_categories_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:cat:"))
async def open_shop_category(callback: CallbackQuery, db: Database) -> None:
    """Показывает список товаров выбранной категории магазина."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    cat_key = callback.data.split(":")[2]
    player = await db.load_player(callback.from_user.id)
    if not player:
        return

    if cat_key == "consumables":
        title = "Расходники"
        short_desc = "Зелья для восстановления здоровья прямо во время сражения."
    else:
        cat_info = WEAPON_CATEGORIES_DATA[cat_key]
        title = cat_info["name"]
        short_desc = cat_info["description"]

    await callback.message.edit_text(
        f"<b>Раздел: {title}</b>\n"
        f"<i>{short_desc}</i>\n\n"
        f"Твой баланс: <b>{player.inventory.currency}</b> золота.\n"
        f"Выбери товар для просмотра:",
        reply_markup=shop_items_kb(cat_key),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:item:"))
async def preview_shop_item(callback: CallbackQuery, db: Database) -> None:
    """Показывает карточку товара с кратким описанием, предупреждением о штрафах и подтверждением покупки."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    item_id = callback.data.split(":")[2]
    player = await db.load_player(callback.from_user.id)
    if not player or item_id not in ITEM_DATA:
        return

    item = create_item(item_id)
    cat_key = item.category if isinstance(item, Weapon) else "consumables"

    lines = [
        "<b>ПОДТВЕРЖДЕНИЕ ПОКУПКИ</b>\n",
        f"Товар: <b>{item.name}</b>",
        f"Цена: <b>{item.price}</b> золота (у тебя: {player.inventory.currency})",
        f"Прочность: {item.max_durability}",
    ]

    if isinstance(item, Weapon):
        dmg_type = "Магический" if item.damage_type == "magical" else "Физический"
        cat_info = WEAPON_CATEGORIES_DATA.get(item.category, {})
        cat_name = cat_info.get("name", item.category)
        cat_short = cat_info.get("description", "")

        lines.append(f"Категория: {cat_name} (<i>{cat_short}</i>)")
        lines.append(f"Урон: {item.damage} | Вес: {item.weight} | Тип: {dmg_type}")
        if item.lifesteal > 0:
            lines.append(f"Эффект: Похищение здоровья ({int(item.lifesteal * 100)}%)")

        can_equip, reason = player.can_equip_weapon(item)
        if not can_equip:
            lines.append(f"\n<b>Внимание:</b> {reason}")
        else:
            warnings = []
            if item.category not in player.specialties:
                warnings.append("чужая специализация (-15% к меткости)")
            overweight = max(item.weight - player.constitution, 0)
            if overweight > 0:
                warnings.append(f"перевес (-{overweight} к Скорости и Навыку)")
            if warnings:
                lines.append(f"\n<b>Внимание (штрафы):</b> {', '.join(warnings)}")

    lines.append(f"\n<i>{item.description}</i>")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=shop_confirm_kb(item_id, cat_key, item.price),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("shop:buy:"))
async def buy_shop_item(callback: CallbackQuery, db: Database) -> None:
    """Проверяет баланс и свободное место в инвентаре, списывает золото и выдаёт купленный товар."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    user_id = callback.from_user.id
    item_id = callback.data.split(":")[2]
    player = await db.load_player(user_id)
    if not player or item_id not in ITEM_DATA:
        return

    new_item = create_item(item_id)

    if player.inventory.currency < new_item.price:
        await callback.answer(
            f"Недостаточно золота! Нужно {new_item.price}, у тебя {player.inventory.currency}.",
            show_alert=True,
        )
        return

    free_slot = None
    for i, slot in enumerate(player.inventory.slots):
        if slot is None:
            free_slot = i
            break

    if free_slot is None:
        await callback.answer("В инвентаре нет свободных ячеек! Сначала продай что-нибудь.", show_alert=True)
        return

    player.inventory.currency -= new_item.price
    player.inventory.slots[free_slot] = new_item
    await db.save_player(user_id, player)

    await callback.answer(f"Куплено: {new_item.name} (-{new_item.price} зол.)!")
    await open_shop(callback, db)
