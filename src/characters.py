import random

from src.inventory import Inventory


class Character:
    def __init__(
        self,
        name,
        unit_class,
        health,
        strength,
        intelligence,
        armor,
        resistance,
        speed,
        skill,
        luck,
        constitution,
        growth_rates,
        sex="male",
    ):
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

        self.hands = None
        self.inventory = Inventory()

    def level_up(self) -> dict[str, int]:
        """
        Повышает уровень персонажа и возвращает словарь прироста характеристик:
        {"health": 1, "strength": 0, ...} (разница между новым и старым значением).
        """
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

    def gain_exp(self, amount) -> dict[str, int]:
        """
        Начисляет опыт. Если уровень повысился (один или несколько раз),
        возвращает суммарный словарь прироста всех характеристик.
        Если уровень не повысился — возвращает пустой словарь {}.
        """
        self.exp += amount
        total_gains: dict[str, int] = {}

        while self.exp >= 100:
            self.exp -= 100
            gains = self.level_up()
            for stat, diff in gains.items():
                total_gains[stat] = total_gains.get(stat, 0) + diff

        return total_gains


    @classmethod
    def from_dict(cls, data):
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


class Spy(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Шпион",
            16,
            4,
            3,
            1,
            1,
            10,
            8,
            3,
            5,
            {
                "health": 30,
                "strength": 30,
                "intelligence": 10,
                "armor": 10,
                "resistance": 10,
                "speed": 80,
                "skill": 70,
                "luck": 25,
            },
            sex,
        )


class Knight(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Рыцарь",
            23,
            6,
            1,
            6,
            2,
            4,
            5,
            1,
            8,
            {
                "health": 60,
                "strength": 40,
                "intelligence": 5,
                "armor": 65,
                "resistance": 40,
                "speed": 15,
                "skill": 25,
                "luck": 15,
            },
            sex,
        )


class Mercenary(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Наёмник",
            21,
            5,
            1,
            3,
            0,
            6,
            6,
            1,
            7,
            {
                "health": 65,
                "strength": 45,
                "intelligence": 5,
                "armor": 30,
                "resistance": 10,
                "speed": 45,
                "skill": 35,
                "luck": 15,
            },
            sex,
        )


class Mage(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Маг",
            15,
            2,
            6,
            0,
            5,
            6,
            6,
            0,
            5,
            {
                "health": 45,
                "strength": 15,
                "intelligence": 70,
                "resistance": 60,
                "speed": 35,
                "skill": 45,
                "luck": 15,
            },
            sex,
        )


class Shaman(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Шаман",
            18,
            3,
            8,
            0,
            6,
            3,
            4,
            2,
            6,
            {
                "health": 55,
                "strength": 20,
                "intelligence": 85,
                "resistance": 70,
                "speed": 10,
                "skill": 20,
                "luck": 10,
            },
            sex,
        )


class Monk(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Монах",
            13,
            2,
            5,
            0,
            7,
            5,
            7,
            3,
            4,
            {
                "health": 35,
                "strength": 15,
                "intelligence": 50,
                "resistance": 75,
                "speed": 30,
                "skill": 60,
                "luck": 20,
            },
            sex,
        )


class Swordsman(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Мечник",
            17,
            6,
            2,
            1,
            1,
            9,
            9,
            2,
            5,
            {
                "health": 45,
                "strength": 55,
                "intelligence": 5,
                "armor": 20,
                "resistance": 10,
                "speed": 75,
                "skill": 75,
                "luck": 15,
            },
            sex,
        )


class Bandit(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Разбойник",
            20,
            7,
            1,
            1,
            0,
            5,
            4,
            2,
            7,
            {
                "health": 60,
                "strength": 65,
                "intelligence": 5,
                "armor": 15,
                "resistance": 5,
                "speed": 30,
                "skill": 30,
                "luck": 20,
            },
            sex,
        )


class Soldier(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Солдат",
            26,
            5,
            2,
            3,
            1,
            5,
            6,
            1,
            7,
            {
                "health": 75,
                "strength": 40,
                "intelligence": 5,
                "armor": 35,
                "resistance": 10,
                "speed": 30,
                "skill": 45,
                "luck": 10,
            },
            sex,
        )


class Archer(Character):
    def __init__(self, name, sex="male"):
        super().__init__(
            name,
            "Лучник",
            17,
            4,
            3,
            1,
            1,
            7,
            9,
            3,
            5,
            {
                "health": 45,
                "strength": 30,
                "intelligence": 10,
                "armor": 15,
                "resistance": 10,
                "speed": 55,
                "skill": 85,
                "luck": 20,
            },
            sex,
        )


CHARACTER_CLASSES = {
    "Spy": Spy,
    "Knight": Knight,
    "Mercenary": Mercenary,
    "Mage": Mage,
    "Shaman": Shaman,
    "Monk": Monk,
    "Swordsman": Swordsman,
    "Bandit": Bandit,
    "Soldier": Soldier,
    "Archer": Archer,
}

STARTING_WEAPONS = {
    "Knight": "spear",
    "Archer": "bow",
    "Mage": "fire_tome",
    "Shaman": "dark_tome",
    "Bandit": "axe",
    "Swordsman": "sword",
    "Soldier": "spear",
    "Spy": "sword",
    "Mercenary": "axe",
    "Monk": "light_tome",
}

CLASS_DESCRIPTIONS = {
    "Spy": "Мастер скрытности и молниеносных выпадов. Обладает высочайшей скоростью и отличным навыком, благодаря чему часто уклоняется и контратакует, но уступает в защите.",
    "Knight": "Тяжелобронированный воин передовой. Высокий запас здоровья и крепкая броня позволяют уверенно держать удар, однако низкая мобильность помешает уклоняться от мощных атак.",
    "Mercenary": "Сбалансированный боец с хорошим здоровьем, силой и скоростью. Уверенно чувствует себя в затяжных дуэлях и стабильно попадает по цели.",
    "Mage": "Заклинатель стихий. Наносит магический урон, игнорирующий физическую броню, но обладает слабым здоровьем и почти не защищён от физических атак.",
    "Shaman": "Адепт тёмной магии с колоссальным интеллектом и высоким сопротивлением чарам. Медлителен, но каждый его удар несёт огромную угрозу.",
    "Monk": "Духовный воин с высоким сопротивлением магии и отличным навыком. Полагается на точность магии света и веру, компенсируя скромный запас здоровья.",
    "Swordsman": "Искусный дуэлянт. Сочетает высокую скорость, смертоносный навык и достойную силу, что делает его мастером критических ударов и контратак.",
    "Bandit": "Свирепый боец с огромной физической силой и высоким здоровьем. Предпочитает тяжёлые топоры и сокрушительные удары, жертвуя точностью и защитой.",
    "Soldier": "Закалённый пехотинец с самым большим запасом здоровья и надёжной броней. Универсален и устойчив в ближнем бою.",
    "Archer": "Меткий стрелок с выдающимся навыком и высокой удачей. Редко промахивается и часто наносит критические удары, уязвим в ближнем бою.",
}
