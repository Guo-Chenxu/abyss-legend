from items import (
    ARMORS,
    CONSUMABLES,
    WEAPONS,
    Armor,
    Consumable,
    Item,
    Weapon,
    get_items_for_floor,
)


def item_names(items):
    return {item.name for item in items}


def test_base_item_description_returns_name():
    item = Item(name="测试物品", char="*")

    assert item.name == "测试物品"
    assert item.char == "*"
    assert item.description == "测试物品"


def test_weapon_attributes_and_char():
    weapon = Weapon(name="测试剑", atk_bonus=5, min_floor=2, max_floor=7)

    assert weapon.name == "测试剑"
    assert weapon.char == "/"
    assert weapon.atk_bonus == 5
    assert weapon.min_floor == 2
    assert weapon.max_floor == 7


def test_armor_attributes_and_char():
    armor = Armor(name="测试甲", def_bonus=3, min_floor=4, max_floor=9)

    assert armor.name == "测试甲"
    assert armor.char == "["
    assert armor.def_bonus == 3
    assert armor.min_floor == 4
    assert armor.max_floor == 9


def test_consumable_chars_for_heal_and_non_heal_effects():
    heal = Consumable(name="测试药水", effect="heal_15")
    fireball = Consumable(name="测试卷轴", effect="fireball")

    assert heal.char == "!"
    assert fireball.char == "?"


def test_item_list_sizes():
    assert len(WEAPONS) == 7
    assert len(ARMORS) == 6
    assert len(CONSUMABLES) == 4


def test_consumable_descriptions_are_exact():
    descriptions = {item.effect: item.description for item in CONSUMABLES}

    assert descriptions == {
        "heal_15": "恢复 30% HP（至少 15 HP）",
        "heal_full": "完全恢复 HP",
        "fireball": "对视野内最近敌人造成 20 点固定伤害",
        "teleport": "传送到当前层随机位置",
    }


def test_weapon_description_uses_bounded_floor_range():
    weapon = Weapon(name="测试剑", atk_bonus=6, min_floor=4, max_floor=10)

    assert weapon.description == "ATK +6 | 出现于 4-10 层 | 武器"


def test_weapon_description_uses_open_ended_floor_range_for_999():
    weapon = Weapon(name="混沌战锤", atk_bonus=25, min_floor=21, max_floor=999)

    assert weapon.description == "ATK +25 | 出现于 21+ 层 | 武器"


def test_armor_description_uses_bounded_floor_range():
    armor = Armor(name="测试甲", def_bonus=5, min_floor=5, max_floor=12)

    assert armor.description == "DEF +5 | 出现于 5-12 层 | 护甲"


def test_armor_description_uses_open_ended_floor_range_for_999():
    armor = Armor(name="虚空护盾", def_bonus=18, min_floor=21, max_floor=999)

    assert armor.description == "DEF +18 | 出现于 21+ 层 | 护甲"


def test_floor_1_contains_starter_weapon_and_consumables_only_for_later_items():
    items = get_items_for_floor(1)
    names = item_names(items)

    assert "匕首" in names
    assert "圣剑" not in names
    assert sum(isinstance(item, Consumable) for item in items) == 4


def test_floor_10_contains_floor_8_weapon_and_armor():
    names = item_names(get_items_for_floor(10))

    assert "圣剑" in names
    assert "龙鳞甲" in names


def test_floor_11_contains_floor_11_weapon_and_armor():
    names = item_names(get_items_for_floor(11))

    assert "深渊之刃" in names
    assert "暗影战甲" in names


def test_floor_20_excludes_floor_21_items():
    names = item_names(get_items_for_floor(20))

    assert "混沌战锤" not in names
    assert "虚空护盾" not in names


def test_floor_21_contains_floor_21_items():
    names = item_names(get_items_for_floor(21))

    assert "混沌战锤" in names
    assert "虚空护盾" in names
