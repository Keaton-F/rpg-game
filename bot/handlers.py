import asyncio
import os

from aiogram.filters import Command
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.db import Database
from bot.keyboards import (
    back_to_menu_kb,
    battle_kb,
    classes_kb,
    empty_slot_kb,
    inventory_kb,
    item_details_kb,
    main_menu_kb,
    sex_kb,
)
from src.battle import attack_steps
from src.characters import CHARACTER_CLASSES
from src.factories import create_enemy, create_item, create_player
from src.items import Weapon
from src.item_data import ITEM_DATA

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")

# Хранилище активных PvE-боёв: {telegram_id: dict}
ACTIVE_BATTLES: dict[int, dict] = {}


class CreateHero(StatesGroup):
    choosing_sex = State()
    entering_name = State()
    choosing_class = State()


def format_battle_hud(player, enemy, log_text: str = "") -> str:
    header = (
        f"<b>{player.name}</b> ({player.unit_class}) — {player.health}/{player.max_health}\n"
        f"<b>{enemy.name}</b> ({enemy.unit_class}, ур. {enemy.lvl}) — {enemy.health}/{enemy.max_health}\n"
        f"{'—' * 24}\n"
    )
    return header + (log_text if log_text else "Выбери действие:")


async def send_steps_sequentially(chat_id: int, bot, steps: list[str]):
    for step in steps:
        await bot.send_message(chat_id, step, parse_mode="HTML")
        await asyncio.sleep(1.1)


