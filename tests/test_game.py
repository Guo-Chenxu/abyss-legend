import random

import pytest

import game as game_module
from dungeon import Dungeon, Room, TILE_FLOOR, TILE_STAIRS, TILE_UPSTAIRS, TILE_WALL
from entities import Enemy
from game import FLOOR_CACHE_MAX, Game
from items import ARMORS, CONSUMABLES, WEAPONS, Consumable


@pytest.fixture(autouse=True)
def stable_random():
    random.seed(12345)


def make_open_game(width=8, height=8):
    game = Game()
    game.dungeon = Dungeon(width=width, height=height)
    game.dungeon.tiles = [[TILE_FLOOR for _ in range(width)] for _ in range(height)]
    for x in range(width):
        game.dungeon.tiles[0][x] = TILE_WALL
        game.dungeon.tiles[height - 1][x] = TILE_WALL
    for y in range(height):
        game.dungeon.tiles[y][0] = TILE_WALL
        game.dungeon.tiles[y][width - 1] = TILE_WALL
    game.dungeon.rooms = [Room(1, 1, width - 2, height - 2)]
    game.dungeon.stairs_pos = (width - 2, height - 2)
    game.dungeon.tiles[height - 2][width - 2] = TILE_STAIRS
    game.player.x = 2
    game.player.y = 2
    game.dungeon.compute_fov(game.player.x, game.player.y)
    game.enemies = []
    game.items_on_floor = []
    game.messages = []
    game.state = "playing"
    return game


def test_new_game_initializes_basic_state_and_player_position():
    game = Game()

    game.new_game()

    assert game.floor == 1
    assert game.player.alive is True
    assert game.player.hp == 30
    assert (game.player.x, game.player.y) == game.dungeon.rooms[0].center()
    assert game.current_slot is None
    assert game.total_enemies_on_floor == len(game.enemies)
    assert game.max_floor_reached == 1


def test_add_message_keeps_last_20_messages():
    game = Game()

    for i in range(25):
        game.add_message(f"msg-{i}")

    assert len(game.messages) == 20
    assert game.messages[0] == "msg-5"
    assert game.messages[-1] == "msg-24"


def test_move_player_rejects_wall_and_moves_onto_floor():
    game = make_open_game()
    game.dungeon.tiles[2][1] = TILE_WALL

    assert game.move_player(-1, 0) is False
    assert (game.player.x, game.player.y) == (2, 2)
    assert game.turn == 0

    assert game.move_player(1, 0) is True
    assert (game.player.x, game.player.y) == (3, 2)
    assert game.turn == 1
    assert (3, 2) in game.dungeon.visible


def test_move_player_attacks_enemy_and_rewards_kill():
    game = make_open_game()
    enemy = Enemy("训练假人", "d", hp=1, max_hp=1, atk=0, defense=0, xp_value=80, min_floor=1, max_floor=999, x=3, y=2)
    game.enemies = [enemy]

    assert game.move_player(1, 0) is True

    assert enemy.alive is False
    assert game.kills == 1
    assert game.player.level == 2
    assert any("升级" in message for message in game.messages)
    assert (game.player.x, game.player.y) == (2, 2)


def test_pickup_item_moves_item_to_inventory_and_ends_turn():
    game = make_open_game()
    item = WEAPONS[0]
    game.items_on_floor = [(game.player.x, game.player.y, item)]

    assert game.pickup_item() is True

    assert game.player.inventory == [item]
    assert game.items_on_floor == []
    assert game.messages[-1] == f"拾起了{item.name}"
    assert game.turn == 1


def test_pickup_item_rejects_full_inventory_and_missing_item():
    game = make_open_game()
    game.player.inventory = list(CONSUMABLES) * 2
    assert len(game.player.inventory) == game.player.max_inventory
    game.items_on_floor = [(game.player.x, game.player.y, WEAPONS[0])]

    assert game.pickup_item() is False
    assert game.messages[-1] == "背包已满!"
    assert game.items_on_floor

    game.player.level = 3
    assert game.player.max_inventory == 10
    assert game.pickup_item() is True

    empty_tile_game = make_open_game()
    assert empty_tile_game.pickup_item() is False


