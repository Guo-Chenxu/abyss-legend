from combat import calc_damage, enemy_attack, player_attack
from entities import Enemy, Player
from items import Armor, Weapon


def make_test_enemy(hp=10, atk=4, defense=1):
    return Enemy(
        name="测试敌人",
        char="e",
        hp=hp,
        max_hp=hp,
        atk=atk,
        defense=defense,
        xp_value=5,
        min_floor=1,
        max_floor=999,
    )


def test_calc_damage_minimum_is_one_with_huge_defense(monkeypatch):
    randint_calls = []

    def fake_randint(low, high):
        randint_calls.append((low, high))
        return -1

    monkeypatch.setattr("combat.random.randint", fake_randint)

    assert calc_damage(attacker_atk=1, defender_def=999) == 1
    assert randint_calls == [(-1, 2)]


def test_calc_damage_uses_expected_random_range(monkeypatch):
    damages = []
    randint_calls = []

    for random_bonus in [-1, 0, 1, 2]:
        def fake_randint(low, high, bonus=random_bonus):
            randint_calls.append((low, high))
            return bonus

        monkeypatch.setattr("combat.random.randint", fake_randint)
        damages.append(calc_damage(attacker_atk=10, defender_def=3))

    assert damages == [6, 7, 8, 9]
    assert randint_calls == [(-1, 2), (-1, 2), (-1, 2), (-1, 2)]


def test_player_attack_reduces_enemy_hp_and_returns_damage_message(monkeypatch):
    monkeypatch.setattr("combat.random.randint", lambda low, high: 0)
    player = Player()
    player.weapon = Weapon(name="测试剑", atk_bonus=4, min_floor=1)
    enemy = make_test_enemy(hp=10, defense=2)

    message = player_attack(player, enemy)

    assert enemy.hp == 3
    assert enemy.alive is True
    assert "伤害" in message


def test_player_attack_kills_enemy_and_returns_defeat_message(monkeypatch):
    monkeypatch.setattr("combat.random.randint", lambda low, high: 0)
    player = Player()
    enemy = make_test_enemy(hp=4, defense=1)

    message = player_attack(player, enemy)

    assert enemy.hp == 0
    assert enemy.alive is False
    assert "击败" in message


def test_enemy_attack_reduces_player_hp_and_returns_damage_message(monkeypatch):
    monkeypatch.setattr("combat.random.randint", lambda low, high: 0)
    player = Player()
    player.armor = Armor(name="测试甲", def_bonus=3, min_floor=1)
    enemy = make_test_enemy(atk=9)

    message = enemy_attack(enemy, player)

    assert player.hp == 25
    assert player.alive is True
    assert "伤害" in message


def test_enemy_attack_kills_player_and_returns_defeat_message(monkeypatch):
    monkeypatch.setattr("combat.random.randint", lambda low, high: 0)
    player = Player()
    player.hp = 3
    enemy = make_test_enemy(atk=5)

    message = enemy_attack(enemy, player)

    assert player.hp == 0
    assert player.alive is False
    assert "击败" in message
