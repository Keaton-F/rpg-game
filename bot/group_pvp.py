import asyncio

from aiogram import F, Router
from aiogram.types import Message

from bot.db import Database
from bot.formatting import format_level_up_table
from src.battle import attack_steps
from src.items import Weapon

group_router = Router()
group_router.message.filter(F.chat.type.in_({"group", "supergroup"}))

# Ожидающие вызовы: {target_id: {"challenger_id": int, "chat_id": int}}
PENDING_DUELS: dict[int, dict] = {}

# Активные дуэли: {user_id: duel_session_dict}
ACTIVE_PVP: dict[int, dict] = {}


def is_busy(user_id: int) -> bool:
    if user_id in ACTIVE_PVP or user_id in PENDING_DUELS:
        return True
    return any(req["challenger_id"] == user_id for req in PENDING_DUELS.values())


def get_duel_actors(duel: dict, user_id: int):
    if user_id == duel["p1_id"]:
        return duel["p1"], duel["p2"], duel["p2_id"]
    return duel["p2"], duel["p1"], duel["p1_id"]


def format_pvp_hud(duel: dict, log_text: str) -> str:
    p1 = duel["p1"]
    p2 = duel["p2"]
    current = p1 if duel["turn"] == duel["p1_id"] else p2

    return (
        f"<b>ДУЭЛЬ</b>\n"
        f"[1] <b>{p1.name}</b> ({p1.unit_class}) — ОЗ: {p1.health}/{p1.max_health}\n"
        f"[2] <b>{p2.name}</b> ({p2.unit_class}) — ОЗ: {p2.health}/{p2.max_health}\n"
        f"{'—' * 24}\n"
        f"{log_text}\n\n"
        f"Ходит: <b>{current.name}</b>\n"
        f"<i>Команды: удар | инвентарь | анализ | сдаться</i>"
    )


async def finish_pvp_duel(db: Database, duel: dict, winner_id: int, loser_id: int, final_log: str) -> str:
    p1_id, p2_id = duel["p1_id"], duel["p2_id"]
    ACTIVE_PVP.pop(p1_id, None)
    ACTIVE_PVP.pop(p2_id, None)

    winner = duel["p1"] if winner_id == p1_id else duel["p2"]
    loser = duel["p1"] if loser_id == p1_id else duel["p2"]

    win_exp = duel["exp"][winner_id] + 25
    lose_exp = duel["exp"][loser_id] + 5

    old_lvl = winner.lvl
    winner_gains = winner.gain_exp(win_exp)

    loser_old_lvl = loser.lvl
    loser_gains = loser.gain_exp(lose_exp)

    # Восстанавливаем здоровье обоим участникам после боя
    winner.health = winner.max_health
    loser.health = loser.max_health

    await db.save_player(winner_id, winner)
    await db.save_player(loser_id, loser)

    lvl_text = format_level_up_table(winner, old_lvl, winner_gains)
    loser_lvl_text = format_level_up_table(loser, loser_old_lvl, loser_gains)

    return (
        f"{final_log}\n\n"
        f"<b>Победитель: {winner.name}!</b>\n"
        f"Опыт: {winner.name} (+{win_exp}), {loser.name} (+{lose_exp}).\n"
        f"Здоровье обоих дуэлянтов полностью восстановлено."
        f"{lvl_text}{loser_lvl_text}"
    )


# ==================== ЗАПРЕТЫ ВНЕ ДУЭЛИ И УВЕДОМЛЕНИЯ ====================

@group_router.message(F.text.lower().in_({"пве", "pve", "охота", "бот"}))
async def deny_pve_in_group(message: Message):
    await message.reply("В групповом чате доступны только дуэли между игроками. Сразиться с ботом можно в ЛС.")


@group_router.message(F.text.lower().in_({"статистика", "статы", "профиль"}))
async def group_stats_notice(message: Message, db: Database):
    await db.update_username(message.from_user.id, message.from_user.username)
    if message.from_user.id not in ACTIVE_PVP:
        await message.reply(
            "Просмотр статистики и управление персонажем вне боя доступны только в личных сообщениях с ботом.\n"
            "В группе во время дуэли используй команду <b>анализ</b>.",
            parse_mode="HTML",
        )


# ==================== ВЫЗОВ НА ДУЭЛЬ И ПРИНЯТИЕ ====================

