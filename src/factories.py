import random
from typing import Any

from src.characters import BASE_CHARACTER_CLASSES, STARTING_WEAPONS, Character, UnitClassConstructor
from src.item_data import ITEM_DATA
from src.items import Item, Weapon
from src.progression import set_level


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
    """Создаёт случайного противника с уровнем в диапазоне ±2 от уровня игрока."""
    enemy_class = random.choice(list(BASE_CHARACTER_CLASSES.values()))
    created_enemy = enemy_class("Враг")

    weapon_id = STARTING_WEAPONS[enemy_class.__name__]
    created_enemy.hands = create_item(weapon_id)

    enemy_level = max(1, random.randint(player.lvl - 2, player.lvl + 2))
    set_level(created_enemy, enemy_level)

    return created_enemy
