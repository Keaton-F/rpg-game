import random
from typing import Any

from src.characters import (
    BASE_CHARACTER_CLASSES,
    PROMOTED_CHARACTER_CLASSES,
    STARTING_WEAPONS,
    Character,
    UnitClassConstructor,
)
from src.item_data import ITEM_DATA
from src.items import Item, Weapon
from src.progression import set_level

WEAPONS_BY_CATEGORY: dict[str, list[str]] = {}
for _item_id, _info in ITEM_DATA.items():
    if _info.get("type") == "weapon":
        WEAPONS_BY_CATEGORY.setdefault(str(_info["category"]), []).append(_item_id)


def create_item(item_id: str) -> Item:
    """Создаёт экземпляр предмета или оружия по его идентификатору из ITEM_DATA."""
    item_data = ITEM_DATA[item_id].copy()
    item_type = item_data.pop("type")

    if item_type == "weapon":
        return Weapon(
            item_id=item_id,
            **item_data,
        )

    if item_type == "item":
        return Item(
            item_id=item_id,
            **item_data,
        )

    raise ValueError(f"Неизвестный тип предмета: {item_type}")


def create_item_from_data(item_data: dict[str, Any] | None) -> Item | None:
    """Восстанавливает предмет из словаря сохранения с учётом оставшейся прочности."""
    if item_data is None:
        return None

    item_id = str(item_data["id"])
    item = create_item(item_id)
    item.durability = int(item_data["durability"])

    return item


def create_player(character_class: UnitClassConstructor, name: str, sex: str = "male", level: int = 1) -> Character:
    """Создаёт персонажа игрока, выдаёт стартовое оружие, начальный капитал и прокачивает до целевого уровня."""
    created_player = character_class(name, sex)
    created_player.inventory.currency = 1000

    weapon_id = STARTING_WEAPONS[character_class.__name__]
    created_player.hands = create_item(weapon_id)

    set_level(created_player, level)

    return created_player


def create_enemy(player: Character) -> Character:
    """
    Создаёт случайного противника под уровень и ранг игрока.
    Высокоуровневые враги могут владеть продвинутым оружием и носить в сумке зелья или редкую Печать Мастера.
    """
    pool = PROMOTED_CHARACTER_CLASSES if player.tier == "promoted" else BASE_CHARACTER_CLASSES
    enemy_class = random.choice(list(pool.values()))
    created_enemy = enemy_class("Враг")

    enemy_level = max(1, random.randint(player.lvl - 2, player.lvl + 2))
    set_level(created_enemy, enemy_level)

    specialty = random.choice(created_enemy.specialties)
    cat_weapons = WEAPONS_BY_CATEGORY.get(specialty, [STARTING_WEAPONS[enemy_class.__name__]])

    weapon_id = STARTING_WEAPONS[enemy_class.__name__]
    if len(cat_weapons) >= 3:
        roll = random.randint(1, 100)
        if (player.tier == "promoted" or enemy_level >= 25) and roll <= 25:
            weapon_id = cat_weapons[2]
        elif (player.tier == "promoted" or enemy_level >= 12) and roll <= 55:
            weapon_id = cat_weapons[1]

    weapon = create_item(weapon_id)
    if weapon.max_durability > 10:
        weapon.durability = random.randint(max(5, weapon.max_durability // 2), weapon.max_durability)
    created_enemy.hands = weapon

    slot_idx = 0
    if random.randint(1, 100) <= 40:
        created_enemy.inventory.slots[slot_idx] = create_item("healing_potion")
        slot_idx += 1

    if random.randint(1, 100) <= 5 and slot_idx < len(created_enemy.inventory.slots):
        created_enemy.inventory.slots[slot_idx] = create_item("master_seal")

    return created_enemy