@group_router.message(F.text.lower().startswith("дуэль"))
async def challenge_player(message: Message, db: Database):
    challenger_id = message.from_user.id
    await db.update_username(challenger_id, message.from_user.username)

    if is_busy(challenger_id):
        await message.reply("Ты уже участвуешь в дуэли или ожидаешь ответа на вызов.")
        return

    parts = message.text.split()
    if len(parts) < 2 or not parts[1].startswith("@"):
        await message.reply("Укажи соперника через @username. Пример: <code>дуэль @юз_игрока</code>", parse_mode="HTML")
        return

    target_username = parts[1]
    if message.from_user.username and target_username.lstrip("@").lower() == message.from_user.username.lower():
        await message.reply("Твоя психика пока не в том состоянии, чтобы сражаться с самим собой~.")
        return

    challenger = await db.load_player(challenger_id)
    if not challenger:
        await message.reply("У тебя ещё нет персонажа. Напиши мне в личные сообщения /start, чтобы создать героя.")
        return

    target_id, target = await db.load_player_by_username(target_username)
    if not target:
        await message.reply(
            f"Игрок {target_username} не найден. Он должен сначала создать персонажа в ЛС бота."
        )
        return

    if is_busy(target_id):
        await message.reply(
            f"Игрок <b>{target.name}</b> ({target_username}) сейчас занят в другой дуэли или уже получил вызов.",
            parse_mode="HTML",
        )
        return

    PENDING_DUELS[target_id] = {
        "challenger_id": challenger_id,
        "chat_id": message.chat.id,
    }

    await message.answer(
        f"<b>{challenger.name}</b> ({challenger.unit_class}, ур. {challenger.lvl}) вызывает на дуэль "
        f"{target_username} (<b>{target.name}</b>, {target.unit_class}, ур. {target.lvl}).\n\n"
        f"{target_username}, напиши <b>принять</b> или <b>отказ</b>.",
        parse_mode="HTML",
    )


@group_router.message(F.text.lower().in_({"принять", "отказ", "отклонить"}))
async def respond_duel(message: Message, db: Database):
    target_id = message.from_user.id
    await db.update_username(target_id, message.from_user.username)

    req = PENDING_DUELS.get(target_id)
    if not req or req["chat_id"] != message.chat.id:
        return

    PENDING_DUELS.pop(target_id, None)
    challenger_id = req["challenger_id"]

    if message.text.lower() != "принять":
        await message.answer("Игрок подавлен устрашающей аурой, и отказывается принимать бой.")
        return

    if is_busy(challenger_id) or is_busy(target_id):
        await message.answer("Один из участников уже в бою.")
        return

    p1 = await db.load_player(challenger_id)
    p2 = await db.load_player(target_id)

    first_turn = challenger_id if p1.speed >= p2.speed else target_id

    duel = {
        "chat_id": message.chat.id,
        "p1_id": challenger_id,
        "p2_id": target_id,
        "p1": p1,
        "p2": p2,
        "turn": first_turn,
        "exp": {challenger_id: 0, target_id: 0},
        "in_inventory": False,
        "inv_action": False,
    }

    ACTIVE_PVP[challenger_id] = duel
    ACTIVE_PVP[target_id] = duel

    await message.answer(
        format_pvp_hud(duel, "<b>Бой начинается!</b> Оба бойца заблокированы от других вызовов до конца боя."),
        parse_mode="HTML",
    )


# ==================== ДЕЙСТВИЯ ВНУТРИ ДУЭЛИ ====================

async def cleanup_duel_messages(bot, chat_id: int, duel: dict, user_msg: Message | None = None):
    if user_msg:
        try:
            await user_msg.delete()
        except Exception:
            pass

    for msg_id in duel.get("msg_ids", []):
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
    duel["msg_ids"] = []


async def send_duel_msg(bot, chat_id: int, duel: dict, text: str):
    sent = await bot.send_message(chat_id, text, parse_mode="HTML")
    duel.setdefault("msg_ids", []).append(sent.message_id)


@group_router.message(F.text.lower() == "удар")
async def pvp_attack(message: Message, db: Database):
    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["chat_id"] != message.chat.id:
        return

    if duel["turn"] != user_id:
        await message.reply("Сейчас не твой ход.")
        return

    if duel["in_inventory"]:
        await message.reply("Сначала выйди из инвентаря командой <b>закрыть</b>.", parse_mode="HTML")
        return

    chat_id = message.chat.id
    bot = message.bot
    await cleanup_duel_messages(bot, chat_id, duel, message)

    attacker, defender, enemy_id = get_duel_actors(duel, user_id)

    steps = attack_steps(attacker, defender)
    duel["exp"][user_id] += 10

    for step in steps:
        await send_duel_msg(bot, chat_id, duel, step)
        await asyncio.sleep(1.1)

    if defender.health <= 0:
        end_text = await finish_pvp_duel(db, duel, user_id, enemy_id, "Бой окончен!")
        await bot.send_message(chat_id, end_text, parse_mode="HTML")
        return

    if attacker.health <= 0:
        end_text = await finish_pvp_duel(db, duel, enemy_id, user_id, "Бой окончен!")
        await bot.send_message(chat_id, end_text, parse_mode="HTML")
        return

    duel["turn"] = enemy_id
    await send_duel_msg(bot, chat_id, duel, format_pvp_hud(duel, "Ход завершён."))


