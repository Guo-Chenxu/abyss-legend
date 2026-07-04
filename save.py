import json
import sqlite3
from datetime import datetime
from pathlib import Path

from dungeon import Dungeon, Room
from entities import Enemy, Player
from game import Game
from items import ARMORS, CONSUMABLES, WEAPONS


_MODULE_DIR = Path(__file__).resolve().parent


def _load_db_path():
    config_path = _MODULE_DIR / "config.json"
    try:
        with config_path.open(encoding="utf-8") as config_file:
            configured = json.load(config_file).get("db_path", "abyss_legend.db")
    except Exception:
        configured = "abyss_legend.db"

    path = Path(configured)
    if not path.is_absolute():
        path = _MODULE_DIR / path
    return str(path)


DB_PATH = _load_db_path()


_SCORE_COLUMNS = {
    "best_saved_at": "TEXT DEFAULT ''",
    "best_score": "INTEGER DEFAULT 0",
    "best_max_floor": "INTEGER DEFAULT 0",
    "last_score": "INTEGER DEFAULT 0",
    "last_max_floor": "INTEGER DEFAULT 0",
}


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS saves ("
        "slot INTEGER PRIMARY KEY, "
        "floor INTEGER NOT NULL, "
        "level INTEGER NOT NULL, "
        "kills INTEGER NOT NULL, "
        "saved_at TEXT NOT NULL, "
        "data TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS scores ("
        "id INTEGER PRIMARY KEY, "
        "best_floor INTEGER DEFAULT 0, "
        "best_kills INTEGER DEFAULT 0, "
        "best_level INTEGER DEFAULT 0, "
        "best_saved_at TEXT DEFAULT '', "
        "best_score INTEGER DEFAULT 0, "
        "best_max_floor INTEGER DEFAULT 0, "
        "last_floor INTEGER DEFAULT 0, "
        "last_kills INTEGER DEFAULT 0, "
        "last_level INTEGER DEFAULT 0, "
        "last_score INTEGER DEFAULT 0, "
        "last_max_floor INTEGER DEFAULT 0)"
    )
    for column, definition in _SCORE_COLUMNS.items():
        try:
            conn.execute(f"ALTER TABLE scores ADD COLUMN {column} {definition}")
        except sqlite3.DatabaseError:
            pass
    conn.commit()
    return conn


def _item_by_name(name):
    if name is None:
        return None
    for item in [*WEAPONS, *ARMORS, *CONSUMABLES]:
        if item.name == name:
            return item
    return None


def _serialize_player(player):
    return {
        "hp": player.hp,
        "max_hp": player.max_hp,
        "atk": player.atk,
        "defense": player.defense,
        "level": player.level,
        "xp": player.xp,
        "xp_to_next": player.xp_to_next,
        "gold": player.gold,
        "x": player.x,
        "y": player.y,
        "alive": player.alive,
        "weapon": player.weapon.name if player.weapon is not None else None,
        "armor": player.armor.name if player.armor is not None else None,
        "inventory": [item.name for item in player.inventory],
    }


def _serialize_dungeon(dungeon):
    return {
        "width": dungeon.width,
        "height": dungeon.height,
        "tiles": ["".join(row) for row in dungeon.tiles],
        "explored": [[x, y] for x, y in sorted(dungeon.explored)],
        "stairs_pos": list(dungeon.stairs_pos),
        "upstairs_pos": list(dungeon.upstairs_pos) if dungeon.upstairs_pos is not None else None,
        "rooms": [
            {"x": room.x, "y": room.y, "w": room.w, "h": room.h}
            for room in dungeon.rooms
        ],
    }


