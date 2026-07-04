import json
import sqlite3
from pathlib import Path

import pytest

import save
from dungeon import Dungeon, Room, TILE_FLOOR, TILE_STAIRS, TILE_WALL
from entities import Enemy
from game import Game
from items import ARMORS, CONSUMABLES, WEAPONS


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(save, "DB_PATH", str(tmp_path / "test_save.db"))


def make_saveable_game():
    game = Game()
    game.floor = 3
    game.turn = 7
    game.kills = 4
    game.state = "playing"
    game.max_floor_reached = 5
    game.total_enemies_on_floor = 1

    game.player.hp = 17
    game.player.max_hp = 42
    game.player.atk = 9
    game.player.defense = 3
    game.player.level = 2
    game.player.xp = 12
    game.player.xp_to_next = 130
    game.player.gold = 99
    game.player.x = 2
    game.player.y = 2
    game.player.weapon = WEAPONS[1]
    game.player.armor = ARMORS[0]
    game.player.inventory = [CONSUMABLES[0]]

    dungeon = Dungeon(width=6, height=5)
    dungeon.tiles = [[TILE_FLOOR for _ in range(6)] for _ in range(5)]
    for x in range(6):
        dungeon.tiles[0][x] = TILE_WALL
        dungeon.tiles[4][x] = TILE_WALL
    for y in range(5):
        dungeon.tiles[y][0] = TILE_WALL
        dungeon.tiles[y][5] = TILE_WALL
    dungeon.rooms = [Room(1, 1, 3, 3)]
    dungeon.explored = {(1, 1), (2, 2)}
    dungeon.stairs_pos = (4, 3)
    dungeon.tiles[3][4] = TILE_STAIRS
    dungeon.upstairs_pos = (1, 1)
    game.dungeon = dungeon

    enemy = Enemy(
        "史莱姆", "s", hp=3, max_hp=8, atk=2, defense=1, xp_value=6,
        min_floor=1, max_floor=10, x=3, y=2, alive=True,
        turns_not_seen=2, is_boss=True,
    )
    enemy.last_known_player_x = 2
    enemy.last_known_player_y = 2
    game.enemies = [enemy]
    game.items_on_floor = [(2, 3, ARMORS[1])]
    game.floor_cache = {
        1: {
            "tiles": ["###", "#.#", "###"],
            "rooms": [{"x": 1, "y": 1, "w": 1, "h": 1}],
            "explored": [[1, 1]],
            "stairs_pos": [1, 1],
            "upstairs_pos": None,
            "enemies": [],
            "items_on_floor": [],
            "total_enemies": 0,
        }
    }
    game.floor_cache_order = [1]
    return game


def saved_payload(slot=2):
    with sqlite3.connect(save.DB_PATH) as conn:
        row = conn.execute("SELECT data FROM saves WHERE slot = ?", (slot,)).fetchone()
    return json.loads(row[0])


def test_relative_db_path_from_config_resolves_relative_to_save_module_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(save, "_MODULE_DIR", tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"db_path": "data/relative.db"}), encoding="utf-8")

    assert Path(save._load_db_path()) == tmp_path / "data" / "relative.db"


def test_save_writes_json_with_complete_required_top_level_keys():
    game = make_saveable_game()

    save.save_game(game, 2)

    assert set(saved_payload().keys()) == {
        "version",
        "saved_at",
        "floor",
        "turn",
        "kills",
        "state",
        "player",
        "dungeon",
        "enemies",
        "items_on_floor",
        "floor_cache",
        "floor_cache_order",
        "max_floor_reached",
        "total_enemies_on_floor",
    }


def test_save_load_roundtrip_restores_game_state_and_int_floor_cache_keys():
    original = make_saveable_game()

    save.save_game(original, 2)
    loaded = save.load_game(2)

    assert loaded is not None
    assert loaded.floor == 3
    assert loaded.turn == 7
    assert loaded.kills == 4
    assert loaded.state == "playing"
    assert loaded.player.hp == 17
    assert loaded.player.max_hp == 42
    assert loaded.player.atk == 9
    assert loaded.player.defense == 3
    assert loaded.player.level == 2
    assert loaded.player.xp == 12
    assert loaded.player.xp_to_next == 130
    assert loaded.player.gold == 99
    assert (loaded.player.x, loaded.player.y) == (2, 2)
    assert loaded.player.weapon.name == WEAPONS[1].name
    assert loaded.player.armor.name == ARMORS[0].name
    assert [item.name for item in loaded.player.inventory] == [CONSUMABLES[0].name]
    assert loaded.max_floor_reached == 5
    assert loaded.total_enemies_on_floor == 1
    assert list(loaded.floor_cache.keys()) == [1]
    assert loaded.floor_cache_order == [1]
    assert loaded.dungeon.width == 6
    assert loaded.dungeon.height == 5
    assert loaded.dungeon.tiles[3][4] == TILE_STAIRS
    assert loaded.dungeon.explored == {(1, 1), (2, 2)}
    assert loaded.dungeon.stairs_pos == (4, 3)
    assert loaded.dungeon.upstairs_pos == (1, 1)
    assert len(loaded.dungeon.rooms) == 1
    assert loaded.items_on_floor[0][2].name == ARMORS[1].name


