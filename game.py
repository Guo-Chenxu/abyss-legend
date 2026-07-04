import random

import combat
from dungeon import Dungeon, Room, TILE_FLOOR, TILE_STAIRS, TILE_UPSTAIRS
from entities import ENEMY_TEMPLATES, Enemy, Player, get_enemies_for_floor, make_enemy
from items import ARMORS, CONSUMABLES, WEAPONS, Armor, Consumable, Weapon, get_items_for_floor


ENEMY_SIGHT_RANGE = 5
FLOOR_CACHE_MAX = 10


class Game:
    def __init__(self):
        self.floor = 1
        self.player = Player()
        self.dungeon = Dungeon()
        self.enemies = []
        self.items_on_floor = []
        self.messages = []
        self.state = "playing"
        self.turn = 0
        self.kills = 0
        self.current_slot = None
        self.floor_cache = {}
        self.floor_cache_order = []
        self.total_enemies_on_floor = 0
        self.max_floor_reached = 1

    def new_game(self):
        self.floor = 1
        self.player = Player()
        self.dungeon = Dungeon()
        self.enemies = []
        self.items_on_floor = []
        self.messages = []
        self.state = "playing"
        self.turn = 0
        self.kills = 0
        self.current_slot = None
        self.floor_cache = {}
        self.floor_cache_order = []
        self.total_enemies_on_floor = 0
        self.max_floor_reached = 1
        self._generate_floor()

    def add_message(self, msg):
        self.messages.append(msg)
        self.messages = self.messages[-20:]

    def move_player(self, dx, dy):
        nx = self.player.x + dx
        ny = self.player.y + dy
        if not self.dungeon.is_walkable(nx, ny):
            return False

        enemy = self._enemy_at(nx, ny)
        if enemy is not None:
            message = combat.player_attack(self.player, enemy)
            self.add_message(message)
            if not enemy.alive:
                self._reward_kill(enemy)
        else:
            self.player.x = nx
            self.player.y = ny
            self.dungeon.compute_fov(self.player.x, self.player.y)

        self._end_player_turn()
        return True

    def pickup_item(self):
        if len(self.player.inventory) >= self.player.max_inventory:
            self.add_message("背包已满!")
            return False

        for index, (x, y, item) in enumerate(self.items_on_floor):
            if (x, y) == (self.player.x, self.player.y):
                self.player.inventory.append(item)
                del self.items_on_floor[index]
                self.add_message(f"拾起了{item.name}")
                self._end_player_turn()
                return True
        return False

    def use_item(self, index):
        if index < 0 or index >= len(self.player.inventory):
            return False

        item = self.player.inventory[index]
        if isinstance(item, Weapon):
            self.player.inventory.pop(index)
            if self.player.weapon is not None:
                self.player.inventory.append(self.player.weapon)
            self.player.weapon = item
            self.add_message(f"装备了{item.name}")
        elif isinstance(item, Armor):
            self.player.inventory.pop(index)
            if self.player.armor is not None:
                self.player.inventory.append(self.player.armor)
            self.player.armor = item
            self.add_message(f"装备了{item.name}")
        elif isinstance(item, Consumable):
            self._apply_consumable(item)
            self.player.inventory.pop(index)
        else:
            return False

        self._end_player_turn()
        return True

    def drop_item(self, index):
        if index < 0 or index >= len(self.player.inventory):
            return False

        item = self.player.inventory.pop(index)
        self.items_on_floor.append((self.player.x, self.player.y, item))
        self.add_message(f"丢弃了{item.name}")
        self._end_player_turn()
        return True

    def descend_stairs(self):
        if (self.player.x, self.player.y) != self.dungeon.stairs_pos:
            return False
        if self.dungeon.tiles[self.player.y][self.player.x] != TILE_STAIRS:
            return False
        if self.floor % 10 == 0 and any(enemy.alive and enemy.is_boss for enemy in self.enemies):
            self.add_message("需要击败Boss才能离开!")
            return False

        self._save_floor_to_cache(self.floor)
        self.floor += 1
        self.max_floor_reached = max(self.max_floor_reached, self.floor)
        self._load_or_generate_floor(self.floor)
        return True

    def ascend_stairs(self):
        if self.floor == 1:
            self.add_message("已在最浅层，无法上行")
            return False
        if self.dungeon.upstairs_pos is None:
            return False
        if (self.player.x, self.player.y) != self.dungeon.upstairs_pos:
            return False
        if self.dungeon.tiles[self.player.y][self.player.x] != TILE_UPSTAIRS:
            return False

        self._save_floor_to_cache(self.floor)
        self.floor -= 1
        self._load_or_generate_floor(self.floor)
        return True

    def _end_player_turn(self):
        self.turn += 1
        self._do_enemy_turns()

    def _reward_kill(self, enemy):
        self.kills += 1
        if self.player.gain_xp(enemy.xp_value):
            self.add_message(f"升级到 Lv.{self.player.level}!")

    def _enemy_at(self, x, y):
        for enemy in self.enemies:
            if enemy.alive and (enemy.x, enemy.y) == (x, y):
                return enemy
        return None

    def _is_occupied_by_enemy(self, x, y, moving_enemy=None):
        return any(
            enemy is not moving_enemy and enemy.alive and (enemy.x, enemy.y) == (x, y)
            for enemy in self.enemies
        )

    def _can_enemy_move_to(self, x, y, moving_enemy):
        return (
            self.dungeon.is_walkable(x, y)
            and (x, y) != (self.player.x, self.player.y)
            and not self._is_occupied_by_enemy(x, y, moving_enemy)
        )

    def _do_enemy_turns(self):
        for enemy in self.enemies:
            if not enemy.alive:
                continue

            distance = abs(enemy.x - self.player.x) + abs(enemy.y - self.player.y)
            in_sight = distance <= ENEMY_SIGHT_RANGE and (enemy.x, enemy.y) in self.dungeon.visible

            if in_sight:
                enemy.turns_not_seen = 0
                self._remember_player_position(enemy)
                if distance == 1:
                    self.add_message(combat.enemy_attack(enemy, self.player))
                    if not self.player.alive:
                        self.state = "dead"
                        return
                elif distance > 1:
                    self._move_enemy_toward_player(enemy)
            else:
                enemy.turns_not_seen += 1
                if enemy.turns_not_seen >= 3:
                    self._wander_enemy(enemy)
                else:
                    self._move_enemy_toward_last_known_player(enemy)

    def _remember_player_position(self, enemy):
        enemy.last_known_player_x = self.player.x
        enemy.last_known_player_y = self.player.y

    def _move_enemy_toward_player(self, enemy):
        self._move_enemy_toward(enemy, self.player.x, self.player.y)

    def _move_enemy_toward_last_known_player(self, enemy):
        if enemy.last_known_player_x is None or enemy.last_known_player_y is None:
            return
        self._move_enemy_toward(enemy, enemy.last_known_player_x, enemy.last_known_player_y)

    def _move_enemy_toward(self, enemy, target_x, target_y):
        dx = 0
        dy = 0
        if target_x > enemy.x:
            dx = 1
        elif target_x < enemy.x:
            dx = -1
        if target_y > enemy.y:
            dy = 1
        elif target_y < enemy.y:
            dy = -1

        for step_dx, step_dy in ((dx, 0), (0, dy)):
            if step_dx == 0 and step_dy == 0:
                continue
            nx = enemy.x + step_dx
            ny = enemy.y + step_dy
            if self._can_enemy_move_to(nx, ny, enemy):
                enemy.x = nx
                enemy.y = ny
                return

    def _wander_enemy(self, enemy):
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        random.shuffle(directions)
        for dx, dy in directions:
            nx = enemy.x + dx
            ny = enemy.y + dy
            if self._can_enemy_move_to(nx, ny, enemy):
                enemy.x = nx
                enemy.y = ny
                return

    def _save_floor_to_cache(self, floor):
        self.floor_cache[floor] = self._serialize_current_floor()
        if floor in self.floor_cache_order:
            self.floor_cache_order.remove(floor)
        self.floor_cache_order.append(floor)

        while len(self.floor_cache_order) > FLOOR_CACHE_MAX:
            oldest = self.floor_cache_order.pop(0)
            self.floor_cache.pop(oldest, None)

    def _load_or_generate_floor(self, floor):
        if floor in self.floor_cache:
            if floor in self.floor_cache_order:
                self.floor_cache_order.remove(floor)
            self.floor_cache_order.append(floor)
            self._restore_floor_from_cache(floor)
        else:
            self._generate_floor()

    def _serialize_current_floor(self):
        return {
            "tiles": ["".join(row) for row in self.dungeon.tiles],
            "rooms": [
                {"x": room.x, "y": room.y, "w": room.w, "h": room.h}
                for room in self.dungeon.rooms
            ],
            "explored": [[x, y] for x, y in sorted(self.dungeon.explored)],
            "stairs_pos": list(self.dungeon.stairs_pos),
            "upstairs_pos": list(self.dungeon.upstairs_pos) if self.dungeon.upstairs_pos is not None else None,
            "enemies": [
                {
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
                for enemy in self.enemies
            ],
            "items_on_floor": [
                {"x": x, "y": y, "item": item.name}
                for x, y, item in self.items_on_floor
            ],
            "total_enemies": self.total_enemies_on_floor,
        }

    def _restore_floor_from_cache(self, floor):
        snapshot = self.floor_cache[floor]
        height = len(snapshot["tiles"])
        width = len(snapshot["tiles"][0]) if height else 0
        dungeon = Dungeon(width=width, height=height)
        dungeon.tiles = [list(row) for row in snapshot["tiles"]]
        dungeon.rooms = [Room(room["x"], room["y"], room["w"], room["h"]) for room in snapshot.get("rooms", [])]
        dungeon.explored = {tuple(pos) for pos in snapshot.get("explored", [])}
        dungeon.stairs_pos = tuple(snapshot.get("stairs_pos", (0, 0)))
        upstairs_pos = snapshot.get("upstairs_pos")
        dungeon.upstairs_pos = tuple(upstairs_pos) if upstairs_pos is not None else None
        self.dungeon = dungeon

        self.enemies = [
            Enemy(
                enemy_data["name"],
                enemy_data["char"],
                enemy_data["hp"],
                enemy_data["max_hp"],
                enemy_data["atk"],
                enemy_data["defense"],
                enemy_data["xp_value"],
                enemy_data.get("min_floor", 1),
                enemy_data.get("max_floor", 999),
                enemy_data.get("x", 0),
                enemy_data.get("y", 0),
                enemy_data.get("alive", True),
                enemy_data.get("turns_not_seen", 0),
                enemy_data.get("is_boss", False),
                enemy_data.get("last_known_player_x"),
                enemy_data.get("last_known_player_y"),
            )
            for enemy_data in snapshot.get("enemies", [])
        ]

        self.items_on_floor = []
        for item_data in snapshot.get("items_on_floor", []):
            item = _item_by_name(item_data["item"])
            if item is not None:
                self.items_on_floor.append((item_data["x"], item_data["y"], item))

        self.total_enemies_on_floor = snapshot.get("total_enemies", len(self.enemies))
        if self.dungeon.rooms:
            self.player.x, self.player.y = self.dungeon.rooms[0].center()
        self.dungeon.compute_fov(self.player.x, self.player.y)

    def _generate_floor(self):
        self.dungeon = Dungeon()
        self.dungeon.generate()
        self.enemies = []
        self.items_on_floor = []

        if self.floor > 1 and self.dungeon.rooms:
            room = self.dungeon.rooms[0]
            self.dungeon.upstairs_pos = (room.x, room.y)
            self.dungeon.tiles[room.y][room.x] = TILE_UPSTAIRS

        if self.dungeon.rooms:
            self.player.x, self.player.y = self.dungeon.rooms[0].center()
        self.dungeon.compute_fov(self.player.x, self.player.y)

        target_count = min(4 + int(self.floor * 2), 15)
        ordinary_target = min(target_count, 5) if self.floor % 10 == 0 else target_count

        if self.floor % 10 == 0 and self.dungeon.rooms:
            boss = make_enemy(ENEMY_TEMPLATES[4], self.floor)
            boss.is_boss = True
            boss_room = self.dungeon.rooms[-1]
            boss.x, boss.y = boss_room.center()
            self.enemies.append(boss)

        self._place_ordinary_enemies(ordinary_target)

        self.total_enemies_on_floor = len([enemy for enemy in self.enemies if enemy.alive])
        self._place_items()

    def _place_ordinary_enemies(self, target_count):
        templates = get_enemies_for_floor(self.floor)
        if not templates:
            return

        rooms = list(self.dungeon.rooms[1:])
        random.shuffle(rooms)
        for room in rooms:
            if self._ordinary_enemy_count() >= target_count:
                break
            for _ in range(random.randint(1, 2)):
                if self._ordinary_enemy_count() >= target_count:
                    break
                enemy = make_enemy(random.choice(templates), self.floor)
                if self._place_enemy_in_room(enemy, room):
                    self.enemies.append(enemy)

    def _ordinary_enemy_count(self):
        return sum(1 for enemy in self.enemies if enemy.alive and not enemy.is_boss)

    def _place_enemy_in_room(self, enemy, room):
        positions = [
            (x, y)
            for y in range(room.y, room.y + room.h)
            for x in range(room.x, room.x + room.w)
        ]
        random.shuffle(positions)
        for x, y in positions:
            if self._can_place_entity_at(x, y):
                enemy.x = x
                enemy.y = y
                return True
        return False

    def _place_items(self):
        rooms = self.dungeon.rooms[1:]
        if not rooms:
            return
        choices = get_items_for_floor(self.floor)
        count = random.randint(2, 5)
        for _ in range(count):
            item = random.choice(choices)
            room = random.choice(rooms)
            positions = [
                (x, y)
                for y in range(room.y, room.y + room.h)
                for x in range(room.x, room.x + room.w)
            ]
            random.shuffle(positions)
            for x, y in positions:
                if self._can_place_item_at(x, y):
                    self.items_on_floor.append((x, y, item))
                    break

    def _can_place_entity_at(self, x, y):
        return (
            self.dungeon.is_walkable(x, y)
            and (x, y) != (self.player.x, self.player.y)
            and not self._is_occupied_by_enemy(x, y)
        )

    def _can_place_item_at(self, x, y):
        return (
            self.dungeon.is_walkable(x, y)
            and (x, y) != (self.player.x, self.player.y)
            and not self._is_occupied_by_enemy(x, y)
            and all((item_x, item_y) != (x, y) for item_x, item_y, _ in self.items_on_floor)
        )

    def _apply_consumable(self, item):
        if item.effect == "heal_15":
            heal = max(15, int(self.player.max_hp * 0.30))
            self.player.hp = min(self.player.max_hp, self.player.hp + heal)
            self.add_message(f"使用了{item.name}")
        elif item.effect == "heal_full":
            self.player.hp = self.player.max_hp
            self.add_message(f"使用了{item.name}")
        elif item.effect == "fireball":
            target = self._nearest_visible_enemy()
            if target is not None:
                target.hp -= 20
                self.add_message(f"火球击中了{target.name}!")
                if target.hp <= 0:
                    target.hp = 0
                    target.alive = False
                    self.add_message(f"你击败了{target.name}!")
                    self._reward_kill(target)
            else:
                self.add_message("没有可见敌人")
        elif item.effect == "teleport":
            self._teleport_player()
            self.add_message(f"使用了{item.name}")

    def _nearest_visible_enemy(self):
        visible_enemies = [
            enemy for enemy in self.enemies
            if enemy.alive and (enemy.x, enemy.y) in self.dungeon.visible
        ]
        if not visible_enemies:
            return None
        return min(
            visible_enemies,
            key=lambda enemy: abs(enemy.x - self.player.x) + abs(enemy.y - self.player.y),
        )

    def _teleport_player(self):
        positions = [
            (x, y)
            for y, row in enumerate(self.dungeon.tiles)
            for x, _tile in enumerate(row)
            if self.dungeon.is_walkable(x, y)
            and not self._is_occupied_by_enemy(x, y)
        ]
        if not positions:
            return
        old_position = (self.player.x, self.player.y)
        if len(positions) > 1 and old_position in positions:
            positions.remove(old_position)
        self.player.x, self.player.y = random.choice(positions)
        self.dungeon.compute_fov(self.player.x, self.player.y)


def _item_by_name(name):
    for item in [*WEAPONS, *ARMORS, *CONSUMABLES]:
        if item.name == name:
            return item
    return None