def _serialize_enemy(enemy):
    return {
        "name": enemy.name,
        "char": enemy.char,
        "hp": enemy.hp,
        "max_hp": enemy.max_hp,
        "atk": enemy.atk,
        "defense": enemy.defense,
        "xp_value": enemy.xp_value,
        "min_floor": enemy.min_floor,
        "max_floor": enemy.max_floor,
        "x": enemy.x,
        "y": enemy.y,
        "alive": enemy.alive,
        "turns_not_seen": enemy.turns_not_seen,
        "is_boss": enemy.is_boss,
        "last_known_player_x": enemy.last_known_player_x,
        "last_known_player_y": enemy.last_known_player_y,
    }


def _serialize_game(game, saved_at):
    return {
        "version": 1,
        "saved_at": saved_at,
        "floor": game.floor,
        "turn": game.turn,
        "kills": game.kills,
        "state": game.state,
        "player": _serialize_player(game.player),
        "dungeon": _serialize_dungeon(game.dungeon),
        "enemies": [_serialize_enemy(enemy) for enemy in game.enemies],
        "items_on_floor": [
            {"x": x, "y": y, "item": item.name}
            for x, y, item in game.items_on_floor
        ],
        "floor_cache": game.floor_cache,
        "floor_cache_order": game.floor_cache_order,
        "max_floor_reached": game.max_floor_reached,
        "total_enemies_on_floor": game.total_enemies_on_floor,
    }


def _restore_player(data):
    player = Player()
    player.hp = data.get("hp", player.hp)
    player.max_hp = data.get("max_hp", player.max_hp)
    player.atk = data.get("atk", player.atk)
    player.defense = data.get("defense", player.defense)
    player.level = data.get("level", player.level)
    player.xp = data.get("xp", player.xp)
    player.xp_to_next = data.get("xp_to_next", player.xp_to_next)
    player.gold = data.get("gold", player.gold)
    player.x = data.get("x", player.x)
    player.y = data.get("y", player.y)
    player.alive = data.get("alive", player.alive)
    player.weapon = _item_by_name(data.get("weapon"))
    player.armor = _item_by_name(data.get("armor"))
    player.inventory = [
        item for item in (_item_by_name(name) for name in data.get("inventory", []))
        if item is not None
    ]
    return player


def _restore_dungeon(data):
    dungeon = Dungeon(width=data.get("width", 80), height=data.get("height", 40))
    dungeon.tiles = [list(row) for row in data.get("tiles", [])]
    if dungeon.tiles:
        dungeon.height = len(dungeon.tiles)
        dungeon.width = len(dungeon.tiles[0]) if dungeon.tiles[0] else 0
    dungeon.explored = {tuple(pos) for pos in data.get("explored", [])}
    dungeon.stairs_pos = tuple(data.get("stairs_pos", (0, 0)))
    upstairs_pos = data.get("upstairs_pos")
    dungeon.upstairs_pos = tuple(upstairs_pos) if upstairs_pos is not None else None
    dungeon.rooms = [Room(room["x"], room["y"], room["w"], room["h"]) for room in data.get("rooms", [])]
    return dungeon


def _restore_enemy(data):
    return Enemy(
        data["name"],
        data["char"],
        data["hp"],
        data["max_hp"],
        data["atk"],
        data["defense"],
        data["xp_value"],
        data.get("min_floor", 1),
        data.get("max_floor", 10),
        data.get("x", 0),
        data.get("y", 0),
        data.get("alive", True),
        data.get("turns_not_seen", 0),
        data.get("is_boss", False),
        data.get("last_known_player_x"),
        data.get("last_known_player_y"),
    )


