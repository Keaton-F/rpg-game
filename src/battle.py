import random

from src.items import Weapon
from src.ui import show_battle_analysis, show_inventory


def attack(attacker, defender, ranged_shot: bool = False):
    """
    Выполняет атаку одного персонажа на другого и возвращает
    кортеж: (количество_урона, текстовый_лог_атаки).
    """
    weapon_damage = 0
    attack_power = attacker.strength
    defense = defender.armor
    lifesteal_rate = 0.0

    if isinstance(attacker.hands, Weapon):
        weapon_damage = attacker.hands.damage
        lifesteal_rate = attacker.hands.lifesteal

        if attacker.hands.damage_type == "magical":
            attack_power = attacker.intelligence
            defense = defender.resistance

    _, atk_skill, acc_penalty = attacker.get_effective_stats()
    def_speed, def_skill, _ = defender.get_effective_stats()

    is_nomad_ranged = attacker.__class__.__name__ == "Nomad" and attacker.has_ranged_weapon
    if is_nomad_ranged:
        acc_penalty += 10
    elif ranged_shot and attacker.has_ranged_weapon:
        acc_penalty += 15

    accuracy = int(60 + (atk_skill - def_speed) * 5 + attacker.luck - acc_penalty + 0.5)
    accuracy = max(0, accuracy)

    convert = 0.0
    if accuracy > 100:
        convert = (accuracy - 100) / 10
        accuracy = 100

    critical_chance = int((atk_skill / max(def_skill, 1)) * 3 + convert + attacker.luck + 0.5)

    dice = random.randint(1, 100)

    action_title = (
        f"{attacker.name} совершает выстрел на дистанции!"
        if (is_nomad_ranged or (ranged_shot and attacker.has_ranged_weapon))
        else f"{attacker.name} атакует!"
    )

    log = [
        action_title,
        f"{'Меткость атакующего:':<25}{accuracy}%",
        f"{'Шанс крит. попадания:':<25}{critical_chance}%",
        f"{'Урон атакующего:':<25}{attack_power + weapon_damage}",
        f"{'Защита противника:':<25}{defense}",
        f"ОЗ {defender.name}: {defender.health}/{defender.max_health}\n",
    ]

    if dice <= accuracy:
        critical_dice = random.randint(1, 100)

        if critical_dice <= critical_chance:
            log.append(f"{attacker.name} в ярости! Сокрушительная атака!")
            attack_power *= 2
        else:
            log.append("Успешная атака!")

        damage = max(attack_power + weapon_damage - defense, 0)
        defender.health = max(defender.health - damage, 0)

        healed_amount = 0
        if lifesteal_rate > 0 and damage > 0:
            raw_heal = int(damage * lifesteal_rate)
            old_hp = attacker.health
            attacker.health = min(attacker.health + raw_heal, attacker.max_health)
            healed_amount = attacker.health - old_hp

        broken_weapon_name = None
        if attacker.hands is not None:
            weapon_name = attacker.hands.name
            if attacker.hands.use():
                attacker.hands = None
                broken_weapon_name = weapon_name

        log.append(f"Нанесено урона: {damage}")
        if healed_amount > 0:
            log.append(
                f"Похищено здоровья: +{healed_amount} (ОЗ {attacker.name}: {attacker.health}/{attacker.max_health})"
            )
        log.append(f"ОЗ {defender.name}: {max(defender.health, 0)}/{defender.max_health}")

        if broken_weapon_name:
            log.append(f"{broken_weapon_name} сломалось и было уничтожено!")
    else:
        damage = 0
        log.append("Промах!")
        log.append(f"{defender.name} увернулся от атаки, не получив никаких повреждений.")
        log.append(f"ОЗ {defender.name}: {defender.health}/{defender.max_health}")

    return damage, "\n".join(log)