def test_load_game_recomputes_visible_tiles_from_restored_player_and_dungeon():
    original = make_saveable_game()
    original.dungeon.visible = set()

    save.save_game(original, 2)
    loaded = save.load_game(2)

    assert (loaded.player.x, loaded.player.y) in loaded.dungeon.visible
    assert loaded.dungeon.visible


def test_save_load_roundtrip_restores_player_alive_for_dead_saves():
    original = make_saveable_game()
    original.player.alive = False
    original.state = "dead"

    save.save_game(original, 2)
    loaded = save.load_game(2)

    assert loaded.state == "dead"
    assert loaded.player.alive is False


def test_save_load_roundtrip_restores_all_required_enemy_fields():
    original = make_saveable_game()

    save.save_game(original, 2)
    loaded = save.load_game(2)

    enemy = loaded.enemies[0]
    assert enemy.name == "史莱姆"
    assert enemy.char == "s"
    assert enemy.hp == 3
    assert enemy.max_hp == 8
    assert enemy.atk == 2
    assert enemy.defense == 1
    assert enemy.xp_value == 6
    assert enemy.min_floor == 1
    assert enemy.max_floor == 10
    assert (enemy.x, enemy.y) == (3, 2)
    assert enemy.alive is True
    assert enemy.turns_not_seen == 2
    assert enemy.last_known_player_x == 2
    assert enemy.last_known_player_y == 2
    assert enemy.is_boss is True


def test_load_game_defaults_missing_enemy_floor_range_for_legacy_saves():
    game = make_saveable_game()
    save.save_game(game, 2)
    data = saved_payload()
    del data["enemies"][0]["min_floor"]
    del data["enemies"][0]["max_floor"]
    with sqlite3.connect(save.DB_PATH) as conn:
        conn.execute("UPDATE saves SET data = ? WHERE slot = 2", (json.dumps(data, ensure_ascii=False),))

    loaded = save.load_game(2)

    assert loaded.enemies[0].min_floor == 1
    assert loaded.enemies[0].max_floor == 10


def test_delete_save_and_list_saves_report_five_slots():
    game = make_saveable_game()
    save.save_game(game, 1)

    slots = save.list_saves()

    assert len(slots) == 5
    assert slots[0]["floor"] == 3
    assert slots[0]["level"] == 2
    assert slots[0]["kills"] == 4
    assert isinstance(slots[0]["saved_at"], str)
    assert slots[1:] == [None, None, None, None]

    save.delete_save(1)

    assert save.load_game(1) is None
    assert save.list_saves()[0] is None


def test_save_functions_silently_handle_database_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(save, "DB_PATH", str(tmp_path))

    assert save.load_game(1) is None
    assert save.list_saves() == [None, None, None, None, None]
    save.save_game(make_saveable_game(), 1)
    save.delete_save(1)


def test_save_score_keeps_best_score_and_updates_last_score():
    high = make_saveable_game()
    high.max_floor_reached = 8
    high.floor = 6
    high.kills = 10
    high.player.level = 4
    save.save_score(high)

    assert save.load_best_score() == {
        "floor": 8,
        "kills": 10,
        "level": 4,
        "saved_at": save.load_best_score()["saved_at"],
        "score": 120,
        "max_floor": 8,
    }

    low = make_saveable_game()
    low.max_floor_reached = 2
    low.floor = 2
    low.kills = 1
    low.player.level = 1
    save.save_score(low)

    best = save.load_best_score()
    assert best["score"] == 120
    assert best["floor"] == 8
    with sqlite3.connect(save.DB_PATH) as conn:
        row = conn.execute(
            "SELECT last_floor, last_kills, last_level, last_score, last_max_floor FROM scores WHERE id = 1"
        ).fetchone()
    assert row == (2, 1, 1, 27, 2)


def test_load_best_score_returns_empty_dict_without_best_score():
    assert save.load_best_score() == {}

    with save._connect() as conn:
        conn.execute("INSERT INTO scores (id, best_score) VALUES (1, 0)")

    assert save.load_best_score() == {}


def test_connect_migrates_legacy_scores_table_without_failing():
    with sqlite3.connect(save.DB_PATH) as conn:
        conn.execute(
            "CREATE TABLE scores (id INTEGER PRIMARY KEY, best_floor INTEGER DEFAULT 0, "
            "best_kills INTEGER DEFAULT 0, best_level INTEGER DEFAULT 0, "
            "last_floor INTEGER DEFAULT 0, last_kills INTEGER DEFAULT 0, last_level INTEGER DEFAULT 0)"
        )
        conn.execute("INSERT INTO scores (id, best_floor) VALUES (1, 2)")

    conn = save._connect()
    try:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(scores)")}
    finally:
        conn.close()

    assert {"best_saved_at", "best_score", "best_max_floor", "last_score", "last_max_floor"} <= columns


def test_config_json_contains_default_database_path():
    with open("/home/guochenxu/Projects/abyss-legend/config.json", encoding="utf-8") as config_file:
        assert json.load(config_file) == {"db_path": "abyss_legend.db"}
