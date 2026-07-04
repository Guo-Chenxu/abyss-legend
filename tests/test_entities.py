import pytest

from entities import Enemy, Player, ENEMY_TEMPLATES, get_enemies_for_floor, make_enemy
from items import Armor, Weapon


def enemy_names(enemies):
    return {enemy.name for enemy in enemies}


def enemy_template_values():
    return [
        (
            enemy.name,
            enemy.char,
            enemy.hp,
            enemy.max_hp,
            enemy.atk,
            enemy.defense,
            enemy.xp_value,
            enemy.min_floor,
            enemy.max_floor,
        )
        for enemy in ENEMY_TEMPLATES
    ]


def test_player_initial_attributes():
    player = Player()

    assert player.name == "勇者"
    assert player.hp == 30
    assert player.max_hp == 30
    assert player.atk == 5
    assert player.defense == 1
    assert player.level == 1
    assert player.xp == 0
    assert player.xp_to_next == 80
    assert player.gold == 0
    assert player.inventory == []
    assert player.weapon is None
    assert player.armor is None
    assert player.x == 0
    assert player.y == 0
    assert player.alive is True


def test_player_total_atk_and_def_without_equipment():
    player = Player()

    assert player.total_atk == 5
    assert player.total_def == 1


def test_player_total_atk_and_def_with_equipment():
    player = Player()
    player.weapon = Weapon(name="测试剑", atk_bonus=4, min_floor=1)
    player.armor = Armor(name="测试甲", def_bonus=3, min_floor=1)

    assert player.total_atk == 9
    assert player.total_def == 4


def test_gain_xp_returns_false_without_level_up():
    player = Player()

    leveled = player.gain_xp(79)

    assert leveled is False
    assert player.level == 1
    assert player.xp == 79
    assert player.xp_to_next == 80


def test_gain_xp_returns_true_and_applies_level_up_stats():
    player = Player()

    leveled = player.gain_xp(80)

    assert leveled is True
    assert player.level == 2
    assert player.xp == 0
    assert player.max_hp == 38
    assert player.hp == player.max_hp
    assert player.atk == 7
    assert player.defense == 2
    assert player.xp_to_next == 130


def test_gain_xp_preserves_overflow_xp_after_level_up():
    player = Player()

    leveled = player.gain_xp(85)

    assert leveled is True
    assert player.level == 2
    assert player.xp == 5


def test_player_max_inventory_scales_with_level():
    player = Player()

    assert player.max_inventory == 8
    player.gain_xp(80)
    assert player.max_inventory == 9


def test_enemy_defaults():
    enemy = Enemy(
        name="测试敌人",
        char="e",
        hp=10,
        max_hp=10,
        atk=3,
        defense=1,
        xp_value=5,
        min_floor=1,
        max_floor=999,
    )

    assert enemy.x == 0
    assert enemy.y == 0
    assert enemy.alive is True
    assert enemy.turns_not_seen == 0
    assert enemy.is_boss is False


def test_enemy_templates_exact_values():
    assert enemy_template_values() == [
        ("老鼠", "r", 5, 5, 2, 0, 5, 1, 999),
        ("哥布林", "g", 12, 12, 4, 1, 15, 1, 999),
        ("兽人", "o", 20, 20, 7, 2, 30, 3, 999),
        ("巨魔", "T", 35, 35, 11, 4, 55, 6, 999),
        ("暗影巨龙", "D", 90, 90, 15, 8, 500, 11, 999),
        ("亡灵骑士", "K", 60, 60, 16, 7, 120, 11, 999),
        ("深渊领主", "L", 100, 100, 24, 12, 200, 21, 999),
    ]


def test_get_enemies_for_floor_boundaries():
    floor_10_names = enemy_names(get_enemies_for_floor(10))
    floor_11_names = enemy_names(get_enemies_for_floor(11))
    floor_20_names = enemy_names(get_enemies_for_floor(20))
    floor_21_names = enemy_names(get_enemies_for_floor(21))

    assert "暗影巨龙" not in floor_10_names
    assert "暗影巨龙" in floor_11_names
    assert "亡灵骑士" in floor_11_names
    assert "深渊领主" not in floor_20_names
    assert "深渊领主" in floor_21_names


def test_make_enemy_floor_1_scaling_and_preserved_fields():
    template = ENEMY_TEMPLATES[0]

    enemy = make_enemy(template, floor=1)

    assert enemy is not template
    assert enemy.name == "老鼠"
    assert enemy.char == "r"
    assert enemy.hp == 5
    assert enemy.max_hp == 5
    assert enemy.atk == 2
    assert enemy.defense == 0
    assert enemy.xp_value == 5
    assert enemy.min_floor == 1
    assert enemy.max_floor == 999


@pytest.mark.parametrize(
    ("template_index", "floor", "expected_hp", "expected_atk", "expected_def"),
    [
        (0, 1, 5, 2, 0),       # floor multipliers 1.0, chapter multiplier 1.0
        (0, 5, 7, 2, 1),       # defense adds floor // 5
        (1, 10, 22, 5, 3),     # last floor before chapter 1
        (4, 11, 198, 24, 10),  # chapter 1 applies 1.1 multiplier
        (5, 20, 191, 34, 11),  # floor and chapter scaling together
        (6, 21, 363, 58, 16),  # chapter 2 applies 1.1 ** 2 multiplier
    ],
)
def test_make_enemy_uses_exact_scaling_formula(
    template_index,
    floor,
    expected_hp,
    expected_atk,
    expected_def,
):
    template = ENEMY_TEMPLATES[template_index]

    enemy = make_enemy(template, floor=floor)

    assert enemy.hp == expected_hp
    assert enemy.max_hp == expected_hp
    assert enemy.atk == expected_atk
    assert enemy.defense == expected_def


def test_make_enemy_scaling_matches_formula_for_representative_templates_and_floors():
    representative_cases = [
        (ENEMY_TEMPLATES[0], 1),
        (ENEMY_TEMPLATES[2], 6),
        (ENEMY_TEMPLATES[4], 11),
        (ENEMY_TEMPLATES[5], 20),
        (ENEMY_TEMPLATES[6], 21),
        (ENEMY_TEMPLATES[6], 31),
    ]

    for template, floor in representative_cases:
        chapter = (floor - 1) // 10
        chapter_mult = 1.1 ** chapter
        floor_hp_mult = 1 + 0.1 * (floor - 1)
        floor_atk_mult = 1 + 0.05 * (floor - 1)

        enemy = make_enemy(template, floor=floor)

        assert enemy.hp == int(template.max_hp * floor_hp_mult * chapter_mult)
        assert enemy.max_hp == int(template.max_hp * floor_hp_mult * chapter_mult)
        assert enemy.atk == int(template.atk * floor_atk_mult * chapter_mult)
        assert enemy.defense == int(template.defense + floor // 5)


def test_make_enemy_preserves_template_identity_fields_for_scaled_enemy():
    template = ENEMY_TEMPLATES[6]

    enemy = make_enemy(template, floor=21)

    assert enemy is not template
    assert enemy.name == template.name
    assert enemy.char == template.char
    assert enemy.xp_value == template.xp_value
    assert enemy.min_floor == template.min_floor
    assert enemy.max_floor == template.max_floor
    assert enemy.alive is True
    assert enemy.turns_not_seen == 0
    assert enemy.is_boss is False