def test_use_item_equips_weapon_and_armor_swapping_old_equipment_back_to_inventory():
    game = make_open_game()
    dagger, sword = WEAPONS[0], WEAPONS[1]
    leather, mail = ARMORS[0], ARMORS[1]

    game.player.inventory = [dagger]
    assert game.use_item(0) is True
    assert game.player.weapon is dagger
    assert dagger not in game.player.inventory
    assert "装备了" in game.messages[-1]

    game.player.inventory = [sword]
    assert game.use_item(0) is True
    assert game.player.weapon is sword
    assert dagger in game.player.inventory

    game.player.inventory = [leather]
    assert game.use_item(0) is True
    assert game.player.armor is leather

    game.player.inventory = [mail]
    assert game.use_item(0) is True
    assert game.player.armor is mail
    assert leather in game.player.inventory


def test_use_item_consumables_heal_without_exceeding_max_and_rejects_invalid_index():
    game = make_open_game()
    heal_15 = next(item for item in CONSUMABLES if item.effect == "heal_15")
    heal_full = next(item for item in CONSUMABLES if item.effect == "heal_full")
    game.player.max_hp = 100
    game.player.hp = 60
    game.player.inventory = [heal_15, heal_full]

    assert game.use_item(-1) is False
    assert game.use_item(99) is False

    assert game.use_item(0) is True
    assert game.player.hp == 90
    assert heal_15 not in game.player.inventory

    assert game.use_item(0) is True
    assert game.player.hp == 100
    assert game.player.inventory == []

    game.player.hp = 95
    game.player.inventory = [Consumable("小药", "heal_15")]
    assert game.use_item(0) is True
    assert game.player.hp == 100


def test_drop_item_removes_from_inventory_and_places_at_player_position():
    game = make_open_game()
    item = ARMORS[0]
    game.player.inventory = [item]

    assert game.drop_item(99) is False
    assert game.drop_item(-1) is False
    assert game.drop_item(0) is True

    assert game.player.inventory == []
    assert game.items_on_floor == [(game.player.x, game.player.y, item)]
    assert game.messages[-1] == f"丢弃了{item.name}"


def test_descend_stairs_requires_stairs_updates_floor_and_max_floor():
    game = make_open_game()

    assert game.descend_stairs() is False
    assert game.floor == 1

    game.player.x, game.player.y = game.dungeon.stairs_pos
    assert game.descend_stairs() is True
    assert game.floor == 2
    assert game.max_floor_reached == 2
    assert game.dungeon.upstairs_pos is not None


def test_descend_stairs_blocks_live_boss_but_allows_cleared_boss_floor():
    game = make_open_game()
    game.floor = 10
    game.player.x, game.player.y = game.dungeon.stairs_pos
    boss = Enemy("Boss", "B", hp=10, max_hp=10, atk=1, defense=0, xp_value=1, min_floor=1, max_floor=999, x=3, y=3, is_boss=True)
    game.enemies = [boss]

    assert game.descend_stairs() is False
    assert game.floor == 10
    assert game.messages[-1] == "需要击败Boss才能离开!"

    boss.alive = False
    assert game.descend_stairs() is True
    assert game.floor == 11
    assert game.max_floor_reached == 11


def test_ascend_stairs_requires_floor_above_one_and_upstairs_position():
    game = make_open_game()
    assert game.ascend_stairs() is False
    assert game.messages[-1] == "已在最浅层，无法上行"

    game.floor = 2
    game.dungeon.upstairs_pos = (1, 1)
    game.dungeon.tiles[1][1] = TILE_UPSTAIRS
    assert game.ascend_stairs() is False

    game.player.x, game.player.y = game.dungeon.upstairs_pos
    assert game.ascend_stairs() is True
    assert game.floor == 1


