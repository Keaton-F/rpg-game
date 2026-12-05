import asyncio
from typing import Any

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

from bot.db import Database
from bot.formatting import format_level_up_table
from bot.keyboards import back_to_menu_kb, battle_kb
from bot.state import ACTIVE_BATTLES
from src.battle import attack_steps
from src.characters import Character
from src.factories import create_enemy

router = Router()


def format_battle_hud(player: Character, enemy: Character, log_text: str = "") -> str:
    """Формирует заголовок экрана PvE-боя с текущим здоровьем обоих бойцов."""
    header = (
        f"<b>{player.name}</b> ({player.unit_class}) — {player.health}/{player.max_health}\n"
        f"<b>{enemy.name}</b> ({enemy.unit_class}, ур. {enemy.lvl}) — {enemy.health}/{enemy.max_health}\n"
        f"{'—' * 24}\n"
    )
    return header + (log_text if log_text else "Выбери действие:")


async def send_steps_sequentially(chat_id: int, bot: Bot, steps: list[str]) -> None:
    """Последовательно отправляет этапы атаки отдельными сообщениями с небольшой задержкой."""
    for step in steps:
        await bot.send_message(chat_id, step, parse_mode="HTML")
        await asyncio.sleep(1.1)


async def handle_pve_victory(chat_id: int, bot: Bot, db: Database, user_id: int, battle: dict[str, Any]) -> None:
    """Обрабатывает победу игрока в PvE: начисляет опыт, восстанавливает здоровье и сохраняет прогресс."""
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    ACTIVE_BATTLES.pop(user_id, None)
    old_lvl = player.lvl
    gains = player.gain_exp(battle["exp"])
    player.health = player.max_health
    await db.save_player(user_id, player)

    lvl_up_text = format_level_up_table(player, old_lvl, gains)
    await bot.send_message(
        chat_id,
        f"<b>{enemy.name} повержен! Победа!</b>\n"
        f"Получено опыта: +{battle['exp']}{lvl_up_text}\nЗдоровье восстановлено.",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )


