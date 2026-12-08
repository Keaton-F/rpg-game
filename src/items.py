class Item:
    """Базовый класс любого предмета (расходника или снаряжения)."""

    def __init__(
        self,
        item_id: str,
        name: str,
        durability: int,
        max_durability: int,
        description: str,
        price: int = 0,
        heal: int | None = None,
    ) -> None:
        """Инициализирует базовые параметры предмета."""
        self.item_id = item_id
        self.name = name
        self.durability = durability
        self.max_durability = max_durability
        self.description = description
        self.price = price
        self.heal = heal

    def get_sell_price(self) -> int:
        """Рассчитывает цену продажи с учётом налога 20% и оставшейся прочности."""
        if self.price <= 0 or self.max_durability <= 0:
            return 0
        base_sell = self.price * 0.8
        condition_ratio = self.durability / self.max_durability
        return int(base_sell * condition_ratio)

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
        price: int = 0,
        lifesteal: float = 0.0,
    ) -> None:
        """Инициализирует боевые параметры оружия."""
        super().__init__(
            item_id,
            name,
            durability,
            max_durability,
            description,
            price=price,
        )

        self.damage = damage
        self.weight = weight
        self.damage_type = damage_type
        self.category = category
        self.can_melee = can_melee
        self.can_ranged = can_ranged
        self.lifesteal = lifesteal