def try_counterattack(attacker, defender, ranged_shot: bool = False):
    """
    Проверяет возможность контратаки защищающегося персонажа.
    При выстреле на дистанции (или атаке Кочевника с луком) ответить может только боец с дальнобойным оружием.
    """
    is_ranged_evade = (attacker.__class__.__name__ == "Nomad" and attacker.has_ranged_weapon) or (
        ranged_shot and attacker.has_ranged_weapon
    )

    if is_ranged_evade and not defender.has_ranged_weapon:
        return ""

    atk_speed, _, _ = attacker.get_effective_stats()
    def_speed, _, _ = defender.get_effective_stats()

    chance = 20 + (def_speed - atk_speed) * 5
    chance = max(0, min(chance, 100))

    health_percent = int(defender.health / (defender.max_health / 100) + 0.5)
    chance = int(chance / 100 * health_percent + 0.5)

    if random.randint(1, 100) <= chance:
        _, counter_log = attack(defender, attacker)
        return f"\n{defender.name} контратакует!\n{counter_log}"

    return ""


def attack_steps(attacker, defender, ranged_shot: bool = False) -> list[str]:
    """
    Выполняет атаку с учётом дистанции, перевеса, специализации и вампиризма,
    возвращая список отдельных сообщений-этапов.
    """
    steps = []

    weapon_damage = 0
    attack_power = attacker.strength
    defense = defender.armor
    lifesteal_rate = 0.0

    if isinstance(attacker.hands, Weapon):
        weapon_damage = attacker.hands.damage
        lifesteal_rate = attacker.hands.lifesteal

        if attacker.hands.damage_type == "magical":
            attack_power = attacker.intelligence
            defense = defender.resistance

    _, atk_skill, acc_penalty = attacker.get_effective_stats()
    def_speed, def_skill, _ = defender.get_effective_stats()

    is_nomad_ranged = attacker.__class__.__name__ == "Nomad" and attacker.has_ranged_weapon
    is_ranged_evade = is_nomad_ranged or (ranged_shot and attacker.has_ranged_weapon)

    if is_nomad_ranged:
        acc_penalty += 10
    elif ranged_shot and attacker.has_ranged_weapon:
        acc_penalty += 15

    accuracy = max(0, int(60 + (atk_skill - def_speed) * 5 + attacker.luck - acc_penalty + 0.5))
    convert = 0.0
    if accuracy > 100:
        convert = (accuracy - 100) / 10
        accuracy = 100

    critical_chance = int((atk_skill / max(def_skill, 1)) * 3 + convert + attacker.luck + 0.5)

    # Блок 1: Объявление атаки
    header_action = (
        f"<b>{attacker.name}</b> совершает выстрел на дистанции!"
        if is_ranged_evade
        else f"<b>{attacker.name}</b> атакует!"
    )
    steps.append(
        f"{header_action}\n"
        f"Меткость: {accuracy}% | Шанс крита: {critical_chance}%\n"
        f"Сила удара: {attack_power + weapon_damage} | Защита врага: {defense}"
    )

    # Блок 2: Результат атаки
    dice = random.randint(1, 100)
    if dice <= accuracy:
        critical_dice = random.randint(1, 100)
        if critical_dice <= critical_chance:
            header = f"<b>{attacker.name} в ярости! Взгляд полон гнева.. Сокрушительный удар!</b>"
            attack_power *= 2
        else:
            header = "<b>Успешная атака!</b>"

        damage = max(attack_power + weapon_damage - defense, 0)
        defender.health = max(defender.health - damage, 0)

        lifesteal_text = ""
        if lifesteal_rate > 0 and damage > 0:
            raw_heal = int(damage * lifesteal_rate)
            old_hp = attacker.health
            attacker.health = min(attacker.health + raw_heal, attacker.max_health)
            healed_amount = attacker.health - old_hp
            if healed_amount > 0:
                lifesteal_text = (
                    f"\nПохищено здоровья: <b>+{healed_amount}</b> "
                    f"(ОЗ {attacker.name}: <b>{attacker.health}/{attacker.max_health}</b>)"
                )

        broken_text = ""
        if attacker.hands is not None:
            weapon_name = attacker.hands.name
            if attacker.hands.use():
                attacker.hands = None
                broken_text = f"\nОружие «{weapon_name}» окончательно износилось, и больше невозможно использовать!"

        steps.append(
            f"{header}\n"
            f"Нанесено урона: <b>{damage}</b>\n"
            f"ОЗ {defender.name}: <b>{max(defender.health, 0)}/{defender.max_health}</b>{lifesteal_text}{broken_text}"
        )
    else:
        steps.append(
            f"<b>Промах!</b>\n"
            f"{defender.name} увернулся от атаки.\n"
            f"ОЗ {defender.name}: <b>{defender.health}/{defender.max_health}</b>"
        )

    # Блоки 3 и 4: Контратака (если защитник жив и дистанция позволяет ответить)
    if defender.health > 0:
        if is_ranged_evade and not defender.has_ranged_weapon:
            steps.append(f"<i>{defender.name} не может контратаковать на такой дистанции!</i>")
        else:
            atk_speed, _, _ = attacker.get_effective_stats()
            def_speed_now, _, _ = defender.get_effective_stats()

            chance = max(0, min(20 + (def_speed_now - atk_speed) * 5, 100))
            health_percent = int(defender.health / (defender.max_health / 100) + 0.5)
            chance = int(chance / 100 * health_percent + 0.5)

            if random.randint(1, 100) <= chance:
                counter_steps = attack_steps(defender, attacker)
                counter_steps[0] = f"<b>КОНТРАТАКА!</b>\n{counter_steps[0]}"
                steps.extend(counter_steps[:2])

    return steps


