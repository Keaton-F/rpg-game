import html

STAT_LABELS = [
    ("health", "Макс. ОЗ"),
    ("strength", "Сила"),
    ("intelligence", "Интеллект"),
    ("armor", "Броня"),
    ("resistance", "Сопрот."),
    ("speed", "Скорость"),
    ("skill", "Навык"),
    ("luck", "Удача"),
    ("constitution", "Конституц."),
]


def format_stats_card(player) -> str:
    """Формирует красивую моноширинную карточку статистики персонажа."""
    hands = player.hands.name if player.hands else "Пусто"
    hp_str = f"{player.health}/{player.max_health}"

    rows = [
        f"{'Уровень':<11} | {player.lvl} ({player.exp}/100 exp)",
        f"{'Здоровье':<11} | {hp_str}",
        f"{'-' * 28}",
        f"{'Сила':<11} | {player.strength}",
        f"{'Интеллект':<11} | {player.intelligence}",
        f"{'Броня':<11} | {player.armor}",
        f"{'Сопрот.':<11} | {player.resistance}",
        f"{'Скорость':<11} | {player.speed}",
        f"{'Навык':<11} | {player.skill}",
        f"{'Удача':<11} | {player.luck}",
        f"{'Конституц.':<11} | {player.constitution}",
    ]

    table = "\n".join(rows)
    return (
        f"<b>ХАРАКТЕРИСТИКИ ПЕРСОНАЖА</b>\n"
        f"Герой: <b>{player.name}</b> ({player.unit_class})\n"
        f"<pre>{table}</pre>\n"
        f"В руках: <b>{hands}</b>\n"
        f"Золото: <b>{player.inventory.currency}</b>"
    )


def format_level_up_table(player, old_lvl: int, gains: dict[str, int]) -> str:
    """
    Формирует табличку повышения уровня в стиле Fire Emblem:
    показывает текущее значение и стрелочку ↑ +N у выросших характеристик.
    """
    if not gains:
        return ""

    rows = [f"Уровень: {old_lvl} -> {player.lvl}", "-" * 28]

    for stat_key, label in STAT_LABELS:
        current_val = player.max_health if stat_key == "health" else getattr(player, stat_key)
        diff = gains.get(stat_key, 0)
        arrow = f"↑ +{diff}" if diff > 0 else "  -"
        rows.append(f"{label:<11} | {current_val:<4} {arrow}")

    table = "\n".join(rows)
    return f"\n\n<b>УРОВЕНЬ ПОВЫШЕН!</b>\n<pre>{table}</pre>"


def format_user_mention(user_id: int, label: str) -> str:
    """Создаёт кликабельное Telegram-упоминание пользователя по его ID с безопасным экранированием текста."""
    safe_label = html.escape(label)
    return f'<a href="tg://user?id={user_id}">{safe_label}</a>'
