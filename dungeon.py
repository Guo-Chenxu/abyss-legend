import math
import random


TILE_WALL = "#"
TILE_FLOOR = "."
TILE_STAIRS = ">"
TILE_UPSTAIRS = "<"


class Room:
    def __init__(self, x, y, w, h):
        self.x = x
        self.y = y
        self.w = w
        self.h = h

    def center(self):
        return (self.x + self.w // 2, self.y + self.h // 2)

    def intersects(self, other):
        return not (
            self.x + self.w < other.x
            or other.x + other.w < self.x
            or self.y + self.h < other.y
            or other.y + other.h < self.y
        )


class Dungeon:
    def __init__(self, width=80, height=40):
        self.width = width
        self.height = height
        self.tiles = [[TILE_WALL for _ in range(width)] for _ in range(height)]
        self.rooms = []
        self.visible = set()
        self.explored = set()
        self.stairs_pos = (0, 0)
        self.upstairs_pos = None

    def generate(self):
        max_rooms = 12
        min_size = 4
        max_size = 10

        for _ in range(max_rooms * 5):
            room = self._random_room(min_size, max_size)
            if room is None:
                continue
            self._accept_room_if_possible(room)
            if len(self.rooms) >= max_rooms:
                break

        if len(self.rooms) < 2:
            self._add_fallback_rooms(min_size, max_size, max_rooms)

        if self.rooms:
            self.stairs_pos = self.rooms[-1].center()
            stairs_x, stairs_y = self.stairs_pos
            self.tiles[stairs_y][stairs_x] = TILE_STAIRS

    def _random_room(self, min_size, max_size):
        max_w = min(max_size, self.width - 2)
        max_h = min(max_size, self.height - 2)
        if max_w < 1 or max_h < 1:
            return None

        room_min_w = min(min_size, max_w)
        room_min_h = min(min_size, max_h)
        w = random.randint(room_min_w, max_w)
        h = random.randint(room_min_h, max_h)

        max_x = self.width - w - 1
        max_y = self.height - h - 1
        if max_x < 1 or max_y < 1:
            return None

        return Room(random.randint(1, max_x), random.randint(1, max_y), w, h)

    def _add_fallback_rooms(self, min_size, max_size, max_rooms):
        max_w = min(max_size, self.width - 2)
        max_h = min(max_size, self.height - 2)
        if max_w < 1 or max_h < 1:
            return

        w = min(min_size, max_w)
        h = min(min_size, max_h)
        fallback_rooms = []
        if self.width >= 2 * w + 3:
            fallback_rooms = [Room(1, 1, w, h), Room(self.width - w - 1, self.height - h - 1, w, h)]
        elif self.height >= 2 * h + 3:
            fallback_rooms = [Room(1, 1, w, h), Room(self.width - w - 1, self.height - h - 1, w, h)]

        if len(fallback_rooms) >= 2 and all(
            not room.intersects(other)
            for index, room in enumerate(fallback_rooms)
            for other in fallback_rooms[index + 1 :]
        ):
            self.tiles = [[TILE_WALL for _ in range(self.width)] for _ in range(self.height)]
            self.rooms = []
            for room in fallback_rooms[:max_rooms]:
                self._accept_room_if_possible(room)
            return

        for y in range(1, self.height - h):
            for x in range(1, self.width - w):
                if len(self.rooms) >= 2 or len(self.rooms) >= max_rooms:
                    return
                self._accept_room_if_possible(Room(x, y, w, h))

    def _accept_room_if_possible(self, room):
        if any(room.intersects(existing) for existing in self.rooms):
            return False

        self._carve_room(room)
        if self.rooms:
            self._connect_rooms(self.rooms[-1], room)
        self.rooms.append(room)
        return True

    def _carve_room(self, room):
        for y in range(room.y, room.y + room.h):
            for x in range(room.x, room.x + room.w):
                if self._in_bounds(x, y):
                    self.tiles[y][x] = TILE_FLOOR

    def _connect_rooms(self, first, second):
        x1, y1 = first.center()
        x2, y2 = second.center()
        if random.choice([True, False]):
            self._carve_horizontal_corridor(x1, x2, y1)
            self._carve_vertical_corridor(y1, y2, x2)
        else:
            self._carve_vertical_corridor(y1, y2, x1)
            self._carve_horizontal_corridor(x1, x2, y2)

    def _carve_horizontal_corridor(self, x1, x2, y):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            if self._in_bounds(x, y):
                self.tiles[y][x] = TILE_FLOOR

    def _carve_vertical_corridor(self, y1, y2, x):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            if self._in_bounds(x, y):
                self.tiles[y][x] = TILE_FLOOR

    def compute_fov(self, x, y, radius=8):
        self.visible = set()
        if not self._in_bounds(x, y):
            return

        self.visible.add((x, y))

        for degree in range(360):
            angle = math.radians(degree)
            dx = math.cos(angle)
            dy = math.sin(angle)
            for step in range(1, radius + 1):
                tile_x = round(x + dx * step)
                tile_y = round(y + dy * step)
                if not self._in_bounds(tile_x, tile_y):
                    break

                self.visible.add((tile_x, tile_y))
                if self.tiles[tile_y][tile_x] == TILE_WALL:
                    break

        self.explored.update(self.visible)

    def is_walkable(self, x, y):
        return self._in_bounds(x, y) and self.tiles[y][x] != TILE_WALL

    def is_fully_explored(self):
        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                if tile != TILE_WALL and (x, y) not in self.explored:
                    return False
        return True

    def _in_bounds(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height
