import random
from typing import Any, Protocol, cast

from src.class_data import CLASS_DATA
from src.inventory import Inventory
from src.items import Item


class Character:
    """Базовый класс игрового персонажа и противника."""

    def __init__(
        self,
        name: str,
        unit_class: str,
        health: int,
        strength: int,
        intelligence: int,
        armor: int,
        resistance: int,
        speed: int,
        skill: int,
        luck: int,
        constitution: int,
        growth_rates: dict[str, int],
        sex: str = "male",
    ) -> None:
        """Инициализирует характеристики, уровень и пустой инвентарь персонажа."""
        self.name = name
        self.unit_class = unit_class
        self.sex = sex

        self.lvl = 1
        self.exp = 0

        self.health = health
        self.max_health = health
        self.strength = strength
        self.intelligence = intelligence
        self.armor = armor
        self.resistance = resistance
        self.speed = speed
        self.skill = skill
        self.luck = luck
        self.constitution = constitution

        self.growth_rates = growth_rates

        self.hands: Item | None = None
        self.inventory = Inventory()

    def level_up(self) -> dict[str, int]:
        """Повышает уровень персонажа и возвращает словарь прироста характеристик."""
        old_stats = {
            "health": self.max_health,
            "strength": self.strength,
            "intelligence": self.intelligence,
            "armor": self.armor,
            "resistance": self.resistance,
            "speed": self.speed,
            "skill": self.skill,
            "luck": self.luck,
            "constitution": self.constitution,
        }

        self.lvl += 1

        for stat, chance in self.growth_rates.items():
            if random.randint(1, 100) <= chance:
                if stat == "health":
                    self.max_health += 1
                    self.health += 1
                else:
                    setattr(self, stat, getattr(self, stat) + 1)

        new_stats = {
            "health": self.max_health,
            "strength": self.strength,
            "intelligence": self.intelligence,
            "armor": self.armor,
            "resistance": self.resistance,
            "speed": self.speed,
            "skill": self.skill,
            "luck": self.luck,
            "constitution": self.constitution,
        }

        return {stat: new_stats[stat] - old_stats[stat] for stat in old_stats}

    def gain_exp(self, amount: int) -> dict[str, int]:
        """Начисляет опыт и возвращает суммарный прирост характеристик при повышении уровня."""
        self.exp += amount
        total_gains: dict[str, int] = {}

        while self.exp >= 100:
            self.exp -= 100
            gains = self.level_up()
            for stat, diff in gains.items():
                total_gains[stat] = total_gains.get(stat, 0) + diff

        return total_gains

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Character":
        """Восстанавливает экземпляр персонажа из словаря сохранения."""
        character = cls.__new__(cls)

        character.name = data["name"]
        character.unit_class = data["unit_class"]
        character.sex = data["sex"]

        character.lvl = data["lvl"]
        character.exp = data["exp"]

        character.health = data["health"]
        character.max_health = data["max_health"]
        character.strength = data["strength"]
        character.intelligence = data["intelligence"]
        character.armor = data["armor"]
        character.resistance = data["resistance"]
        character.speed = data["speed"]
        character.skill = data["skill"]
        character.luck = data["luck"]
        character.constitution = data["constitution"]

        character.growth_rates = data["growth_rates"]
        character.hands = data["hands"]

        inventory_data = data["inventory"]
        character.inventory = Inventory()
        character.inventory.slots = inventory_data["slots"]
        character.inventory.currency = inventory_data["currency"]

        return character


class UnitClassConstructor(Protocol):
    """Протокол конструктора игрового класса персонажа."""

    __name__: str

    def __call__(self, name: str, sex: str = "male") -> Character:
        pass

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Character:
        pass


def _build_unit_class(class_key: str) -> UnitClassConstructor:
    """Динамически создаёт подкласс Character на основе конфигурации из CLASS_DATA."""
    cfg = CLASS_DATA[class_key]

    class UnitClass(Character):
        def __init__(self, name: str, sex: str = "male") -> None:
            super().__init__(
                name=name,
                unit_class=cfg["unit_class"],
                growth_rates=cfg["growth_rates"].copy(),
                sex=sex,
                **cfg["base_stats"],
            )

    UnitClass.__name__ = class_key
    UnitClass.__qualname__ = class_key
    return cast(UnitClassConstructor, UnitClass)


CHARACTER_CLASSES: dict[str, UnitClassConstructor] = {key: _build_unit_class(key) for key in CLASS_DATA}

STARTING_WEAPONS: dict[str, str] = {key: str(cfg["starting_weapon"]) for key, cfg in CLASS_DATA.items()}

CLASS_DESCRIPTIONS: dict[str, str] = {key: str(cfg["description"]) for key, cfg in CLASS_DATA.items()}
