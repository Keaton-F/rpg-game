import asyncio
import random
from typing import Any

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

from bot.db import Database
from bot.formatting import format_level_up_table
from bot.keyboards import back_to_menu_kb, battle_kb
from bot.state import ACTIVE_BATTLES
from src.battle import attack_steps
from src.characters import Character
from src.class_data import ENEMY_DEFEAT_QUOTES
from src.factories import create_enemy
from src.items import Item, Weapon

router = Router()

BATTLE_LINE = "══════════════════════"


def format_battle_hud(player: Character, enemy: Character, log_text: str = "") -> str:
    """Формирует заголовок экрана PvE-боя с текущим здоровьем обоих бойцов."""
    header = (
        f"<b>{player.name}</b> ({player.unit_class}) — {player.health}/{player.max_health}\n"
        f"<b>{enemy.name}</b> ({enemy.unit_class}, ур. {enemy.lvl}) — {enemy.health}/{enemy.max_health}\n"
        f"{'—' * 22}\n"
    )
    return header + (log_text if log_text else "Выбери действие:")


def format_heal_notice(player: Character, healed_hp: int, spent_gold: int) -> str:
    """Формирует текстовое уведомление о платном восстановлении здоровья после боя."""
    if healed_hp == 0 and player.health >= player.max_health:
        return "Здоровье не пострадало (0 золота)."
    if player.health >= player.max_health:
        return f"Вы восстановили здоровье за {spent_gold} золота."
    if healed_hp > 0:
        return (
            f"Восстановлено {healed_hp} ОЗ за {spent_gold} золота "
            f"(не хватило на полное лечение, ОЗ: {player.health}/{player.max_health})."
        )
    return f"Не хватило золота на лечение (ОЗ: {player.health}/{player.max_health})."


def can_use_ranged_shot(player: Character) -> bool:
    """Возвращает True, если у Лучника в руках оружие дальнего боя."""
    return player.__class__.__name__ == "Archer" and player.has_ranged_weapon


def is_sniper_ranged(player: Character) -> bool:
    """Возвращает True, если Снайпер держит оружие дальнего боя (удар заменяется на выстрел)."""
    return player.__class__.__name__ == "Sniper" and player.has_ranged_weapon


def _add_item_to_free_slot(player: Character, item: Item) -> bool:
    """Пытается положить предмет в первый свободный слот игрока. Возвращает True при успехе."""
    for idx, slot in enumerate(player.inventory.slots):
        if slot is None:
            player.inventory.slots[idx] = item
            return True
    return False


def _roll_enemy_drops(player: Character, enemy: Character) -> list[str]:
    """
    Разыгрывает трофеи после победы в PvE:
    - Зелье из сумки врага выпадает с шансом 30% (Печать Мастера не выпадает — её можно только украсть).
    - Оружие из рук врага выпадает с шансом 10% (с оставшейся прочностью).
    """
    drops: list[str] = []

    for slot_item in enemy.inventory.slots:
        if slot_item is not None and slot_item.item_id == "healing_potion":
            if random.randint(1, 100) <= 30 and _add_item_to_free_slot(player, slot_item):
                drops.append(f"• <b>{slot_item.name}</b>")

    if isinstance(enemy.hands, Weapon) and enemy.hands.durability > 0:
        if random.randint(1, 100) <= 10 and _add_item_to_free_slot(player, enemy.hands):
            drops.append(f"• <b>{enemy.hands.name}</b> ({enemy.hands.durability}/{enemy.hands.max_durability})")

    return drops


async def send_steps_sequentially(chat_id: int, bot: Bot, steps: list[str]) -> None:
    """Последовательно отправляет этапы атаки отдельными сообщениями с небольшой задержкой."""
    for step in steps:
        await bot.send_message(chat_id, step, parse_mode="HTML")
        await asyncio.sleep(1.1)


async def handle_pve_victory(chat_id: int, bot: Bot, db: Database, user_id: int, battle: dict[str, Any]) -> None:
    """Обрабатывает победу игрока в PvE: начисляет опыт и золото, разыгрывает трофеи и лечит героя."""
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    ACTIVE_BATTLES.pop(user_id, None)
    old_lvl = player.lvl
    gains = player.gain_exp(battle["exp"])

    gold_reward = 100 + player.lvl * 10
    player.inventory.currency += gold_reward
    healed_hp, spent_gold = player.heal_after_battle()
    drops = _roll_enemy_drops(player, enemy)

    await db.save_player(user_id, player)

    lvl_up_text = format_level_up_table(player, old_lvl, gains)
    heal_text = format_heal_notice(player, healed_hp, spent_gold)
    drops_text = "\n\n<b>Получены трофеи:</b>\n" + "\n".join(drops) if drops else ""

    await bot.send_message(
        chat_id,
        f"<b>{BATTLE_LINE}\n        ПОБЕДА!\n{BATTLE_LINE}</b>\n\n"
        f"<b>{enemy.name}</b> ({enemy.unit_class}) повержен!\n"
        f"Получено опыта: +{battle['exp']}\n"
        f"Награда: +{gold_reward} золота{drops_text}{lvl_up_text}",
        parse_mode="HTML",
    )

    quote = random.choice(ENEMY_DEFEAT_QUOTES)
    await bot.send_message(
        chat_id,
        f"<b>{enemy.name}</b> ({enemy.unit_class}): <i>«{quote}»</i>\n\n{heal_text}",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )


