import json
import os
from typing import Any

from src.characters import CHARACTER_CLASSES, Character
from src.factories import create_item_from_data


def load_character() -> Character | None:
    """Загружает персонажа из локального JSON-файла для консольной версии игры."""
    try:
        with open("data/save.json", "r", encoding="utf-8") as file:
            character_data = json.load(file)

        if not isinstance(character_data, dict):
            return None

        character_type = character_data["type"]
        character_class = CHARACTER_CLASSES[character_type]

        character = character_class.from_dict(character_data)
        character.hands = create_item_from_data(character_data["hands"])

        inventory_data = character_data["inventory"]
        character.inventory.slots = [create_item_from_data(item_data) for item_data in inventory_data["slots"]]

        return character

    except (
        FileNotFoundError,
        json.JSONDecodeError,
        TypeError,
        UnicodeDecodeError,
        KeyError,
    ):
        return None


def save_character(character: Character) -> None:
    """Сохраняет состояние персонажа в локальный файл data/save.json."""
    os.makedirs("data", exist_ok=True)
    character_data: dict[str, Any] = character.__dict__.copy()

    if character.hands is None:
        character_data["hands"] = None
    else:
        character_data["hands"] = {
            "id": character.hands.item_id,
            "durability": character.hands.durability,
        }

    character_data["inventory"] = {
        "slots": [
            (
                None
                if item is None
                else {
                    "id": item.item_id,
                    "durability": item.durability,
                }
            )
            for item in character.inventory.slots
        ],
        "currency": character.inventory.currency,
    }

    character_data["type"] = character.__class__.__name__

    with open("data/save.json", "w", encoding="utf-8") as file:
        json.dump(character_data, file, ensure_ascii=False, indent=4)
