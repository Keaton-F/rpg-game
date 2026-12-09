import os

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.db import Database
from bot.state import ACTIVE_BATTLES, ACTIVE_PVP
from src.factories import create_item
from src.item_data import ITEM_DATA

router = Router()


def is_admin(user_id: int) -> bool:
    """Проверяет, совпадает ли Telegram ID пользователя с ADMIN_ID из окружения."""
    admin_id = int(os.getenv("ADMIN_ID", 0))
    return user_id == admin_id


@router.message(Command("give"))
async def admin_give_item(message: Message, db: Database) -> None:
    """Выдаёт указанный предмет в первый свободный слот инвентаря игрока по @username."""
    if not message.from_user or not message.text or not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) != 3:
        items_list = ", ".join(ITEM_DATA.keys())
        await message.answer(
            f"Формат: <code>/give @username item_id</code>\nДоступные предметы: <code>{items_list}</code>",
            parse_mode="HTML",
        )
        return

    _, target_username, item_id = parts
    if item_id not in ITEM_DATA:
        await message.answer(f"Предмет <code>{item_id}</code> не найден в ITEM_DATA.", parse_mode="HTML")
        return

    target_id, target_player = await db.load_player_by_username(target_username)
    if not target_player or not target_id:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    for i, slot in enumerate(target_player.inventory.slots):
        if slot is None:
            new_item = create_item(item_id)
            target_player.inventory.slots[i] = new_item
            await db.save_player(target_id, target_player)
            await message.answer(
                f"Предмет <b>{new_item.name}</b> выдан игроку <b>{target_player.name}</b> ({target_username}) "
                f"в слот {i + 1}!",
                parse_mode="HTML",
            )
            return

    await message.answer(f"У игрока <b>{target_player.name}</b> забит весь инвентарь!", parse_mode="HTML")


@router.message(Command("msg"))
async def admin_send_message(message: Message, db: Database) -> None:
    """Отправляет личное сообщение конкретному игроку от имени бота."""
    if not message.from_user or not message.text or not message.bot or not is_admin(message.from_user.id):
        return

    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Формат: <code>/msg @username Текст сообщения</code>", parse_mode="HTML")
        return

    _, target_username, text_to_send = parts
    target_id, target_player = await db.load_player_by_username(target_username)

    if not target_player or not target_id:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    try:
        await message.bot.send_message(
            target_id,
            f"<b>Сообщение от создателя игры:</b>\n\n{text_to_send}",
            parse_mode="HTML",
        )
        await message.answer(
            f"Сообщение успешно отправлено игроку <b>{target_player.name}</b> ({target_username}).",
            parse_mode="HTML",
        )
    except Exception as e:
        await message.answer(f"Не удалось отправить (возможно, игрок заблокировал бота): {e}")


@router.message(Command("broadcast"))
async def admin_broadcast(message: Message, db: Database) -> None:
    """Рассылает объявление всем зарегистрированным игрокам."""
    if not message.from_user or not message.text or not message.bot or not is_admin(message.from_user.id):
        return

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: <code>/broadcast Текст объявления для всех игроков</code>", parse_mode="HTML")
        return

    text_to_send = parts[1]
    player_ids = await db.get_all_player_ids()

    sent_count = 0
    for uid in player_ids:
        try:
            await message.bot.send_message(
                uid,
                f"<b>Объявление:</b>\n\n{text_to_send}",
                parse_mode="HTML",
            )
            sent_count += 1
        except Exception:
            pass

    await message.answer(f"Рассылка завершена. Доставлено: {sent_count} из {len(player_ids)}.")


@router.message(Command("delete"))
async def admin_delete_player(message: Message, db: Database) -> None:
    """Принудительно удаляет персонажа указанного игрока из базы данных."""
    if not message.from_user or not message.text or not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("Формат: <code>/delete @username</code>", parse_mode="HTML")
        return

    target_username = parts[1]
    target_id, target_player = await db.load_player_by_username(target_username)

    if not target_player or not target_id:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    if target_id in ACTIVE_PVP or target_id in ACTIVE_BATTLES:
        await message.answer(
            f"Игрок <b>{target_player.name}</b> сейчас в бою. Дождись окончания сражения.",
            parse_mode="HTML",
        )
        return

    await db.delete_player(target_id)
    await message.answer(
        f"Персонаж <b>{target_player.name}</b> ({target_username}) удалён из базы.",
        parse_mode="HTML",
    )


@router.message(Command("gold"))
async def admin_change_gold(message: Message, db: Database) -> None:
    """Начисляет или списывает золото указанному игроку (например: /gold @user 500 или /gold @user -200)."""
    if not message.from_user or not message.text or not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) != 3:
        await message.answer("Формат: <code>/gold @username сумма</code> (можно отрицательную)", parse_mode="HTML")
        return

    _, target_username, amount_str = parts
    try:
        amount = int(amount_str)
    except ValueError:
        await message.answer("Сумма должна быть целым числом.")
        return

    target_id, target_player = await db.load_player_by_username(target_username)
    if not target_player or not target_id:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    if target_id in ACTIVE_PVP or target_id in ACTIVE_BATTLES:
        await message.answer(
            f"Игрок <b>{target_player.name}</b> сейчас в бою. Дождись окончания сражения.",
            parse_mode="HTML",
        )
        return

    target_player.inventory.currency = max(target_player.inventory.currency + amount, 0)
    await db.save_player(target_id, target_player)

    action = "начислено" if amount >= 0 else "списано"
    await message.answer(
        f"Игроку <b>{target_player.name}</b> ({target_username}) {action} <b>{abs(amount)}</b> золота.\n"
        f"Текущий баланс: <b>{target_player.inventory.currency}</b>.",
        parse_mode="HTML",
    )


@router.message(Command("lvl"))
async def admin_set_level(message: Message, db: Database) -> None:
    """Устанавливает указанный уровень игроку (например: /lvl @user 30)."""
    if not message.from_user or not message.text or not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) != 3 or not parts[2].isdigit():
        await message.answer("Формат: <code>/lvl @username уровень</code>", parse_mode="HTML")
        return

    _, target_username, lvl_str = parts
    target_lvl = int(lvl_str)
    if not (1 <= target_lvl <= 50):
        await message.answer("Уровень должен быть от 1 до 50.")
        return

    target_id, target_player = await db.load_player_by_username(target_username)
    if not target_player or not target_id:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    if target_id in ACTIVE_PVP or target_id in ACTIVE_BATTLES:
        await message.answer("Игрок сейчас в бою. Дождись окончания сражения.")
        return

    while target_player.lvl < target_lvl:
        target_player.level_up()
    target_player.health = target_player.max_health
    await db.save_player(target_id, target_player)

    await message.answer(
        f"Уровень персонажа <b>{target_player.name}</b> ({target_username}) поднят до <b>{target_player.lvl}</b>!",
        parse_mode="HTML",
    )
