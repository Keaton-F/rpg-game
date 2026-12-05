from src.items import Item


class Inventory:
    """Хранилище предметов и золота персонажа."""

    def __init__(self) -> None:
        """Создаёт пустой инвентарь на 5 ячеек с нулевым балансом."""
        self.slots: list[Item | None] = [None] * 5
        self.currency: int = 0