async def finish_pve_turn_after_enemy(callback: CallbackQuery, db: Database, battle: dict, prefix_steps: list[str]):
    user_id = callback.from_user.id
    chat_id = callback.message.chat.id
    bot = callback.bot
    player = battle["player"]
    enemy = battle["enemy"]

    try:
        await callback.message.delete()
    except Exception:
        pass

    await send_steps_sequentially(chat_id, bot, prefix_steps)

    enemy_steps = attack_steps(enemy, player)
    await send_steps_sequentially(chat_id, bot, enemy_steps)

    battle["exp"] += 2

    if player.health <= 0:
        del ACTIVE_BATTLES[user_id]
        player.health = player.max_health
        await db.save_player(user_id, player)
        await bot.send_message(
            chat_id,
            f"<b>{player.name} теряет сознание... Поражение!</b>\nЗдоровье восстановлено.",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        return

    await bot.send_message(
        chat_id,
        format_battle_hud(player, enemy, "Раунд завершён. Твой ход:"),
        reply_markup=battle_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "pve:attack")
async def pve_attack(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id
    battle = ACTIVE_BATTLES.get(user_id)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    await callback.answer()
    player = battle["player"]
    enemy = battle["enemy"]

    player_steps = attack_steps(player, enemy)
    battle["exp"] += 10

    if enemy.health <= 0:
        try:
            await callback.message.delete()
        except Exception:
            pass

        await send_steps_sequentially(callback.message.chat.id, callback.bot, player_steps)

        del ACTIVE_BATTLES[user_id]
        old_lvl = player.lvl
        player.gain_exp(battle["exp"])
        player.health = player.max_health
        await db.save_player(user_id, player)

        lvl_up_text = f"\n<b>Уровень повышен! ({old_lvl} -> {player.lvl})</b>" if player.lvl > old_lvl else ""
        await callback.bot.send_message(
            callback.message.chat.id,
            f"<b>{enemy.name} повержен! Победа!</b>\n"
            f"Получено опыта: +{battle['exp']}{lvl_up_text}\nЗдоровье восстановлено.",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        return

    await finish_pve_turn_after_enemy(callback, db, battle, player_steps)


# ==================== СТАРТ И СОЗДАНИЕ ПЕРСОНАЖА ====================

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db: Database):
    await state.clear()
    ACTIVE_BATTLES.pop(message.from_user.id, None)
    player = await db.load_player(message.from_user.id)
    await db.update_username(message.from_user.id, message.from_user.username)

    if player:
        await message.answer(
            f"С возвращением, <b>{player.name}</b> ({player.unit_class}, ур. {player.lvl})!",
            reply_markup=main_menu_kb(),
            parse_mode="HTML",
        )
    else:
        await state.set_state(CreateHero.choosing_sex)
        await message.answer(
            "Добро пожаловать в мир дуэлей!\nДля начала выбери пол персонажа:",
            reply_markup=sex_kb(),
        )


@router.callback_query(CreateHero.choosing_sex, F.data.startswith("sex:"))
async def process_sex(callback: CallbackQuery, state: FSMContext):
    sex = callback.data.split(":")[1]
    await state.update_data(sex=sex)
    await state.set_state(CreateHero.entering_name)
    await callback.message.edit_text("Как зовут твоего героя? Введи имя в чат:")
    await callback.answer()


@router.message(CreateHero.entering_name)
async def process_name(message: Message, state: FSMContext):
    name = message.text.strip().capitalize()
    if not name or len(name) > 20:
        await message.answer("Имя должно быть от 1 до 20 символов. Попробуй ещё раз:")
        return

    await state.update_data(name=name)
    await state.set_state(CreateHero.choosing_class)
    await message.answer(f"Отлично, <b>{name}</b>! Теперь выбери класс:", reply_markup=classes_kb(), parse_mode="HTML")


@router.callback_query(CreateHero.choosing_class, F.data.startswith("class:"))
async def process_class(callback: CallbackQuery, state: FSMContext, db: Database):
    class_key = callback.data.split(":")[1]
    data = await state.get_data()

    selected_class = CHARACTER_CLASSES[class_key]
    player = create_player(selected_class, data["name"], data["sex"])
    player.inventory.slots[0] = create_item("healing_potion")

    await db.save_player(callback.from_user.id, player, callback.from_user.username)
    await state.clear()

    await callback.message.edit_text(
        f"Персонаж <b>{player.name}</b> ({player.unit_class}) успешно создан!\n"
        f"В руках: {player.hands.name}\nВ сумке: {player.inventory.slots[0].name}",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "menu")
async def show_menu(callback: CallbackQuery, db: Database):
    player = await db.load_player(callback.from_user.id)
    await callback.message.edit_text(
        f"Главное меню — <b>{player.name}</b> (ур. {player.lvl}):",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery, db: Database):
    player = await db.load_player(callback.from_user.id)
    hands = player.hands.name if player.hands else "Пусто"
    text = (
        f"<b>СТАТИСТИКА</b>\n"
        f"Имя: <b>{player.name}</b> ({player.unit_class})\n"
        f"Уровень: {player.lvl} (Опыт: {player.exp}/100)\n"
        f"ОЗ: {player.health}/{player.max_health}\n\n"
        f"Сила: {player.strength} | Инт: {player.intelligence}\n"
        f"Броня: {player.armor} | Сопр: {player.resistance}\n"
        f"Скор: {player.speed} | Навык: {player.skill}\n"
        f"Удача: {player.luck} | Конст: {player.constitution}\n\n"
        f"В руках: {hands}\n"
        f"Деньги: {player.inventory.currency}"
    )
    await callback.message.edit_text(text, reply_markup=back_to_menu_kb(), parse_mode="HTML")
    await callback.answer()


# ==================== ИНВЕНТАРЬ (ВНЕ БОЯ И В БОЮ) ====================

async def get_current_player(user_id: int, db: Database):
    """Берёт игрока из активного боя (если он в бою) или загружает из БД."""
    if user_id in ACTIVE_BATTLES:
        return ACTIVE_BATTLES[user_id]["player"]
    return await db.load_player(user_id)


@router.callback_query(F.data == "inv:open")
async def open_inventory(callback: CallbackQuery, db: Database):
    player = await get_current_player(callback.from_user.id, db)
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
async def inspect_slot(callback: CallbackQuery, db: Database):
    slot_index = int(callback.data.split(":")[2])
    player = await get_current_player(callback.from_user.id, db)
    item = player.inventory.slots[slot_index]

    if item is None:
        hands_name = player.hands.name if player.hands else "Пусто"
        await callback.message.edit_text(
            f"Ячейка №{slot_index + 1} пуста.\nВ руках: <b>{hands_name}</b>",
            reply_markup=empty_slot_kb(slot_index, player.hands is not None),
            parse_mode="HTML",
        )
    else:
        details = (
            f"<b>{item.name}</b>\n"
            f"Прочность: {item.durability}/{item.max_durability}\n"
        )
        if isinstance(item, Weapon):
            dmg_type = "Магический" if item.damage_type == "magical" else "Физический"
            details += f"Урон: {item.damage} | Вес: {item.weight} | Тип: {dmg_type}\n"
        details += f"\n<i>{item.description}</i>"

        await callback.message.edit_text(
            details,
            reply_markup=item_details_kb(slot_index, item),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("inv:put:"))
async def put_weapon_in_slot(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id
    slot_index = int(callback.data.split(":")[2])
    player = await get_current_player(user_id, db)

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
async def use_or_equip_slot(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id
    slot_index = int(callback.data.split(":")[2])
    in_battle = user_id in ACTIVE_BATTLES
    player = await get_current_player(user_id, db)
    item = player.inventory.slots[slot_index]

    if item is None:
        await callback.answer("Слот пуст!", show_alert=True)
        return

    # 1. Экипировка оружия — не закрывает инвентарь, но фиксирует действие в бою
    if isinstance(item, Weapon):
        player.inventory.slots[slot_index] = player.hands
        player.hands = item

        if in_battle:
            ACTIVE_BATTLES[user_id]["inv_action"] = True
        else:
            await db.save_player(user_id, player)

        await callback.answer(f"Экипировано: {item.name}")
        await open_inventory(callback, db)
        return

    # 2. Использование зелья — в бою мгновенно завершает ход игрока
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

        use_msg = f"🧪 {player.name} использует <b>{item.name}</b> и восстанавливает {restored} ОЗ!"

        if in_battle:
            battle = ACTIVE_BATTLES[user_id]
            battle["inv_action"] = False
            await callback.answer(f"+{restored} ОЗ!")
            await finish_pve_turn_after_enemy(callback, db, battle, [use_msg])
        else:
            await db.save_player(user_id, player)
            await callback.answer(f"Восстановлено {restored} ОЗ!")
            await open_inventory(callback, db)

@router.callback_query(F.data == "inv:close")
async def close_inventory(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id

    if user_id not in ACTIVE_BATTLES:
        await show_menu(callback, db)
        return

    battle = ACTIVE_BATTLES[user_id]
    player = battle["player"]
    enemy = battle["enemy"]

    if battle.get("inv_action"):
        battle["inv_action"] = False
        hands = player.hands.name if player.hands else "голые руки"
        await finish_pve_turn_after_enemy(
            callback, db, battle, [f"{player.name} меняет снаряжение (в руках: <b>{hands}</b>)."]
        )
    else:
        await callback.message.edit_text(
            format_battle_hud(player, enemy, "Ты закрыл инвентарь. Твой ход!"),
            reply_markup=battle_kb(),
            parse_mode="HTML",
        )
    await callback.answer()

# ==================== ДУЭЛЬ С БОТОМ (PvE) ====================

@router.callback_query(F.data == "battle_pve")
async def start_pve(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id
    player = await db.load_player(user_id)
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


@router.callback_query(F.data == "pve:analyze")
async def pve_analyze(callback: CallbackQuery):
    battle = ACTIVE_BATTLES.get(callback.from_user.id)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    p = battle["player"]
    e = battle["enemy"]
    p_wpn = f"{p.hands.name} ({p.hands.durability}/{p.hands.max_durability})" if p.hands else "Пусто"
    e_wpn = f"{e.hands.name} ({e.hands.durability}/{e.hands.max_durability})" if e.hands else "Пусто"

    analysis = (
        f"<b>АНАЛИЗ (Игрок vs Враг)</b>\n"
        f"Класс: {p.unit_class} vs {e.unit_class}\n"
        f"Ур: {p.lvl} vs {e.lvl} | ОЗ: {p.health}/{p.max_health} vs {e.health}/{e.max_health}\n"
        f"Сила: {p.strength} vs {e.strength} | Инт: {p.intelligence} vs {e.intelligence}\n"
        f"Броня: {p.armor} vs {e.armor} | Сопр: {p.resistance} vs {e.resistance}\n"
        f"Скор: {p.speed} vs {e.speed} | Навык: {p.skill} vs {e.skill}\n"
        f"Удача: {p.luck} vs {e.luck}\n"
        f"Оружие: {p_wpn} vs {e_wpn}"
    )
    await callback.message.edit_text(
        format_battle_hud(p, e, analysis),
        reply_markup=battle_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "pve:flee")
async def pve_flee(callback: CallbackQuery, db: Database):
    user_id = callback.from_user.id
    battle = ACTIVE_BATTLES.pop(user_id, None)
    if not battle:
        await callback.answer("Бой уже завершён.", show_alert=True)
        return

    player = battle["player"]
    gained = int(battle["exp"] / 2 + 0.5)
    player.gain_exp(gained)
    player.health = player.max_health
    await db.save_player(user_id, player)

    await callback.message.edit_text(
        f"<b>{player.name}</b> покидает сражение.\nПолучено опыта: +{gained}\nЗдоровье восстановлено.",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("give"))
async def admin_give_item(message: Message, db: Database):
    admin_id = int(os.getenv("ADMIN_ID", 0))
    if message.from_user.id != admin_id:
        return  # Игнорируем команду от обычных игроков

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
    if not target_player:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    # Ищем первый пустой слот в инвентаре
    for i, slot in enumerate(target_player.inventory.slots):
        if slot is None:
            new_item = create_item(item_id)
            target_player.inventory.slots[i] = new_item
            await db.save_player(target_id, target_player)
            await message.answer(
                f"Предмет <b>{new_item.name}</b> выдан игроку <b>{target_player.name}</b> ({target_username}) в слот {i + 1}!",
                parse_mode="HTML",
            )
            return

    await message.answer(f"У игрока <b>{target_player.name}</b> забит весь инвентарь!", parse_mode="HTML")


@router.message(Command("msg"))
async def admin_send_message(message: Message, db: Database):
    admin_id = int(os.getenv("ADMIN_ID", 0))
    if message.from_user.id != admin_id:
        return

    # Разбиваем сообщение на 3 части: "/msg", "@username", "весь остальной текст"
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer(
            "Формат: <code>/msg @username Текст сообщения</code>",
            parse_mode="HTML",
        )
        return

    _, target_username, text_to_send = parts
    target_id, target_player = await db.load_player_by_username(target_username)

    if not target_player:
        await message.answer(f"Игрок {target_username} не найден в базе.")
        return

    try:
        await message.bot.send_message(
            target_id,
            f"<b>Сообщение от создателя игры:</b>\n\n{text_to_send}",
            parse_mode="HTML",
        )
        await message.answer(f"Сообщение успешно отправлено игроку <b>{target_player.name}</b> ({target_username}).", parse_mode="HTML")
    except Exception as e:
        await message.answer(f"Не удалось отправить (возможно, игрок заблокировал бота): {e}")


@router.message(Command("broadcast"))
async def admin_broadcast(message: Message, db: Database):
    admin_id = int(os.getenv("ADMIN_ID", 0))
    if message.from_user.id != admin_id:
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
            pass  # Если кто-то заблокировал бота, просто пропускаем

    await message.answer(f"Рассылка завершена. Доставлено: {sent_count} из {len(player_ids)}.")