async def finish_pve_turn_after_enemy(
    callback: CallbackQuery, db: Database, battle: dict[str, Any], prefix_steps: list[str]
) -> None:
    """Завершает раунд PvE: сохраняет историю хода, выполняет ответный ход врага и проверяет исход боя."""
    if not isinstance(callback.message, Message) or not callback.bot:
        return

    user_id = callback.from_user.id
    chat_id = callback.message.chat.id
    bot = callback.bot
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    await send_steps_sequentially(chat_id, bot, prefix_steps)

    enemy_steps = attack_steps(enemy, player, turn_number=battle["turn"])
    await send_steps_sequentially(chat_id, bot, enemy_steps)

    battle["exp"] += 2

    if player.health <= 0:
        ACTIVE_BATTLES.pop(user_id, None)
        healed_hp, spent_gold = player.heal_after_battle()
        await db.save_player(user_id, player)
        heal_text = format_heal_notice(player, healed_hp, spent_gold)

        await bot.send_message(
            chat_id,
            f"<b>{BATTLE_LINE}\n      ПОРАЖЕНИЕ\n{BATTLE_LINE}</b>",
            parse_mode="HTML",
        )
        await bot.send_message(
            chat_id,
            f"<b>{player.name}</b> теряет сознание...\n{heal_text}",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        return

    if enemy.health <= 0:
        await handle_pve_victory(chat_id, bot, db, user_id, battle)
        return

    await bot.send_message(
        chat_id,
        format_battle_hud(player, enemy, "Раунд завершён. Твой ход:"),
        reply_markup=battle_kb(can_use_ranged_shot(player), is_sniper_ranged(player)),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "battle_pve")
async def start_pve(callback: CallbackQuery, db: Database) -> None:
    """Инициализирует новую PvE-дуэль против случайного бота с визуальным разделителем начала боя."""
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
        "turn": 0,
        "inv_action": False,
    }

    banner = f"<b>{BATTLE_LINE}\n      НАЧАЛО БОЯ\n{BATTLE_LINE}</b>\n\n"
    await callback.message.edit_text(
        banner + format_battle_hud(player, enemy, "Твой ход:"),
        reply_markup=battle_kb(can_use_ranged_shot(player), is_sniper_ranged(player)),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.in_({"pve:attack", "pve:ranged"}))
async def pve_attack(callback: CallbackQuery, db: Database) -> None:
    """Обрабатывает обычный удар или выстрел на дистанции игрока в PvE-дуэли."""
    if not isinstance(callback.message, Message) or not callback.bot or not callback.data:
        return

    user_id = callback.from_user.id
    battle = ACTIVE_BATTLES.get(user_id)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    await callback.answer()
    player: Character = battle["player"]
    enemy: Character = battle["enemy"]

    battle["turn"] += 1
    ranged_shot = callback.data == "pve:ranged"
    player_steps = attack_steps(player, enemy, ranged_shot=ranged_shot, turn_number=battle["turn"])
    battle["exp"] += 10

    if enemy.health <= 0:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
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
        reply_markup=battle_kb(can_use_ranged_shot(p), is_sniper_ranged(p)),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "pve:flee")
async def pve_flee(callback: CallbackQuery, db: Database) -> None:
    """Досрочно завершает PvE-бой побегом с начислением половины опыта и платным восстановлением здоровья."""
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
    healed_hp, spent_gold = player.heal_after_battle()
    await db.save_player(user_id, player)

    lvl_up_text = format_level_up_table(player, old_lvl, gains)
    heal_text = format_heal_notice(player, healed_hp, spent_gold)

    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    await callback.message.answer(
        f"<b>{BATTLE_LINE}\n        ПОБЕГ\n{BATTLE_LINE}</b>\n\n" f"Получено опыта: +{gained}{lvl_up_text}",
        parse_mode="HTML",
    )
    await callback.message.answer(
        f"<b>{player.name}</b> покидает сражение.\n{heal_text}",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()
