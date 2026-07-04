from dataclasses import dataclass


@dataclass
class Item:
    name: str
    char: str

    @property
    def description(self) -> str:
        return self.name


def _floor_range(min_floor: int, max_floor: int) -> str:
    if max_floor == 999:
        return f"{min_floor}+"
    return f"{min_floor}-{max_floor}"


class Weapon(Item):

    def __init__(self, name: str, atk_bonus: int, min_floor: int, max_floor: int = 999):
        super().__init__(name=name, char="/")
        self.atk_bonus = atk_bonus
        self.min_floor = min_floor
        self.max_floor = max_floor

    @property
    def description(self) -> str:
        return f"ATK +{self.atk_bonus} | 出现于 {_floor_range(self.min_floor, self.max_floor)} 层 | 武器"


class Armor(Item):

    def __init__(self, name: str, def_bonus: int, min_floor: int, max_floor: int = 999):
        super().__init__(name=name, char="[")
        self.def_bonus = def_bonus
        self.min_floor = min_floor
        self.max_floor = max_floor

    @property
    def description(self) -> str:
        return f"DEF +{self.def_bonus} | 出现于 {_floor_range(self.min_floor, self.max_floor)} 层 | 护甲"


CONSUMABLE_DESCRIPTIONS = {
    "heal_15": "恢复 30% HP（至少 15 HP）",
    "heal_full": "完全恢复 HP",
    "fireball": "对视野内最近敌人造成 20 点固定伤害",
    "teleport": "传送到当前层随机位置",
}


class Consumable(Item):

    def __init__(self, name: str, effect: str):
        char = "!" if effect.startswith("heal") else "?"
        super().__init__(name=name, char=char)
        self.effect = effect

    @property
    def description(self) -> str:
        return CONSUMABLE_DESCRIPTIONS[self.effect]


WEAPONS = [
    Weapon("匕首", atk_bonus=2, min_floor=1),
    Weapon("短剑", atk_bonus=4, min_floor=2),
    Weapon("长剑", atk_bonus=6, min_floor=4),
    Weapon("战斧", atk_bonus=9, min_floor=6),
    Weapon("圣剑", atk_bonus=13, min_floor=8),
    Weapon("深渊之刃", atk_bonus=18, min_floor=11),
    Weapon("混沌战锤", atk_bonus=25, min_floor=21),
]

ARMORS = [
    Armor("皮甲", def_bonus=1, min_floor=1),
    Armor("锁甲", def_bonus=3, min_floor=3),
    Armor("板甲", def_bonus=5, min_floor=5),
    Armor("龙鳞甲", def_bonus=8, min_floor=8),
    Armor("暗影战甲", def_bonus=12, min_floor=11),
    Armor("虚空护盾", def_bonus=18, min_floor=21),
]

CONSUMABLES = [
    Consumable("红药水", effect="heal_15"),
    Consumable("金药水", effect="heal_full"),
    Consumable("火球卷轴", effect="fireball"),
    Consumable("传送卷轴", effect="teleport"),
]


def get_items_for_floor(floor: int) -> list[Item]:
    equipment = [
        item
        for item in [*WEAPONS, *ARMORS]
        if item.min_floor <= floor
    ]
    return [*equipment, *CONSUMABLES]
