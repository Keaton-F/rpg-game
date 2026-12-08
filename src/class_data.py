from typing import Any

CLASS_DATA: dict[str, dict[str, Any]] = {
    "Spy": {
        "unit_class": "Шпион",
        "starting_weapon": "sword",
        "combat_style": "physical",
        "specialty": "sword",
        "description": (
            "Мастер скрытности и молниеносных выпадов. Обладает высочайшей скоростью и отличным навыком, "
            "благодаря чему часто уклоняется и контратакует, но уступает в защите."
        ),
        "base_stats": {
            "health": 16,
            "strength": 4,
            "intelligence": 3,
            "armor": 1,
            "resistance": 1,
            "speed": 10,
            "skill": 8,
            "luck": 3,
            "constitution": 5,
        },
        "growth_rates": {
            "health": 30,
            "strength": 30,
            "intelligence": 10,
            "armor": 10,
            "resistance": 10,
            "speed": 80,
            "skill": 70,
            "luck": 25,
        },
    },
    "Knight": {
        "unit_class": "Рыцарь",
        "starting_weapon": "spear",
        "combat_style": "physical",
        "specialty": "spear",
        "description": (
            "Тяжелобронированный воин передовой. Высокий запас здоровья и крепкая броня позволяют уверенно "
            "держать удар, однако низкая мобильность помешает уклоняться от мощных атак."
        ),
        "base_stats": {
            "health": 23,
            "strength": 6,
            "intelligence": 1,
            "armor": 6,
            "resistance": 2,
            "speed": 4,
            "skill": 5,
            "luck": 1,
            "constitution": 8,
        },
        "growth_rates": {
            "health": 60,
            "strength": 40,
            "intelligence": 5,
            "armor": 65,
            "resistance": 40,
            "speed": 15,
            "skill": 25,
            "luck": 15,
        },
    },
    "Mercenary": {
        "unit_class": "Наёмник",
        "starting_weapon": "axe",
        "combat_style": "physical",
        "specialty": "axe",
        "description": (
            "Сбалансированный боец с хорошим здоровьем, силой и скоростью. Уверенно чувствует себя в затяжных "
            "дуэлях и стабильно попадает по цели."
        ),
        "base_stats": {
            "health": 21,
            "strength": 5,
            "intelligence": 1,
            "armor": 3,
            "resistance": 0,
            "speed": 6,
            "skill": 6,
            "luck": 1,
            "constitution": 7,
        },
        "growth_rates": {
            "health": 65,
            "strength": 45,
            "intelligence": 5,
            "armor": 30,
            "resistance": 10,
            "speed": 45,
            "skill": 35,
            "luck": 15,
        },
    },
    "Mage": {
        "unit_class": "Маг",
        "starting_weapon": "fire_tome",
        "combat_style": "magical",
        "specialty": "elemental",
        "description": (
            "Заклинатель стихий. Наносит магический урон, игнорирующий физическую броню, но обладает слабым "
            "здоровьем и почти не защищён от физических атак."
        ),
        "base_stats": {
            "health": 15,
            "strength": 2,
            "intelligence": 6,
            "armor": 0,
            "resistance": 5,
            "speed": 6,
            "skill": 6,
            "luck": 0,
            "constitution": 5,
        },
        "growth_rates": {
            "health": 45,
            "strength": 15,
            "intelligence": 70,
            "resistance": 60,
            "speed": 35,
            "skill": 45,
            "luck": 15,
        },
    },
    "Shaman": {
        "unit_class": "Шаман",
        "starting_weapon": "dark_tome",
        "combat_style": "magical",
        "specialty": "dark",
        "description": (
            "Адепт тёмной магии с колоссальным интеллектом и высоким сопротивлением чарам. Медлителен, но каждый "
            "его удар несёт огромную угрозу."
        ),
        "base_stats": {
            "health": 18,
            "strength": 3,
            "intelligence": 8,
            "armor": 0,
            "resistance": 6,
            "speed": 3,
            "skill": 4,
            "luck": 2,
            "constitution": 6,
        },
        "growth_rates": {
            "health": 55,
            "strength": 20,
            "intelligence": 85,
            "resistance": 70,
            "speed": 10,
            "skill": 20,
            "luck": 10,
        },
    },
    "Monk": {
        "unit_class": "Монах",
        "starting_weapon": "light_tome",
        "combat_style": "magical",
        "specialty": "light",
        "description": (
            "Духовный воин с высоким сопротивлением магии и отличным навыком. Полагается на точность магии света "
            "и веру, компенсируя скромный запас здоровья."
        ),
        "base_stats": {
            "health": 13,
            "strength": 2,
            "intelligence": 5,
            "armor": 0,
            "resistance": 7,
            "speed": 5,
            "skill": 7,
            "luck": 3,
            "constitution": 4,
        },
        "growth_rates": {
            "health": 35,
            "strength": 15,
            "intelligence": 50,
            "resistance": 75,
            "speed": 30,
            "skill": 60,
            "luck": 20,
        },
    },
    "Swordsman": {
        "unit_class": "Мечник",
        "starting_weapon": "sword",
        "combat_style": "physical",
        "specialty": "sword",
        "description": (
            "Искусный дуэлянт. Сочетает высокую скорость, смертоносный навык и достойную силу, что делает его "
            "мастером критических ударов и контратак."
        ),
        "base_stats": {
            "health": 17,
            "strength": 6,
            "intelligence": 2,
            "armor": 1,
            "resistance": 1,
            "speed": 9,
            "skill": 9,
            "luck": 2,
            "constitution": 5,
        },
        "growth_rates": {
            "health": 45,
            "strength": 55,
            "intelligence": 5,
            "armor": 20,
            "resistance": 10,
            "speed": 75,
            "skill": 75,
            "luck": 15,
        },
    },
    "Bandit": {
        "unit_class": "Разбойник",
        "starting_weapon": "axe",
        "combat_style": "physical",
        "specialty": "axe",
        "description": (
            "Свирепый боец с огромной физической силой и высоким здоровьем. Предпочитает тяжёлые топоры и "
            "сокрушительные удары, жертвуя точностью и защитой."
        ),
        "base_stats": {
            "health": 30,
            "strength": 7,
            "intelligence": 1,
            "armor": 1,
            "resistance": 0,
            "speed": 5,
            "skill": 4,
            "luck": 2,
            "constitution": 7,
        },
        "growth_rates": {
            "health": 70,
            "strength": 65,
            "intelligence": 5,
            "armor": 15,
            "resistance": 5,
            "speed": 30,
            "skill": 30,
            "luck": 20,
        },
    },
    "Soldier": {
        "unit_class": "Солдат",
        "starting_weapon": "spear",
        "combat_style": "physical",
        "specialty": "spear",
        "description": (
            "Закалённый пехотинец с самым большим запасом здоровья и надёжной броней. Универсален и устойчив в "
            "ближнем бою."
        ),
        "base_stats": {
            "health": 26,
            "strength": 5,
            "intelligence": 2,
            "armor": 3,
            "resistance": 1,
            "speed": 5,
            "skill": 6,
            "luck": 1,
            "constitution": 7,
        },
        "growth_rates": {
            "health": 75,
            "strength": 40,
            "intelligence": 5,
            "armor": 35,
            "resistance": 10,
            "speed": 30,
            "skill": 45,
            "luck": 10,
        },
    },
    "Archer": {
        "unit_class": "Лучник",
        "starting_weapon": "bow",
        "combat_style": "ranged",
        "specialty": "bow",
        "description": (
            "Меткий стрелок с выдающимся навыком и высокой удачей. Редко промахивается и часто наносит критические "
            "удары, уязвим в ближнем бою."
        ),
        "base_stats": {
            "health": 17,
            "strength": 4,
            "intelligence": 3,
            "armor": 1,
            "resistance": 1,
            "speed": 7,
            "skill": 9,
            "luck": 3,
            "constitution": 5,
        },
        "growth_rates": {
            "health": 45,
            "strength": 30,
            "intelligence": 10,
            "armor": 15,
            "resistance": 10,
            "speed": 55,
            "skill": 85,
            "luck": 20,
        },
    },
}

ENEMY_DEFEAT_QUOTES: list[str] = [
    "Невероятно... Твоя сила...",
    "Н-невозможно! Как же так...",
    "Гх... Проиграл.",
    "Мы.. ещё сразимся..",
    "Ахх ты! ..сволочь.",
    "Твою же...",
]