@group_router.message(F.text.lower() == "анализ")
async def pvp_analyze(message: Message):
    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["chat_id"] != message.chat.id:
        return

    p1, p2 = duel["p1"], duel["p2"]
    w1 = f"{p1.hands.name} ({p1.hands.durability}/{p1.hands.max_durability})" if p1.hands else "Пусто"
    w2 = f"{p2.hands.name} ({p2.hands.durability}/{p2.hands.max_durability})" if p2.hands else "Пусто"

    p1_hp = f"{p1.health}/{p1.max_health}"
    p2_hp = f"{p2.health}/{p2.max_health}"

    table = (
        f"{'Параметр':<10} | {p1.name:<10} | {p2.name}\n"
        f"{'-' * 34}\n"
        f"{'Класс':<10} | {p1.unit_class:<10} | {p2.unit_class}\n"
        f"{'Уровень':<10} | {p1.lvl:<10} | {p2.lvl}\n"
        f"{'ОЗ':<10} | {p1_hp:<10} | {p2_hp}\n"
        f"{'Сила':<10} | {p1.strength:<10} | {p2.strength}\n"
        f"{'Интеллект':<10} | {p1.intelligence:<10} | {p2.intelligence}\n"
        f"{'Броня':<10} | {p1.armor:<10} | {p2.armor}\n"
        f"{'Сопр.':<10} | {p1.resistance:<10} | {p2.resistance}\n"
        f"{'Скорость':<10} | {p1.speed:<10} | {p2.speed}\n"
        f"{'Навык':<10} | {p1.skill:<10} | {p2.skill}\n"
        f"{'Удача':<10} | {p1.luck:<10} | {p2.luck}"
    )

    text = (
        f"<b>АНАЛИЗ ДУЭЛЯНТОВ</b>\n"
        f"<pre>{table}</pre>\n"
        f"Оружие {p1.name}: <b>{w1}</b>\n"
        f"Оружие {p2.name}: <b>{w2}</b>"
    )
    await message.reply(text, parse_mode="HTML")


@group_router.message(F.text.lower().in_({"сдаться", "побег"}))
async def pvp_surrender(message: Message, db: Database):
    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["chat_id"] != message.chat.id:
        return

    await cleanup_duel_messages(message.bot, message.chat.id, duel, message)
    loser, _, winner_id = get_duel_actors(duel, user_id)
    end_text = await finish_pvp_duel(
        db, duel, winner_id, user_id, f"<b>{loser.name}</b> признаёт поражение!"
    )
    await message.answer(end_text, parse_mode="HTML")


# ==================== ИНВЕНТАРЬ ВНУТРИ ДУЭЛИ ====================

@group_router.message(F.text.lower() == "инвентарь")
async def pvp_inventory(message: Message, db: Database):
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


@group_router.message(F.text.lower().startswith("слот "))
async def pvp_use_slot(message: Message):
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

    # 1. Оружие: меняем, не закрываем инвентарь, фиксируем действие
    if isinstance(item, Weapon):
        player.inventory.slots[slot_idx] = player.hands
        player.hands = item
        duel["inv_action"] = True
        await message.reply(
            f"Экипировано: <b>{item.name}</b>.\nМожешь выбрать другой слот или написать <b>закрыть</b> (ход перейдёт сопернику).",
            parse_mode="HTML",
        )
        return

    # 2. Зелье: пьём и сразу завершаем ход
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


@group_router.message(F.text.lower().startswith("убрать "))
async def pvp_put_weapon(message: Message):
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


@group_router.message(F.text.lower().in_({"закрыть", "готово"}))
async def pvp_close_inventory(message: Message):
    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["turn"] != user_id or not duel["in_inventory"]:
        return

    player, _, enemy_id = get_duel_actors(duel, user_id)
    duel["in_inventory"] = False

    if duel["inv_action"]:
        duel["inv_action"] = False
        duel["turn"] = enemy_id
        hands = player.hands.name if player.hands else "голые руки"
        await message.answer(
            format_pvp_hud(duel, f"<b>{player.name}</b> меняет снаряжение (в руках: <b>{hands}</b>)."),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            format_pvp_hud(duel, f"<b>{player.name}</b> закрыл инвентарь без изменений. Его ход продолжается."),
            parse_mode="HTML",
        )