def test_floor_cache_save_serializes_current_floor_and_evicts_lru_entries():
    game = make_open_game()
    game.total_enemies_on_floor = 7
    enemy = Enemy("缓存怪", "c", hp=3, max_hp=5, atk=2, defense=1, xp_value=9, min_floor=1, max_floor=999, x=3, y=3, turns_not_seen=2)
    enemy.last_known_player_x = 2
    enemy.last_known_player_y = 2
    game.enemies = [enemy]
    game.items_on_floor = [(4, 4, WEAPONS[0])]

    game._save_floor_to_cache(1)

    snapshot = game.floor_cache[1]
    assert snapshot["tiles"] == ["".join(row) for row in game.dungeon.tiles]
    assert snapshot["rooms"] == [{"x": 1, "y": 1, "w": 6, "h": 6}]
    assert snapshot["items_on_floor"] == [{"x": 4, "y": 4, "item": WEAPONS[0].name}]
    assert snapshot["enemies"][0]["turns_not_seen"] == 2
    assert snapshot["enemies"][0]["last_known_player_x"] == 2
    assert snapshot["enemies"][0]["last_known_player_y"] == 2
    assert snapshot["total_enemies"] == 7

    for floor in range(2, FLOOR_CACHE_MAX + 3):
        game._save_floor_to_cache(floor)

    assert len(game.floor_cache) == FLOOR_CACHE_MAX
    assert 1 not in game.floor_cache
    assert game.floor_cache_order == list(range(3, FLOOR_CACHE_MAX + 3))


def test_load_or_generate_floor_restores_cached_floor_with_entities_and_items_by_name():
    game = make_open_game()
    room_center = game.dungeon.rooms[0].center()
    game.total_enemies_on_floor = 1
    enemy = Enemy("缓存怪", "c", hp=3, max_hp=5, atk=2, defense=1, xp_value=9, min_floor=1, max_floor=999, x=3, y=3, alive=False, turns_not_seen=2, is_boss=True)
    enemy.last_known_player_x = 2
    enemy.last_known_player_y = 2
    game.enemies = [enemy]
    game.items_on_floor = [(4, 4, ARMORS[0])]
    game.dungeon.explored = {(2, 2), (3, 3)}
    game._save_floor_to_cache(1)

    game.floor = 1
    game.dungeon = Dungeon()
    game.enemies = []
    game.items_on_floor = []
    game._load_or_generate_floor(1)

    assert (game.player.x, game.player.y) == room_center
    assert len(game.enemies) == 1
    restored_enemy = game.enemies[0]
    assert restored_enemy.name == "缓存怪"
    assert restored_enemy.alive is False
    assert restored_enemy.turns_not_seen == 2
    assert restored_enemy.last_known_player_x == 2
    assert restored_enemy.last_known_player_y == 2
    assert restored_enemy.is_boss is True
    assert game.items_on_floor[0][2] is ARMORS[0]
    assert game.total_enemies_on_floor == 1
    assert room_center in game.dungeon.visible


def test_generate_floor_places_upstairs_boss_and_caps_boss_floor_ordinary_enemies():
    game = Game()
    game.floor = 10

    game._generate_floor()

    assert game.dungeon.upstairs_pos is not None
    ux, uy = game.dungeon.upstairs_pos
    assert game.dungeon.tiles[uy][ux] == TILE_UPSTAIRS
    bosses = [enemy for enemy in game.enemies if enemy.is_boss]
    ordinary = [enemy for enemy in game.enemies if not enemy.is_boss]
    assert len(bosses) == 1
    assert bosses[0].name == "暗影巨龙"
    assert len(ordinary) <= 5
    assert game.total_enemies_on_floor == len(game.enemies)