async def finish_pve_turn_after_enemy(
    callback: CallbackQuery, db: Database, battle: dict[str, Any], prefix_steps: list[str]
) -> None:
    """Завершает раунд PvE: выводит действия игрока, выполняет ответный ход врага и проверяет исход боя."""
    if not isinstance(callback.message, Message) or not callback.bot:
        return

    user_id = callback.from_user.id
    chat_id = callback.message.chat.id
    bot = callback.bot
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    try:
        await callback.message.delete()
    except Exception:
        pass

    await send_steps_sequentially(chat_id, bot, prefix_steps)

    enemy_steps = attack_steps(enemy, player)
    await send_steps_sequentially(chat_id, bot, enemy_steps)

    battle["exp"] += 2

    # Если враг добил игрока
    if player.health <= 0:
        ACTIVE_BATTLES.pop(user_id, None)
        player.health = player.max_health
        await db.save_player(user_id, player)
        await bot.send_message(
            chat_id,
            f"<b>{player.name} теряет сознание... Поражение!</b>\nЗдоровье восстановлено.",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        return

    # Если игрок добил врага контратакой во время его хода
    if enemy.health <= 0:
        await handle_pve_victory(chat_id, bot, db, user_id, battle)
        return

    await bot.send_message(
        chat_id,
        format_battle_hud(player, enemy, "Раунд завершён. Твой ход:"),
        reply_markup=battle_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "battle_pve")
async def start_pve(callback: CallbackQuery, db: Database) -> None:
    """Инициализирует новую PvE-дуэль против случайного бота."""
    if not isinstance(callback.message, Message):
        return

    user_id = callback.from_user.id
    player = await db.load_player(user_id)
    if not player:
        return

    enemy = create_enemy(player)
    ACTIVE_BATTLES[user_id] = {
        "player": player,
        "enemy": enemy,
        "exp": 0,
        "inv_action": False,
    }

    await callback.message.edit_text(
        format_battle_hud(player, enemy, "<b>Бой начался!</b> Твой ход."),
        reply_markup=battle_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "pve:attack")
async def pve_attack(callback: CallbackQuery, db: Database) -> None:
    """Обрабатывает удар игрока в PvE-дуэли и проверяет победу."""
    if not isinstance(callback.message, Message) or not callback.bot:
        return

    user_id = callback.from_user.id
    battle = ACTIVE_BATTLES.get(user_id)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    await callback.answer()
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    player_steps = attack_steps(player, enemy)
    battle["exp"] += 10

    if enemy.health <= 0:
        try:
            await callback.message.delete()
        except Exception:
            pass

        await send_steps_sequentially(callback.message.chat.id, callback.bot, player_steps)
        await handle_pve_victory(callback.message.chat.id, callback.bot, db, user_id, battle)
        return

    await finish_pve_turn_after_enemy(callback, db, battle, player_steps)


@router.callback_query(F.data == "pve:analyze")
async def pve_analyze(callback: CallbackQuery) -> None:
    """Выводит сравнительную таблицу характеристик игрока и противника."""
    if not isinstance(callback.message, Message):
        return

    battle = ACTIVE_BATTLES.get(callback.from_user.id)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    p: Character = battle["player"]
    e: Character = battle["enemy"]
    p_wpn = f"{p.hands.name} ({p.hands.durability}/{p.hands.max_durability})" if p.hands else "Пусто"
    e_wpn = f"{e.hands.name} ({e.hands.durability}/{e.hands.max_durability})" if e.hands else "Пусто"

    p_hp = f"{p.health}/{p.max_health}"
    e_hp = f"{e.health}/{e.max_health}"

    table = (
        f"{'Параметр':<10} | {p.name:<10} | {e.name}\n"
        f"{'-' * 34}\n"
        f"{'Класс':<10} | {p.unit_class:<10} | {e.unit_class}\n"
        f"{'Уровень':<10} | {p.lvl:<10} | {e.lvl}\n"
        f"{'ОЗ':<10} | {p_hp:<10} | {e_hp}\n"
        f"{'Сила':<10} | {p.strength:<10} | {e.strength}\n"
        f"{'Интеллект':<10} | {p.intelligence:<10} | {e.intelligence}\n"
        f"{'Броня':<10} | {p.armor:<10} | {e.armor}\n"
        f"{'Сопр.':<10} | {p.resistance:<10} | {e.resistance}\n"
        f"{'Скорость':<10} | {p.speed:<10} | {e.speed}\n"
        f"{'Навык':<10} | {p.skill:<10} | {e.skill}\n"
        f"{'Удача':<10} | {p.luck:<10} | {e.luck}"
    )

    analysis = (
        f"<b>АНАЛИЗ ПРОТИВНИКА</b>\n"
        f"<pre>{table}</pre>\n"
        f"Оружие {p.name}: <b>{p_wpn}</b>\n"
        f"Оружие {e.name}: <b>{e_wpn}</b>"
    )

    await callback.message.edit_text(
        format_battle_hud(p, e, analysis),
        reply_markup=battle_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "pve:flee")
async def pve_flee(callback: CallbackQuery, db: Database) -> None:
    """Досрочно завершает PvE-бой побегом с начислением половины накопленного опыта."""
    if not isinstance(callback.message, Message):
        return

    user_id = callback.from_user.id
    battle = ACTIVE_BATTLES.pop(user_id, None)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    player: Character = battle["player"]
    gained = int(battle["exp"] / 2 + 0.5)

    old_lvl = player.lvl
    gains = player.gain_exp(gained)
    player.health = player.max_health
    await db.save_player(user_id, player)

    lvl_up_text = format_level_up_table(player, old_lvl, gains)

    await callback.message.edit_text(
        f"<b>{player.name}</b> покидает сражение.\n"
        f"Получено опыта: +{gained}{lvl_up_text}\nЗдоровье восстановлено.",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()
