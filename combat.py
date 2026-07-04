import random


def calc_damage(attacker_atk, defender_def) -> int:
    raw = attacker_atk - defender_def + random.randint(-1, 2)
    return max(1, raw)


def player_attack(player, enemy) -> str:
    damage = calc_damage(player.total_atk, enemy.defense)
    enemy.hp -= damage
    if enemy.hp <= 0:
        enemy.hp = 0
        enemy.alive = False
        return f"你击败了{enemy.name}!"
    return f"你对{enemy.name}造成了{damage}点伤害。"


def enemy_attack(enemy, player) -> str:
    damage = calc_damage(enemy.atk, player.total_def)
    player.hp -= damage
    if player.hp <= 0:
        player.hp = 0
        player.alive = False
        return f"{enemy.name}击败了你!"
    return f"{enemy.name}对你造成了{damage}点伤害。"