def test_generate_floor_keeps_boss_at_center_when_ordinary_enemy_wants_boss_room_center(monkeypatch):
    class FixedDungeon(Dungeon):
        def __init__(self):
            super().__init__(width=8, height=8)

        def generate(self):
            self.rooms = [Room(1, 1, 3, 3), Room(4, 4, 3, 3)]
            self.tiles = [[TILE_WALL for _ in range(self.width)] for _ in range(self.height)]
            for room in self.rooms:
                for y in range(room.y, room.y + room.h):
                    for x in range(room.x, room.x + room.w):
                        self.tiles[y][x] = TILE_FLOOR
            self.stairs_pos = self.rooms[-1].center()
            sx, sy = self.stairs_pos
            self.tiles[sy][sx] = TILE_STAIRS

    def center_first_shuffle(values):
        if values and isinstance(values[0], tuple) and (5, 5) in values:
            values.remove((5, 5))
            values.insert(0, (5, 5))

    monkeypatch.setattr(game_module, "Dungeon", FixedDungeon)
    monkeypatch.setattr(random, "shuffle", center_first_shuffle)
    monkeypatch.setattr(random, "randint", lambda low, high: 1)

    game = Game()
    game.floor = 10

    game._generate_floor()

    positions = [(enemy.x, enemy.y) for enemy in game.enemies]
    assert len(positions) == len(set(positions))
    bosses = [enemy for enemy in game.enemies if enemy.is_boss]
    assert len(bosses) == 1
    assert (bosses[0].x, bosses[0].y) == game.dungeon.rooms[-1].center()


def test_unseen_enemy_chases_last_known_player_position_not_current_hidden_position():
    game = make_open_game(width=10, height=8)
    game.player.x = 2
    game.player.y = 2
    enemy = Enemy("追踪者", "t", hp=10, max_hp=10, atk=1, defense=0, xp_value=1, min_floor=1, max_floor=999, x=5, y=2)
    game.enemies = [enemy]
    game.dungeon.visible = {(5, 2)}

    game._do_enemy_turns()

    assert (enemy.x, enemy.y) == (4, 2)
    assert enemy.turns_not_seen == 0

    game.player.x = 7
    game.player.y = 5
    game.dungeon.visible = set()

    game._do_enemy_turns()

    assert (enemy.x, enemy.y) == (3, 2)
    assert enemy.turns_not_seen == 1


def test_unseen_enemy_without_last_known_position_does_not_home_to_hidden_player():
    game = make_open_game(width=10, height=8)
    game.player.x = 7
    game.player.y = 5
    enemy = Enemy("未见者", "u", hp=10, max_hp=10, atk=1, defense=0, xp_value=1, min_floor=1, max_floor=999, x=4, y=2)
    game.enemies = [enemy]
    game.dungeon.visible = set()

    game._do_enemy_turns()

    assert (enemy.x, enemy.y) == (4, 2)
    assert enemy.turns_not_seen == 1


def test_apply_fireball_hits_nearest_visible_enemy_and_teleport_moves_player():
    game = make_open_game()
    fireball = next(item for item in CONSUMABLES if item.effect == "fireball")
    teleport = next(item for item in CONSUMABLES if item.effect == "teleport")
    near = Enemy("近", "n", hp=20, max_hp=20, atk=0, defense=0, xp_value=80, min_floor=1, max_floor=999, x=3, y=2)
    far = Enemy("远", "f", hp=30, max_hp=30, atk=0, defense=0, xp_value=1, min_floor=1, max_floor=999, x=5, y=5)
    game.enemies = [far, near]
    game.dungeon.visible.update({(3, 2), (5, 5)})
    game.player.inventory = [fireball]

    assert game.use_item(0) is True
    assert near.alive is False
    assert far.hp == 30
    assert game.kills == 1
    assert game.player.level == 2

    old_position = (game.player.x, game.player.y)
    game.player.inventory = [teleport]
    assert game.use_item(0) is True
    assert (game.player.x, game.player.y) != old_position
    assert game.dungeon.is_walkable(game.player.x, game.player.y)
    assert (game.player.x, game.player.y) in game.dungeon.visible
