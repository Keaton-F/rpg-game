import asyncio

from aiogram import F, Router
from aiogram.types import Message

from bot.db import Database
from bot.group_pvp.helpers import (
    cleanup_duel_messages,
    finish_pvp_duel,
    format_pvp_hud,
    get_duel_actors,
    send_duel_msg,
)
from bot.state import ACTIVE_PVP
from src.battle import attack_steps

router = Router()


@router.message(F.text.lower().in_({"удар", "выстрел"}))
async def pvp_attack(message: Message, db: Database) -> None:
    """Выполняет атаку текущего дуэлянта, пошагово отправляет этапы удара и проверяет исход боя."""
    if not message.from_user or not message.bot or not message.text:
        return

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

    is_ranged_cmd = message.text.lower() == "выстрел"
    can_ranged_cmd = attacker.__class__.__name__ in {"Archer", "Sniper"} and attacker.has_ranged_weapon
    if is_ranged_cmd and not can_ranged_cmd:
        await message.reply(
            "Команда <b>выстрел</b> доступна только Лучнику и Снайперу с луком в руках.", parse_mode="HTML"
        )
        return

    duel["turn_count"] = duel.get("turn_count", 0) + 1
    steps = attack_steps(attacker, defender, ranged_shot=is_ranged_cmd, turn_number=duel["turn_count"], is_pvp=True)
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


@router.message(F.text.lower() == "анализ")
async def pvp_analyze(message: Message) -> None:
    """Выводит в групповой чат сравнительную таблицу параметров обоих дуэлянтов."""
    if not message.from_user:
        return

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


@router.message(F.text.lower().in_({"сдаться", "побег"}))
async def pvp_surrender(message: Message, db: Database) -> None:
    """Засчитывает досрочное поражение сдавшемуся дуэлянту."""
    if not message.from_user or not message.bot:
        return

    user_id = message.from_user.id
    duel = ACTIVE_PVP.get(user_id)
    if not duel or duel["chat_id"] != message.chat.id:
        return

    await cleanup_duel_messages(message.bot, message.chat.id, duel, message)
    loser, _, winner_id = get_duel_actors(duel, user_id)
    end_text = await finish_pvp_duel(db, duel, winner_id, user_id, f"<b>{loser.name}</b> признаёт поражение!")
    await message.answer(end_text, parse_mode="HTML")
