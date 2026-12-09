from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.db import Database
from bot.formatting import format_user_mention
from bot.group_pvp.helpers import format_pvp_hud, is_busy
from bot.state import ACTIVE_PVP, PENDING_DUELS
from src.guide_data import BOT_COMMANDS_TEXT

router = Router()


@router.message(F.text.lower().in_({"пве", "pve", "охота", "бот"}))
async def deny_pve_in_group(message: Message) -> None:
    """Запрещает запуск PvE-боёв в групповых чатах."""
    await message.reply("В групповом чате доступны только дуэли между игроками. Сразиться с ботом можно в ЛС.")


@router.message(F.text.lower().in_({"статистика", "статы", "профиль"}))
async def group_stats_notice(message: Message, db: Database) -> None:
    """Напоминает игроку, что просмотр профиля вне дуэли доступен только в ЛС."""
    if not message.from_user:
        return
    await db.update_username(message.from_user.id, message.from_user.username)
    if message.from_user.id not in ACTIVE_PVP:
        await message.reply(
            "Просмотр статистики и управление персонажем вне боя доступны только в личных сообщениях с ботом.\n"
            "В группе во время дуэли используй команду <b>анализ</b>.",
            parse_mode="HTML",
        )


@router.message(F.text.lower().startswith("дуэль"))
async def challenge_player(message: Message, db: Database) -> None:
    """Создаёт вызов на PvP-дуэль по @username соперника."""
    if not message.from_user or not message.text:
        return

    challenger_id = message.from_user.id
    await db.update_username(challenger_id, message.from_user.username)

    if is_busy(challenger_id):
        await message.reply("Ты уже участвуешь в дуэли или ожидаешь ответа на вызов.")
        return

    parts = message.text.split()
    if len(parts) < 2 or not parts[1].startswith("@"):
        await message.reply(
            "Укажи соперника через @username. Пример: <code>дуэль @юз_игрока</code>", parse_mode="HTML"
        )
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
    if not target or not target_id:
        await message.reply(f"Игрок {target_username} не найден. Он должен сначала создать персонажа в ЛС бота.")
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

    challenger_mention = format_user_mention(challenger_id, challenger.name)
    target_mention = format_user_mention(target_id, target.name)

    await message.answer(
        f"<b>{challenger_mention}</b> ({challenger.unit_class}, ур. {challenger.lvl}) вызывает на дуэль "
        f"<b>{target_mention}</b> ({target.unit_class}, ур. {target.lvl}).\n\n"
        f"{target_mention}, напиши <b>принять</b> или <b>отказ</b>.",
        parse_mode="HTML",
    )


@router.message(F.text.lower().in_({"принять", "отказ", "отклонить"}))
async def respond_duel(message: Message, db: Database) -> None:
    """Обрабатывает принятие или отклонение вызова на дуэль."""
    if not message.from_user or not message.text:
        return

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
    if not p1 or not p2:
        return

    if p1.has_ranged_weapon and not p2.has_ranged_weapon:
        first_turn = challenger_id
    elif p2.has_ranged_weapon and not p1.has_ranged_weapon:
        first_turn = target_id
    else:
        first_turn = challenger_id if p1.speed >= p2.speed else target_id

    duel = {
        "chat_id": message.chat.id,
        "p1_id": challenger_id,
        "p2_id": target_id,
        "p1": p1,
        "p2": p2,
        "turn": first_turn,
        "turn_count": 0,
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


@router.message(F.text.lower().in_({"отмена", "отозвать"}))
async def cancel_duel(message: Message) -> None:
    """Позволяет инициатору отозвать свой ожидающий вызов на дуэль."""
    if not message.from_user:
        return

    challenger_id = message.from_user.id
    target_to_remove = None

    for target_id, req in PENDING_DUELS.items():
        if req["challenger_id"] == challenger_id and req["chat_id"] == message.chat.id:
            target_to_remove = target_id
            break

    if target_to_remove is None:
        return

    PENDING_DUELS.pop(target_to_remove, None)
    await message.reply("Вызов на дуэль отозван.")


@router.message(Command("help"))
async def cmd_help_group(message: Message) -> None:
    """Отправляет список команд бота по команде /help в групповом чате."""
    await message.reply(BOT_COMMANDS_TEXT, parse_mode="HTML")
