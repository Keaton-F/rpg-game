from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.db import Database
from bot.formatting import STAT_LABELS
from bot.handlers.guide import build_class_info_text
from bot.handlers.profile import show_menu
from bot.handlers.pve import (
    battle_kb,
    can_use_ranged_shot,
    finish_pve_turn_after_enemy,
    format_battle_hud,
    is_sniper_ranged,
)
from bot.keyboards import (
    back_to_menu_kb,
    empty_slot_kb,
    inventory_kb,
    item_details_kb,
    promotion_choices_kb,
    promotion_confirm_kb,
)
from bot.state import ACTIVE_BATTLES
from src.characters import Character
from src.class_data import CLASS_DATA
from src.guide_data import WEAPON_CATEGORIES_DATA
from src.items import Weapon

router = Router()

STAT_SHORT_NAMES = dict(STAT_LABELS)


async def get_current_player(user_id: int, db: Database) -> Character | None:
    """Возвращает объект персонажа из активного PvE-боя или загружает его из БД."""
    if user_id in ACTIVE_BATTLES:
        player: Character = ACTIVE_BATTLES[user_id]["player"]
        return player
    return await db.load_player(user_id)


@router.callback_query(F.data == "inv:open")
async def open_inventory(callback: CallbackQuery, db: Database) -> None:
    """Открывает список слотов инвентаря персонажа."""
    if not isinstance(callback.message, Message):
        return

    player = await get_current_player(callback.from_user.id, db)
    if not player:
        return

    hands = player.hands.name if player.hands else "Пусто"
    text = (
        f"<b>ИНВЕНТАРЬ</b>\n"
        f"ОЗ: {player.health}/{player.max_health}\n"
        f"В руках: <b>{hands}</b>\n"
        f"Деньги: {player.inventory.currency}\n\n"
        f"Выбери ячейку:"
    )
    await callback.message.edit_text(text, reply_markup=inventory_kb(player), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("inv:slot:"))
