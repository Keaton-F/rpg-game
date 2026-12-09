from typing import Any

from aiogram import Bot
from aiogram.types import Message

from bot.db import Database
from bot.formatting import format_level_up_table, format_user_mention
from bot.state import ACTIVE_PVP, PENDING_DUELS
from src.characters import Character


def is_busy(user_id: int) -> bool:
    """Проверяет, участвует ли игрок в активной дуэли или ожидает ответа на вызов."""
    if user_id in ACTIVE_PVP or user_id in PENDING_DUELS:
        return True
    return any(req["challenger_id"] == user_id for req in PENDING_DUELS.values())


def get_duel_actors(duel: dict[str, Any], user_id: int) -> tuple[Character, Character, int]:
    """Возвращает кортеж: (персонаж_игрока, персонаж_соперника, id_соперника)."""
    if user_id == duel["p1_id"]:
        return duel["p1"], duel["p2"], duel["p2_id"]
    return duel["p2"], duel["p1"], duel["p1_id"]


def format_pvp_hud(duel: dict[str, Any], log_text: str) -> str:
    """Формирует статус-сообщение текущей PvP-дуэли с указанием активного игрока."""
    p1: Character = duel["p1"]
    p2: Character = duel["p2"]
    current_id: int = duel["turn"]
    current = p1 if current_id == duel["p1_id"] else p2
    current_mention = format_user_mention(current_id, current.name)

    if current.__class__.__name__ == "Sniper" and current.has_ranged_weapon:
        cmds = "выстрел | инвентарь | анализ | сдаться"
    elif current.__class__.__name__ == "Archer" and current.has_ranged_weapon:
        cmds = "удар | выстрел | инвентарь | анализ | сдаться"
    else:
        cmds = "удар | инвентарь | анализ | сдаться"

    return (
        f"<b>ДУЭЛЬ</b>\n"
        f"[1] <b>{p1.name}</b> ({p1.unit_class}) — ОЗ: {p1.health}/{p1.max_health}\n"
        f"[2] <b>{p2.name}</b> ({p2.unit_class}) — ОЗ: {p2.health}/{p2.max_health}\n"
        f"{'—' * 24}\n"
        f"{log_text}\n\n"
        f"Ходит: <b>{current_mention}</b>\n"
        f"<i>Команды: {cmds}</i>"
    )


async def cleanup_duel_messages(bot: Bot, chat_id: int, duel: dict[str, Any], user_msg: Message | None = None) -> None:
    """Удаляет команду игрока и прошлые сообщения хода бота, чтобы не засорять групповой чат."""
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


async def send_duel_msg(bot: Bot, chat_id: int, duel: dict[str, Any], text: str) -> None:
    """Отправляет сообщение хода в группу и сохраняет его ID для последующей очистки."""
    sent = await bot.send_message(chat_id, text, parse_mode="HTML")
    duel.setdefault("msg_ids", []).append(sent.message_id)


async def finish_pvp_duel(db: Database, duel: dict[str, Any], winner_id: int, loser_id: int, final_log: str) -> str:
    """Завершает PvP-дуэль: начисляет опыт и золото, списывает штраф проигравшего и лечит обоих бойцов."""
    p1_id, p2_id = duel["p1_id"], duel["p2_id"]
    ACTIVE_PVP.pop(p1_id, None)
    ACTIVE_PVP.pop(p2_id, None)

    winner: Character = duel["p1"] if winner_id == p1_id else duel["p2"]
    loser: Character = duel["p1"] if loser_id == p1_id else duel["p2"]

    win_exp = duel["exp"][winner_id] + 25
    lose_exp = duel["exp"][loser_id] + 5

    old_lvl = winner.lvl
    winner_gains = winner.gain_exp(win_exp)

    loser_old_lvl = loser.lvl
    loser_gains = loser.gain_exp(lose_exp)

    # Расчёт наград и штрафов золотом
    loser_gold_before = loser.inventory.currency
    loser_loss = int(loser_gold_before * 0.05)
    winner_reward = 200 + int(loser_gold_before * 0.10)

    loser.inventory.currency = max(loser_gold_before - loser_loss, 0)
    winner.inventory.currency += winner_reward

    # Платное восстановление здоровья после боя
    w_healed, w_cost = winner.heal_after_battle()
    l_healed, l_cost = loser.heal_after_battle()

    await db.save_player(winner_id, winner)
    await db.save_player(loser_id, loser)

    lvl_text = format_level_up_table(winner, old_lvl, winner_gains)
    loser_lvl_text = format_level_up_table(loser, loser_old_lvl, loser_gains)

    winner_mention = format_user_mention(winner_id, winner.name)

    return (
        f"{final_log}\n\n"
        f"<b>Победитель: {winner_mention}!</b>\n"
        f"Опыт: {winner.name} (+{win_exp}), {loser.name} (+{lose_exp}).\n"
        f"Золото: {winner.name} (+{winner_reward}), {loser.name} (-{loser_loss}).\n"
        f"Лечение: {winner.name} (+{w_healed} ОЗ за {w_cost} зол.), "
        f"{loser.name} (+{l_healed} ОЗ за {l_cost} зол.)."
        f"{lvl_text}{loser_lvl_text}"
    )