def battle_loop(player, enemy):
    """
    Запускает консольный цикл сражения между игроком и противником.
    """
    battle_exp = 0

    print(f"""\n\n\n\n\n
========================================
              НАЧАЛО БОЯ
========================================
{player.name} ({player.unit_class})    VS
{enemy.name} ({enemy.unit_class})
========================================
""")

    while player.health > 0 and enemy.health > 0:
        print(f"""
----------------------------------------
{player.name}{" ОЗ:":<8}{player.health}/{player.max_health}
----------------------------------------
{enemy.name}{" ОЗ:":<8}{enemy.health}/{enemy.max_health}
----------------------------------------
1. Удар
2. Инвентарь
3. Анализ противника
4. Побег
""")

        user_input = input("Выбери действие: ")

        if user_input == "1":
            _, log = attack(player, enemy)
            print("\n\n\n\n\n" + log)

            if enemy.health > 0:
                counter_log = try_counterattack(player, enemy)
                if counter_log:
                    print(counter_log)

            battle_exp += 10

            if enemy.health <= 0:
                print(f"""
{enemy.name} повержен!
{player.name} одержал победу!
""")

                player.gain_exp(battle_exp)

                print(f"Получено опыта: {battle_exp}")
                break

            input("\nНажми Enter, чтобы продолжить.")

            _, enemy_log = attack(enemy, player)
            print("\n\n\n\n\n" + enemy_log)

            if player.health > 0:
                player_counter_log = try_counterattack(enemy, player)
                if player_counter_log:
                    print(player_counter_log)

            battle_exp += 2

            if player.health <= 0:
                print(f"""
{player.name} теряет сознание...
Поражение.
""")
                break

            input("\nНажми Enter, чтобы продолжить.")

        elif user_input == "2":
            turn_spent = show_inventory(player, in_battle=True)

            if not turn_spent:
                continue

            input("\nНажми Enter, чтобы продолжить.")

            _, enemy_log = attack(enemy, player)
            print("\n\n\n\n\n" + enemy_log)

            if player.health > 0:
                player_counter_log = try_counterattack(enemy, player)
                if player_counter_log:
                    print(player_counter_log)

            battle_exp += 2

            if player.health <= 0:
                print(f"""
{player.name} теряет сознание...
Поражение.
""")
                break

            input("\nНажми Enter, чтобы продолжить.")

        elif user_input == "3":
            show_battle_analysis(player, enemy)

        elif user_input == "4":
            battle_exp = int(battle_exp / 2 + 0.5)
            player.gain_exp(battle_exp)

            print(f"""
{player.name} покидает сражение.
Бой завершён.
Получено опыта: {battle_exp} exp.
""")
            break

        else:
            print("Ошибка ввода: необходимо выбрать 1, 2, 3 или 4.")

    player.health = player.max_health
    print("Здоровье восстановлено.")
