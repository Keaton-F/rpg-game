import random
from typing import Any, Protocol, cast

from src.class_data import CLASS_DATA
from src.inventory import Inventory
from src.items import Item, Weapon

NON_SPECIALTY_ACCURACY_PENALTY = 15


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
        combat_style: str = "physical",
        specialty: str = "sword",
        sex: str = "male",
    ) -> None:
        """Инициализирует характеристики, специализацию, уровень и пустой инвентарь персонажа."""
        self.name = name
        self.unit_class = unit_class
        self.combat_style = combat_style
        self.specialty = specialty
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

    def can_equip_weapon(self, weapon: Weapon) -> tuple[bool, str]:
        """
        Проверяет, может ли персонаж экипировать указанное оружие.
        Возвращает кортеж (разрешено_ли, текст_ошибки_если_запрещено).
        """
        if self.combat_style == "magical":
            if weapon.damage_type != "magical":
                return (
                    False,
                    f"Класс «{self.unit_class}» владеет только магией и не может использовать физическое оружие.",
                )
            return True, ""

        # Физические и стрелковые классы не могут использовать магию
        if weapon.damage_type != "physical":
            return False, f"Класс «{self.unit_class}» не владеет магией и не может использовать фолианты."

        # Обычные физики не могут брать стрелковое оружие (луки доступны только Лучнику)
        if self.combat_style == "physical" and weapon.category == "bow":
            return False, f"Класс «{self.unit_class}» не обучен стрельбе из лука."

        return True, ""

    def get_effective_stats(self) -> tuple[int, int, int]:
        """
        Рассчитывает боевые Скорость и Навык с учётом перевеса оружия,
        а также штраф к финальной меткости при использовании чужой категории оружия.

        Возвращает:
            tuple[int, int, int]: (эффективная_скорость, эффективный_навык, штраф_меткости).
        """
        if not isinstance(self.hands, Weapon):
            return self.speed, self.skill, 0

        overweight = max(self.hands.weight - self.constitution, 0)
        eff_speed = max(self.speed - overweight, 0)
        eff_skill = max(self.skill - overweight, 0)

        accuracy_penalty = NON_SPECIALTY_ACCURACY_PENALTY if self.hands.category != self.specialty else 0
        return eff_speed, eff_skill, accuracy_penalty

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

    def heal_after_battle(self, cost_per_hp: int = 5) -> tuple[int, int]:
        """
        Восстанавливает здоровье персонажа после боя за золото (5 монет за 1 ОЗ).
        Если золота не хватает на полное лечение — лечит на доступную сумму (минимум до 1 ОЗ).

        Возвращает:
            tuple[int, int]: (восстановлено_ОЗ, потрачено_золота).
        """
        missing_hp = max(self.max_health - self.health, 0)
        if missing_hp == 0:
            self.health = max(self.health, 1)
            return 0, 0

        affordable_hp = min(missing_hp, self.inventory.currency // cost_per_hp)
        spent_gold = affordable_hp * cost_per_hp

        self.inventory.currency -= spent_gold
        self.health += affordable_hp

        # Если персонаж остался с 0 ОЗ из-за нехватки золота, поднимаем до 1 ОЗ бесплатно
        if self.health <= 0:
            self.health = 1

        return affordable_hp, spent_gold

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Character":
        """Восстанавливает экземпляр персонажа из словаря сохранения."""
        character = cls.__new__(cls)

        character.name = data["name"]
        character.unit_class = data["unit_class"]
        character.sex = data["sex"]

        # Поддержка старых сохранений без полей combat_style и specialty
        class_cfg = CLASS_DATA.get(data.get("type", ""), {})
        character.combat_style = data.get("combat_style", class_cfg.get("combat_style", "physical"))
        character.specialty = data.get("specialty", class_cfg.get("specialty", "sword"))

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
                combat_style=cfg["combat_style"],
                specialty=cfg["specialty"],
                sex=sex,
                **cfg["base_stats"],
            )

    UnitClass.__name__ = class_key
    UnitClass.__qualname__ = class_key
    return cast(UnitClassConstructor, UnitClass)


CHARACTER_CLASSES: dict[str, UnitClassConstructor] = {key: _build_unit_class(key) for key in CLASS_DATA}

STARTING_WEAPONS: dict[str, str] = {key: str(cfg["starting_weapon"]) for key, cfg in CLASS_DATA.items()}

CLASS_DESCRIPTIONS: dict[str, str] = {key: str(cfg["description"]) for key, cfg in CLASS_DATA.items()}