def _restore_game(data):
    game = Game()
    game.floor = data.get("floor", 1)
    game.turn = data.get("turn", 0)
    game.kills = data.get("kills", 0)
    game.state = data.get("state", "playing")
    game.player = _restore_player(data.get("player", {}))
    game.dungeon = _restore_dungeon(data.get("dungeon", {}))
    game.enemies = [_restore_enemy(enemy_data) for enemy_data in data.get("enemies", [])]
    game.items_on_floor = []
    for item_data in data.get("items_on_floor", []):
        item = _item_by_name(item_data.get("item"))
        if item is not None:
            game.items_on_floor.append((item_data.get("x", 0), item_data.get("y", 0), item))
    game.floor_cache = {int(floor): snapshot for floor, snapshot in data.get("floor_cache", {}).items()}
    game.floor_cache_order = data.get("floor_cache_order", [])
    game.max_floor_reached = data.get("max_floor_reached", game.floor)
    game.total_enemies_on_floor = data.get("total_enemies_on_floor", len(game.enemies))
    explored = set(game.dungeon.explored)
    game.dungeon.compute_fov(game.player.x, game.player.y)
    game.dungeon.explored = explored
    return game


def save_game(game, slot):
    try:
        saved_at = datetime.now().isoformat(timespec="seconds")
        data = json.dumps(_serialize_game(game, saved_at), ensure_ascii=False)
        with _connect() as conn:
            conn.execute(
                "REPLACE INTO saves (slot, floor, level, kills, saved_at, data) VALUES (?, ?, ?, ?, ?, ?)",
                (slot, game.floor, game.player.level, game.kills, saved_at, data),
            )
    except Exception:
        pass


def load_game(slot):
    try:
        with _connect() as conn:
            row = conn.execute("SELECT data FROM saves WHERE slot = ?", (slot,)).fetchone()
        if row is None:
            return None
        game = _restore_game(json.loads(row[0]))
        game.current_slot = slot
        return game
    except Exception:
        return None


def delete_save(slot):
    try:
        with _connect() as conn:
            conn.execute("DELETE FROM saves WHERE slot = ?", (slot,))
    except Exception:
        pass


def list_saves():
    slots = [None] * 5
    try:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT slot, floor, level, kills, saved_at FROM saves WHERE slot BETWEEN 1 AND 5"
            ).fetchall()
        for slot, floor, level, kills, saved_at in rows:
            slots[slot - 1] = {
                "floor": floor,
                "level": level,
                "kills": kills,
                "saved_at": saved_at,
            }
    except Exception:
        pass
    return slots


def _score_for(game):
    return game.max_floor_reached * 10 + game.kills * 2 + game.player.level * 5


def save_score(game):
    try:
        score = _score_for(game)
        saved_at = datetime.now().isoformat(timespec="seconds")
        with _connect() as conn:
            row = conn.execute("SELECT best_score FROM scores WHERE id = 1").fetchone()
            best_score = row[0] if row is not None else 0
            if row is None:
                conn.execute("INSERT INTO scores (id) VALUES (1)")
            if score > best_score:
                conn.execute(
                    "UPDATE scores SET best_floor = ?, best_kills = ?, best_level = ?, "
                    "best_saved_at = ?, best_score = ?, best_max_floor = ?, "
                    "last_floor = ?, last_kills = ?, last_level = ?, last_score = ?, last_max_floor = ? "
                    "WHERE id = 1",
                    (
                        game.max_floor_reached,
                        game.kills,
                        game.player.level,
                        saved_at,
                        score,
                        game.max_floor_reached,
                        game.floor,
                        game.kills,
                        game.player.level,
                        score,
                        game.max_floor_reached,
                    ),
                )
            else:
                conn.execute(
                    "UPDATE scores SET last_floor = ?, last_kills = ?, last_level = ?, "
                    "last_score = ?, last_max_floor = ? WHERE id = 1",
                    (game.floor, game.kills, game.player.level, score, game.max_floor_reached),
                )
    except Exception:
        pass


def load_best_score():
    try:
        with _connect() as conn:
            row = conn.execute(
                "SELECT best_floor, best_kills, best_level, best_saved_at, best_score, best_max_floor "
                "FROM scores WHERE id = 1"
            ).fetchone()
        if row is None or row[4] == 0:
            return {}
        return {
            "floor": row[0],
            "kills": row[1],
            "level": row[2],
            "saved_at": row[3],
            "score": row[4],
            "max_floor": row[5],
        }
    except Exception:
        return {}
