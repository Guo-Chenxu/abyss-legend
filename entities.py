from dataclasses import dataclass


def xp_required_for_level(level: int) -> int:
    return 80 + 50 * (level - 1)


class Player:

    def __init__(self):
        self.name = "勇者"
        self.max_hp = 30
        self.hp = self.max_hp
        self.atk = 5
        self.defense = 1
        self.level = 1
        self.xp = 0
        self.xp_to_next = xp_required_for_level(self.level)
        self.gold = 0
        self.inventory = []
        self.weapon = None
        self.armor = None
        self.x = 0
        self.y = 0
        self.alive = True

    @property
    def total_atk(self) -> int:
        if self.weapon is None:
            return self.atk
        return self.atk + self.weapon.atk_bonus

    @property
    def total_def(self) -> int:
        if self.armor is None:
            return self.defense
        return self.defense + self.armor.def_bonus

    @property
    def max_inventory(self) -> int:
        return 8 + (self.level - 1)

    def gain_xp(self, amount: int) -> bool:
        self.xp += amount
        leveled_up = False
        while self.xp >= self.xp_to_next:
            self._level_up()
            leveled_up = True
        return leveled_up

    def _level_up(self):
        self.xp -= self.xp_to_next
        self.level += 1
        self.xp_to_next = xp_required_for_level(self.level)
        self.max_hp += 8
        self.hp = self.max_hp
        self.atk += 2
        self.defense += 1


@dataclass
class Enemy:
    name: str
    char: str
    hp: int
    max_hp: int
    atk: int
    defense: int
    xp_value: int
    min_floor: int
    max_floor: int
    x: int = 0
    y: int = 0
    alive: bool = True
    turns_not_seen: int = 0
    is_boss: bool = False
    last_known_player_x: int | None = None
    last_known_player_y: int | None = None


def make_enemy(template: Enemy, floor: int) -> Enemy:
    chapter = (floor - 1) // 10
    chapter_mult = 1.1 ** chapter
    floor_hp_mult = 1 + 0.1 * (floor - 1)
    floor_atk_mult = 1 + 0.05 * (floor - 1)

    scaled_hp = int(template.max_hp * floor_hp_mult * chapter_mult)
    scaled_atk = int(template.atk * floor_atk_mult * chapter_mult)
    scaled_def = int(template.defense + floor // 5)

    return Enemy(
        name=template.name,
        char=template.char,
        hp=scaled_hp,
        max_hp=scaled_hp,
        atk=scaled_atk,
        defense=scaled_def,
        xp_value=template.xp_value,
        min_floor=template.min_floor,
        max_floor=template.max_floor,
    )


ENEMY_TEMPLATES = [
    Enemy("老鼠", char="r", hp=5, max_hp=5, atk=2, defense=0, xp_value=5, min_floor=1, max_floor=999),
    Enemy("哥布林", char="g", hp=12, max_hp=12, atk=4, defense=1, xp_value=15, min_floor=1, max_floor=999),
    Enemy("兽人", char="o", hp=20, max_hp=20, atk=7, defense=2, xp_value=30, min_floor=3, max_floor=999),
    Enemy("巨魔", char="T", hp=35, max_hp=35, atk=11, defense=4, xp_value=55, min_floor=6, max_floor=999),
    Enemy("暗影巨龙", char="D", hp=90, max_hp=90, atk=15, defense=8, xp_value=500, min_floor=11, max_floor=999),
    Enemy("亡灵骑士", char="K", hp=60, max_hp=60, atk=16, defense=7, xp_value=120, min_floor=11, max_floor=999),
    Enemy("深渊领主", char="L", hp=100, max_hp=100, atk=24, defense=12, xp_value=200, min_floor=21, max_floor=999),
]


def get_enemies_for_floor(floor: int) -> list[Enemy]:
    return [enemy for enemy in ENEMY_TEMPLATES if enemy.min_floor <= floor]
