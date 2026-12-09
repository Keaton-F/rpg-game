import random
from typing import Any, Protocol, cast

from src.class_data import CLASS_DATA
from src.inventory import Inventory
from src.items import Item, Weapon

NON_SPECIALTY_ACCURACY_PENALTY = 15
MAX_LEVEL = 50
PROMOTION_MIN_LEVEL = 30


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
        specialties: list[str] | None = None,
        is_mounted: bool = False,
        weight_penalty_mult: float = 1.0,
        tier: str = "base",
        sex: str = "male",
    ) -> None:
        """Инициализирует характеристики, специализацию, уровень и пустой инвентарь персонажа."""
        self.name = name
        self.unit_class = unit_class
        self.tier = tier
        self.combat_style = combat_style
        self.specialties = specialties if specialties is not None else ["sword"]
        self.is_mounted = is_mounted
        self.weight_penalty_mult = weight_penalty_mult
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

    @property
    def has_ranged_weapon(self) -> bool:
        """Возвращает True, если в руках у персонажа экипировано оружие дальнего боя."""
        return isinstance(self.hands, Weapon) and self.hands.can_ranged

    def can_equip_weapon(self, weapon: Weapon) -> tuple[bool, str]:
        """
        Проверяет, может ли персонаж экипировать указанное оружие.
        Возвращает кортеж (разрешено_ли, текст_ошибки_если_запрещено).
        """
        if self.combat_style == "hybrid_light":
            if weapon.category in {"sword", "light"}:
                return True, ""
            return False, f"Класс «{self.unit_class}» использует только клинки и магию света."

        if self.combat_style == "hybrid_elemental":
            if weapon.category in {"sword", "elemental"}:
                return True, ""
            return False, f"Класс «{self.unit_class}» использует только клинки и элементальную магию."

        if self.combat_style == "magical":
            if weapon.damage_type != "magical":
                return (
                    False,
                    f"Класс «{self.unit_class}» владеет только магией и не может использовать физическое оружие.",
                )
            return True, ""

        if weapon.damage_type != "physical":
            return False, f"Класс «{self.unit_class}» не владеет магией и не может использовать фолианты."

        if self.combat_style == "physical" and weapon.category == "bow":
            return False, f"Класс «{self.unit_class}» не обучен стрельбе из лука."

        return True, ""

    def get_effective_stats(self) -> tuple[int, int, int]:
        """
        Рассчитывает боевые Скорость и Навык с учётом перевеса оружия (и множителя перевеса класса),
        а также штраф к финальной меткости при использовании чужой категории оружия.

        Возвращает:
            tuple[int, int, int]: (эффективная_скорость, эффективный_навык, штраф_меткости).
        """
        if not isinstance(self.hands, Weapon):
            return self.speed, self.skill, 0

        raw_overweight = max(self.hands.weight - self.constitution, 0)
        overweight = int(raw_overweight * self.weight_penalty_mult)

        eff_speed = max(self.speed - overweight, 0)
        eff_skill = max(self.skill - overweight, 0)

        accuracy_penalty = NON_SPECIALTY_ACCURACY_PENALTY if self.hands.category not in self.specialties else 0
        return eff_speed, eff_skill, accuracy_penalty

    def can_promote(self) -> tuple[bool, str]:
        """Проверяет, может ли персонаж пройти продвижение класса."""
        if self.tier != "base":
            return False, "Персонаж уже достиг продвинутого класса!"
        if self.lvl < PROMOTION_MIN_LEVEL:
            return False, f"Продвижение доступно с {PROMOTION_MIN_LEVEL}-го уровня (сейчас: {self.lvl})."
        options = CLASS_DATA.get(self.__class__.__name__, {}).get("promotes_to", [])
        if not options:
            return False, "Для этого класса не заданы варианты продвижения."
        return True, ""

    def promote(self, target_class_key: str) -> dict[str, int]:
        """
        Переводит персонажа в выбранный продвинутый класс:
        сбрасывает уровень до 1, начисляет разовые бонусы к характеристикам,
        поднимает конституцию до базы нового класса и обновляет способности.
        """
        can_prom, reason = self.can_promote()
        if not can_prom:
            raise ValueError(reason)

        allowed_targets: list[str] = CLASS_DATA[self.__class__.__name__]["promotes_to"]
        if target_class_key not in allowed_targets or target_class_key not in CLASS_DATA:
            raise ValueError(f"Недопустимый класс для продвижения: {target_class_key}")

        target_cfg = CLASS_DATA[target_class_key]
        bonuses: dict[str, int] = target_cfg.get("promotion_bonuses", {})
        gains: dict[str, int] = {}

        for stat, bonus in bonuses.items():
            if stat == "health":
                self.max_health += bonus
                self.health += bonus
            else:
                setattr(self, stat, getattr(self, stat) + bonus)
            gains[stat] = bonus

        target_base_con = int(target_cfg["base_stats"]["constitution"])
        if target_base_con > self.constitution:
            gains["constitution"] = target_base_con - self.constitution
            self.constitution = target_base_con

        self.lvl = 1
        self.exp = 0
        self.tier = "promoted"
        self.unit_class = str(target_cfg["unit_class"])
        self.combat_style = str(target_cfg["combat_style"])
        self.specialties = list(target_cfg["specialties"])
        self.is_mounted = bool(target_cfg["is_mounted"])
        self.weight_penalty_mult = float(target_cfg["weight_penalty_mult"])
        self.growth_rates = dict(target_cfg["growth_rates"])

        self.__class__ = cast(type[Character], CHARACTER_CLASSES[target_class_key])
        return gains

    def level_up(self) -> dict[str, int]:
        """Повышает уровень персонажа (не выше MAX_LEVEL) и возвращает словарь прироста характеристик."""
        if self.lvl >= MAX_LEVEL:
            return {}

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
        if self.lvl >= MAX_LEVEL:
            self.exp = 0
            return {}

        self.exp += amount
        total_gains: dict[str, int] = {}

        while self.exp >= 100 and self.lvl < MAX_LEVEL:
            self.exp -= 100
            gains = self.level_up()
            for stat, diff in gains.items():
                total_gains[stat] = total_gains.get(stat, 0) + diff

        if self.lvl >= MAX_LEVEL:
            self.exp = 0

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

        class_cfg = CLASS_DATA.get(data.get("type", ""), {})
        character.tier = data.get("tier", class_cfg.get("tier", "base"))
        character.combat_style = data.get("combat_style", class_cfg.get("combat_style", "physical"))

        if "specialties" in data:
            character.specialties = data["specialties"]
        elif "specialty" in data:
            character.specialties = [data["specialty"]]
        else:
            character.specialties = list(class_cfg.get("specialties", ["sword"]))

        character.is_mounted = data.get("is_mounted", class_cfg.get("is_mounted", False))
        character.weight_penalty_mult = data.get("weight_penalty_mult", class_cfg.get("weight_penalty_mult", 1.0))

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
                specialties=list(cfg["specialties"]),
                is_mounted=cfg["is_mounted"],
                weight_penalty_mult=cfg["weight_penalty_mult"],
                tier=cfg["tier"],
                sex=sex,
                **cfg["base_stats"],
            )

    UnitClass.__name__ = class_key
    UnitClass.__qualname__ = class_key
    return cast(UnitClassConstructor, UnitClass)


CHARACTER_CLASSES: dict[str, UnitClassConstructor] = {key: _build_unit_class(key) for key in CLASS_DATA}

BASE_CHARACTER_CLASSES: dict[str, UnitClassConstructor] = {
    key: cls for key, cls in CHARACTER_CLASSES.items() if CLASS_DATA[key].get("tier") == "base"
}

PROMOTED_CHARACTER_CLASSES: dict[str, UnitClassConstructor] = {
    key: cls for key, cls in CHARACTER_CLASSES.items() if CLASS_DATA[key].get("tier") == "promoted"
}

STARTING_WEAPONS: dict[str, str] = {key: str(cfg["starting_weapon"]) for key, cfg in CLASS_DATA.items()}

CLASS_DESCRIPTIONS: dict[str, str] = {key: str(cfg["description"]) for key, cfg in CLASS_DATA.items()}
