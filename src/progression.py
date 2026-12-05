from src.characters import Character


def set_level(character: Character, level: int) -> None:
    """Повышает уровень персонажа до указанного значения через стандартную прокачку."""
    while character.lvl < level:
        character.level_up()