async def inspect_slot(callback: CallbackQuery, db: Database) -> None:
    """Показывает подробную информацию о предмете в выбранном слоте."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    slot_index = int(callback.data.split(":")[2])
    player = await get_current_player(callback.from_user.id, db)
    if not player:
        return

    item = player.inventory.slots[slot_index]

    if item is None:
        hands_name = player.hands.name if player.hands else "Пусто"
        await callback.message.edit_text(
            f"Ячейка №{slot_index + 1} пуста.\nВ руках: <b>{hands_name}</b>",
            reply_markup=empty_slot_kb(slot_index, player.hands is not None),
            parse_mode="HTML",
        )
    else:
        details = f"<b>{item.name}</b>\nПрочность: {item.durability}/{item.max_durability}\n"
        if isinstance(item, Weapon):
            dmg_type = "Магический" if item.damage_type == "magical" else "Физический"
            cat_name = WEAPON_CATEGORIES_DATA.get(item.category, {}).get("name", item.category)
            details += f"Категория: {cat_name}\nУрон: {item.damage} | Вес: {item.weight} | Тип: {dmg_type}\n"
            if item.lifesteal > 0:
                details += f"Эффект: Похищение здоровья ({int(item.lifesteal * 100)}%)\n"

            can_equip, reason = player.can_equip_weapon(item)
            if not can_equip:
                details += f"\n<b>Недоступно:</b> {reason}\n"
            else:
                warnings = []
                if item.category not in player.specialties:
                    warnings.append("чужая специализация (-15% к меткости)")
                overweight = max(item.weight - player.constitution, 0)
                if overweight > 0:
                    warnings.append(f"перевес (-{overweight} к Скорости и Навыку)")
                if warnings:
                    details += f"\n<b>Штрафы при ношении:</b> {', '.join(warnings)}\n"
        else:
            details += f"\n<i>{item.description}</i>\n"

        in_battle = callback.from_user.id in ACTIVE_BATTLES
        await callback.message.edit_text(
            details,
            reply_markup=item_details_kb(slot_index, item, in_battle=in_battle),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("inv:put:"))
async def put_weapon_in_slot(callback: CallbackQuery, db: Database) -> None:
    """Убирает текущее оружие из рук в выбранный пустой слот инвентаря."""
    if not callback.data:
        return

    user_id = callback.from_user.id
    slot_index = int(callback.data.split(":")[2])
    player = await get_current_player(user_id, db)
    if not player:
        return

    if player.hands is None:
        await callback.answer("В руках пусто!", show_alert=True)
        return

    weapon_name = player.hands.name
    player.inventory.slots[slot_index] = player.hands
    player.hands = None

    if user_id in ACTIVE_BATTLES:
        ACTIVE_BATTLES[user_id]["inv_action"] = True
    else:
        await db.save_player(user_id, player)

    await callback.answer(f"«{weapon_name}» убрано в слот {slot_index + 1}.")
    await open_inventory(callback, db)


@router.callback_query(F.data.startswith("inv:use:"))
async def use_or_equip_slot(callback: CallbackQuery, db: Database) -> None:
    """Экипирует оружие, активирует Печать Мастера или использует расходник."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    user_id = callback.from_user.id
    slot_index = int(callback.data.split(":")[2])
    in_battle = user_id in ACTIVE_BATTLES
    player = await get_current_player(user_id, db)
    if not player:
        return

    item = player.inventory.slots[slot_index]
    if item is None:
        await callback.answer("Слот пуст!", show_alert=True)
        return

    if isinstance(item, Weapon):
        can_equip, reason = player.can_equip_weapon(item)
        if not can_equip:
            await callback.answer(reason, show_alert=True)
            return

        player.inventory.slots[slot_index] = player.hands
        player.hands = item

        if in_battle:
            ACTIVE_BATTLES[user_id]["inv_action"] = True
        else:
            await db.save_player(user_id, player)

        await callback.answer(f"Экипировано: {item.name}")
        await open_inventory(callback, db)
        return

    if item.item_id == "master_seal":
        if in_battle:
            await callback.answer("Печать Мастера можно использовать только вне боя!", show_alert=True)
            return

        can_prom, reason = player.can_promote()
        if not can_prom:
            await callback.answer(reason, show_alert=True)
            return

        options: list[str] = CLASS_DATA[player.__class__.__name__]["promotes_to"]
        await callback.message.edit_text(
            f"<b>ВОЗВЫШЕНИЕ КЛАССА</b>\n\n"
            f"Герой <b>{player.name}</b> ({player.unit_class}, ур. {player.lvl}) готов к переходу!\n"
            f"Выбери продвинутый класс (уровень сбросится до 1-го, а характеристики получат прибавку):",
            reply_markup=promotion_choices_kb(slot_index, options),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    if item.heal is not None:
        if player.health >= player.max_health:
            await callback.answer("Здоровье уже на максимуме!", show_alert=True)
            return

        old_hp = player.health
        player.health = min(player.health + item.heal, player.max_health)
        restored = player.health - old_hp

        item.use()
        if item.durability == 0:
            player.inventory.slots[slot_index] = None

        use_msg = f"{player.name} использует <b>{item.name}</b> и восстанавливает {restored} ОЗ!"

        if in_battle:
            battle = ACTIVE_BATTLES[user_id]
            battle["inv_action"] = False
            await callback.answer(f"+{restored} ОЗ!")
            await finish_pve_turn_after_enemy(callback, db, battle, [use_msg])
        else:
            await db.save_player(user_id, player)
            await callback.answer(f"Восстановлено {restored} ОЗ!")
            await open_inventory(callback, db)


@router.callback_query(F.data.startswith("promote:preview:"))
async def preview_promotion_class(callback: CallbackQuery) -> None:
    """Показывает карточку выбранного старшего класса перед подтверждением возвышения."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    parts = callback.data.split(":")
    slot_index = int(parts[2])
    target_key = parts[3]

    text = build_class_info_text(target_key)
    await callback.message.edit_text(
        text,
        reply_markup=promotion_confirm_kb(slot_index, target_key),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("promote:confirm:"))
async def confirm_promotion_class(callback: CallbackQuery, db: Database) -> None:
    """Выполняет продвижение класса, расходует Печать Мастера и сохраняет героя в БД."""
    if not isinstance(callback.message, Message) or not callback.data:
        return

    user_id = callback.from_user.id
    if user_id in ACTIVE_BATTLES:
        await callback.answer("Нельзя проводить возвышение во время боя!", show_alert=True)
        return

    parts = callback.data.split(":")
    slot_index = int(parts[2])
    target_key = parts[3]

    player = await db.load_player(user_id)
    if not player:
        return

    seal = player.inventory.slots[slot_index]
    if seal is None or seal.item_id != "master_seal":
        await callback.answer("Печать Мастера не найдена в выбранном слоте!", show_alert=True)
        return

    can_prom, reason = player.can_promote()
    if not can_prom:
        await callback.answer(reason, show_alert=True)
        return

    old_class = player.unit_class
    old_lvl = player.lvl
    gains = player.promote(target_key)
    player.inventory.slots[slot_index] = None
    await db.save_player(user_id, player)

    bonus_lines = [f"• {STAT_SHORT_NAMES.get(st, st)}: <b>+{val}</b>" for st, val in gains.items() if val > 0]
    bonuses_text = "\n".join(bonus_lines) if bonus_lines else "Нет"

    await callback.message.edit_text(
        f"<b>ВОЗВЫШЕНИЕ СВЕРШИЛОСЬ!</b>\n\n"
        f"<b>{player.name}</b> переходит из класса «{old_class}» (ур. {old_lvl}) "
        f"в продвинутый класс <b>«{player.unit_class}»</b> (ур. 1)!\n\n"
        f"<b>Полученные бонусы:</b>\n{bonuses_text}",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer("Поздравляем с возвышением!")


@router.callback_query(F.data == "inv:close")
async def close_inventory(callback: CallbackQuery, db: Database) -> None:
    """Закрывает инвентарь: возвращает в меню, сохраняет ход всаднику или передаёт ход противнику."""
    if not isinstance(callback.message, Message):
        return

    user_id = callback.from_user.id
    if user_id not in ACTIVE_BATTLES:
        await show_menu(callback, db)
        return

    battle = ACTIVE_BATTLES[user_id]
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    if battle.get("inv_action"):
        battle["inv_action"] = False
        hands = player.hands.name if player.hands else "голые руки"
        if player.is_mounted:
            await callback.message.edit_text(
                format_battle_hud(
                    player,
                    enemy,
                    f"<b>{player.name}</b> на скаку меняет снаряжение (в руках: <b>{hands}</b>). Ход сохраняется!",
                ),
                reply_markup=battle_kb(can_use_ranged_shot(player), is_sniper_ranged(player)),
                parse_mode="HTML",
            )
        else:
            await finish_pve_turn_after_enemy(
                callback, db, battle, [f"{player.name} меняет снаряжение (в руках: <b>{hands}</b>)."]
            )
    else:
        await callback.message.edit_text(
            format_battle_hud(player, enemy, "Ты закрыл инвентарь. Твой ход!"),
            reply_markup=battle_kb(can_use_ranged_shot(player), is_sniper_ranged(player)),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("inv:sell:"))
async def sell_inventory_slot(callback: CallbackQuery, db: Database) -> None:
    """Продаёт предмет из выбранного слота инвентаря (вне боя) с учётом налога 20% и прочности."""
    if not callback.data:
        return

    user_id = callback.from_user.id
    if user_id in ACTIVE_BATTLES:
        await callback.answer("Нельзя продавать предметы во время боя!", show_alert=True)
        return

    slot_index = int(callback.data.split(":")[2])
    player = await db.load_player(user_id)
    if not player:
        return

    item = player.inventory.slots[slot_index]
    if item is None:
        await callback.answer("Слот уже пуст!", show_alert=True)
        return

    sell_price = item.get_sell_price()
    item_name = item.name

    player.inventory.slots[slot_index] = None
    player.inventory.currency += sell_price
    await db.save_player(user_id, player)

    await callback.answer(f"Продано: {item_name} (+{sell_price} зол.)")
    await open_inventory(callback, db)
