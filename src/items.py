class Item:
    """Базовый класс любого предмета (расходника или снаряжения)."""

    def __init__(
        self,
        item_id: str,
        name: str,
        durability: int,
        max_durability: int,
        description: str,
        heal: int | None = None,
    ) -> None:
        """Инициализирует базовые параметры предмета."""
        self.item_id = item_id
        self.name = name
        self.durability = durability
        self.max_durability = max_durability
        self.description = description
        self.heal = heal

    def use(self) -> str | bool:
        """Уменьшает прочность предмета на 1 и возвращает сообщение при поломке."""
        self.durability = max(self.durability - 1, 0)

        if self.durability == 0:
            return f"{self.name} был уничтожен"

        return False


class Weapon(Item):
    """Класс оружия с характеристиками урона, веса, категории и дистанции боя."""

    def __init__(
        self,
        item_id: str,
        name: str,
        durability: int,
        max_durability: int,
        description: str,
        damage: int,
        weight: int,
        damage_type: str,
        category: str,
        can_melee: bool,
        can_ranged: bool,
        lifesteal: float = 0.0,
    ) -> None:
        """Инициализирует боевые параметры оружия."""
        super().__init__(
            item_id,
            name,
            durability,
            max_durability,
            description,
        )

        self.damage = damage
        self.weight = weight
        self.damage_type = damage_type
        self.category = category
        self.can_melee = can_melee
        self.can_ranged = can_ranged
        self.lifesteal = lifesteal
