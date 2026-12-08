from aiogram import F, Router
from aiogram.types import Message

from bot.db import Database
from bot.group_pvp.helpers import format_pvp_hud, get_duel_actors
from bot.state import ACTIVE_PVP
from src.items import Weapon

router = Router()


@router.message(F.text.lower() == "инвентарь")
async def pvp_inventory(message: Message, db: Database) -> None:
    """Открывает инвентарь игрока во время его хода в групповой дуэли."""
    if not message.from_user:
        return

    user_id = message.from_user.id
    await db.update_username(user_id, message.from_user.username)

    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["chat_id"] != message.chat.id:
        await message.reply(
            "Открывать инвентарь и управлять снаряжением вне дуэли можно только в личных сообщениях с ботом."
        )
        return

    if duel["turn"] != user_id:
        await message.reply("Инвентарь в дуэли можно открыть только в свой ход.")
        return

    duel["in_inventory"] = True
    player, _, _ = get_duel_actors(duel, user_id)
    hands = player.hands.name if player.hands else "Пусто"

    lines = [
        f"<b>ИНВЕНТАРЬ ({player.name})</b>",
        f"ОЗ: {player.health}/{player.max_health} | В руках: <b>{hands}</b>\n",
    ]
    for i, item in enumerate(player.inventory.slots, start=1):
        lines.append(f"{i}. {item.name if item else '[Пусто]'}")

    lines.append(
        "\n<i>Команды:</i>\n"
        "- <code>слот (номер_слота)</code> — экипировать или использовать\n"
        "- <code>убрать (номер_слота)</code> — убрать оружие из рук в пустой слот\n"
        "- <code>закрыть</code> — выйти из инвентаря"
    )
    await message.reply("\n".join(lines), parse_mode="HTML")


@router.message(F.text.lower().startswith("слот "))
async def pvp_use_slot(message: Message) -> None:
    """Экипирует оружие или применяет расходник из выбранного слота в групповой дуэли."""
    if not message.from_user or not message.text:
        return

    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["turn"] != user_id or not duel["in_inventory"]:
        return

    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit() or not (1 <= int(parts[1]) <= 5):
        await message.reply("Укажи номер слота от 1 до 5. Пример: <code>слот 1</code>", parse_mode="HTML")
        return

    slot_idx = int(parts[1]) - 1
    player, _, enemy_id = get_duel_actors(duel, user_id)
    item = player.inventory.slots[slot_idx]

    if item is None:
        await message.reply(f"Слот №{slot_idx + 1} пуст.")
        return

    if isinstance(item, Weapon):
        can_equip, reason = player.can_equip_weapon(item)
        if not can_equip:
            await message.reply(reason)
            return

        player.inventory.slots[slot_idx] = player.hands
        player.hands = item
        duel["inv_action"] = True
        await message.reply(
            f"Экипировано: <b>{item.name}</b>.\n"
            f"Можешь выбрать другой слот или написать <b>закрыть</b> (ход перейдёт сопернику).",
            parse_mode="HTML",
        )
        return

    if item.heal is not None:
        if player.health >= player.max_health:
            await message.reply("Здоровье уже на максимуме.")
            return

        old_hp = player.health
        player.health = min(player.health + item.heal, player.max_health)
        restored = player.health - old_hp
        item.use()
        if item.durability == 0:
            player.inventory.slots[slot_idx] = None

        duel["in_inventory"] = False
        duel["inv_action"] = False
        duel["turn"] = enemy_id

        log = f"<b>{player.name}</b> использует <b>{item.name}</b> и восстанавливает {restored} ОЗ."
        await message.answer(format_pvp_hud(duel, log), parse_mode="HTML")


@router.message(F.text.lower().startswith("убрать "))
async def pvp_put_weapon(message: Message) -> None:
    """Убирает оружие из рук в пустой слот инвентаря во время дуэли."""
    if not message.from_user or not message.text:
        return

    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["turn"] != user_id or not duel["in_inventory"]:
        return

    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit() or not (1 <= int(parts[1]) <= 5):
        await message.reply("Укажи пустой слот от 1 до 5. Пример: <code>убрать 2</code>", parse_mode="HTML")
        return

    slot_idx = int(parts[1]) - 1
    player, _, _ = get_duel_actors(duel, user_id)

    if player.hands is None:
        await message.reply("В руках ничего нет.")
        return
    if player.inventory.slots[slot_idx] is not None:
        await message.reply(f"Слот №{slot_idx + 1} уже занят.")
        return

    weapon_name = player.hands.name
    player.inventory.slots[slot_idx] = player.hands
    player.hands = None
    duel["inv_action"] = True

    await message.reply(
        f"«{weapon_name}» убрано в слот №{slot_idx + 1}. Напиши <b>закрыть</b>, когда закончишь.",
        parse_mode="HTML",
    )


@router.message(F.text.lower().in_({"закрыть", "готово"}))
async def pvp_close_inventory(message: Message) -> None:
    """Закрывает инвентарь в дуэли и передаёт ход сопернику, если было изменено снаряжение."""
    if not message.from_user:
        return

    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["turn"] != user_id or not duel["in_inventory"]:
        return

    player, _, enemy_id = get_duel_actors(duel, user_id)
    duel["in_inventory"] = False

    if duel["inv_action"]:
        duel["inv_action"] = False
        hands = player.hands.name if player.hands else "голые руки"
        if player.is_mounted:
            await message.answer(
                format_pvp_hud(
                    duel,
                    f"<b>{player.name}</b> на скаку меняет снаряжение (в руках: <b>{hands}</b>). "
                    f"Ход продолжается!",
                ),
                parse_mode="HTML",
            )
        else:
            duel["turn"] = enemy_id
            await message.answer(
                format_pvp_hud(duel, f"<b>{player.name}</b> меняет снаряжение (в руках: <b>{hands}</b>)."),
                parse_mode="HTML",
            )
    else:
        await message.answer(
            format_pvp_hud(duel, f"<b>{player.name}</b> закрыл инвентарь без изменений. Его ход продолжается."),
            parse_mode="HTML",
        )
