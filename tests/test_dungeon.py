import ast
import inspect
import textwrap
from collections import deque

import dungeon as dungeon_module
from dungeon import (
    Dungeon,
    Room,
    TILE_FLOOR,
    TILE_STAIRS,
    TILE_UPSTAIRS,
    TILE_WALL,
)


def test_room_center_and_intersections():
    room = Room(2, 3, 5, 7)

    assert room.center() == (4, 6)
    assert room.intersects(Room(4, 5, 3, 3)) is True
    assert room.intersects(Room(7, 10, 2, 2)) is True
    assert room.intersects(Room(8, 11, 2, 2)) is False


def test_tile_constants_are_exact_symbols():
    assert TILE_WALL == "#"
    assert TILE_FLOOR == "."
    assert TILE_STAIRS == ">"
    assert TILE_UPSTAIRS == "<"


def test_default_dungeon_initializes_with_expected_dimensions_and_defaults():
    dungeon = Dungeon()

    assert dungeon.width == 80
    assert dungeon.height == 40
    assert len(dungeon.tiles) == 40
    assert all(len(row) == 80 for row in dungeon.tiles)
    assert all(tile == TILE_WALL for row in dungeon.tiles for tile in row)
    assert dungeon.rooms == []
    assert dungeon.visible == set()
    assert dungeon.explored == set()
    assert dungeon.stairs_pos == (0, 0)
    assert dungeon.upstairs_pos is None


def test_small_dungeon_initializes_with_all_walls():
    dungeon = Dungeon(width=20, height=10)

    assert len(dungeon.tiles) == 10
    assert all(len(row) == 20 for row in dungeon.tiles)
    assert all(tile == TILE_WALL for row in dungeon.tiles for tile in row)


def _reachable_walkable_positions(dungeon, start):
    queue = deque([start])
    reached = {start}
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (x + dx, y + dy)
            if neighbor not in reached and dungeon.is_walkable(*neighbor):
                reached.add(neighbor)
                queue.append(neighbor)
    return reached


def _method_ast(method):
    return ast.parse(textwrap.dedent(inspect.getsource(method))).body[0]


def test_generate_accepts_no_public_arguments_besides_self():
    assert list(inspect.signature(Dungeon.generate).parameters) == ["self"]


def test_generate_uses_specified_local_generation_constants():
    generate_ast = _method_ast(Dungeon.generate)
    assignments = {}
    for node in ast.walk(generate_ast):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant):
                assignments[target.id] = node.value.value

    assert assignments["max_rooms"] == 12
    assert assignments["min_size"] == 4
    assert assignments["max_size"] == 10


def test_generate_creates_rooms_non_wall_cells_and_stairs():
    dungeon = Dungeon(width=20, height=10)

    dungeon.generate()

    non_wall_cells = [
        (x, y)
        for y, row in enumerate(dungeon.tiles)
        for x, tile in enumerate(row)
        if tile != TILE_WALL
    ]
    assert len(dungeon.rooms) >= 2
    assert non_wall_cells
    assert dungeon.stairs_pos == dungeon.rooms[-1].center()
    stairs_x, stairs_y = dungeon.stairs_pos
    assert dungeon.tiles[stairs_y][stairs_x] == TILE_STAIRS


def test_generated_rooms_do_not_overlap_or_touch_boundaries():
    dungeon = Dungeon(width=20, height=10)

    dungeon.generate()

    for index, room in enumerate(dungeon.rooms):
        for other in dungeon.rooms[index + 1 :]:
            assert room.intersects(other) is False


def test_generated_rooms_are_connected_by_walkable_tiles():
    dungeon = Dungeon(width=20, height=10)

    dungeon.generate()

    reachable = _reachable_walkable_positions(dungeon, dungeon.rooms[0].center())
    assert all(room.center() in reachable for room in dungeon.rooms)
    assert dungeon.stairs_pos in reachable


def test_generate_continues_retrying_after_random_room_returns_none():
    class RetryDungeon(Dungeon):
        def __init__(self):
            super().__init__(width=20, height=10)
            self.random_room_results = [None, Room(1, 1, 4, 4)]

        def _random_room(self, min_size, max_size):
            if self.random_room_results:
                return self.random_room_results.pop(0)
            return None

        def _add_fallback_rooms(self, min_size, max_size, max_rooms):
            pass

    dungeon = RetryDungeon()

    dungeon.generate()

    assert len(dungeon.rooms) == 1
    assert dungeon.rooms[0].center() == (3, 3)


def test_generate_adds_second_room_when_first_random_room_blocks_fallback_space():
    class OneLargeRoomDungeon(Dungeon):
        def __init__(self):
            super().__init__(width=20, height=10)
            self.random_room_results = [Room(5, 1, 10, 8)]

        def _random_room(self, min_size, max_size):
            if self.random_room_results:
                return self.random_room_results.pop(0)
            return None

    dungeon = OneLargeRoomDungeon()

    dungeon.generate()

    assert len(dungeon.rooms) >= 2
    assert all(not room.intersects(other) for index, room in enumerate(dungeon.rooms) for other in dungeon.rooms[index + 1 :])


def test_generate_retries_at_most_max_rooms_times_five():
    class CountingDungeon(Dungeon):
        def __init__(self):
            super().__init__(width=20, height=10)
            self.random_room_calls = 0

        def _random_room(self, min_size, max_size):
            self.random_room_calls += 1
            assert min_size == 4
            assert max_size == 10
            return None

        def _add_fallback_rooms(self, min_size, max_size, max_rooms):
            pass

    dungeon = CountingDungeon()

    dungeon.generate()

    assert dungeon.random_room_calls == 12 * 5


def test_generate_randomizes_l_shaped_corridor_order(monkeypatch):
    dungeon = Dungeon(width=20, height=10)
    first = Room(1, 1, 4, 4)
    second = Room(10, 5, 4, 4)
    carve_order = []

    monkeypatch.setattr(dungeon_module.random, "choice", lambda choices: True)
    monkeypatch.setattr(
        dungeon,
        "_carve_horizontal_corridor",
        lambda x1, x2, y: carve_order.append(("horizontal", x1, x2, y)),
    )
    monkeypatch.setattr(
        dungeon,
        "_carve_vertical_corridor",
        lambda y1, y2, x: carve_order.append(("vertical", y1, y2, x)),
    )

    dungeon._connect_rooms(first, second)

    assert [entry[0] for entry in carve_order] == ["horizontal", "vertical"]

    carve_order.clear()
    monkeypatch.setattr(dungeon_module.random, "choice", lambda choices: False)

    dungeon._connect_rooms(first, second)

    assert [entry[0] for entry in carve_order] == ["vertical", "horizontal"]


def test_is_walkable_requires_in_bounds_non_wall_tile():
    dungeon = Dungeon(width=20, height=10)
    dungeon.tiles[1][1] = TILE_FLOOR

    assert dungeon.is_walkable(1, 1) is True
    assert dungeon.is_walkable(-1, 1) is False
    assert dungeon.is_walkable(20, 1) is False
    assert dungeon.is_walkable(0, 0) is False


def test_compute_fov_marks_visible_cells_and_accumulates_explored_cells():
    dungeon = Dungeon(width=20, height=10)
    dungeon.tiles[5][5] = TILE_FLOOR
    dungeon.tiles[5][6] = TILE_FLOOR
    dungeon.tiles[5][7] = TILE_FLOOR

    dungeon.compute_fov(5, 5, radius=2)

    assert (5, 5) in dungeon.visible
    assert dungeon.explored
    first_explored = set(dungeon.explored)

    dungeon.compute_fov(6, 5, radius=2)

    assert (6, 5) in dungeon.visible
    assert dungeon.explored >= first_explored


def test_compute_fov_out_of_bounds_origins_mark_no_visible_or_explored_cells():
    for origin in [(-1, 5), (20, 5)]:
        dungeon = Dungeon(width=20, height=10)

        dungeon.compute_fov(*origin, radius=3)

        assert dungeon.visible == set()
        assert dungeon.explored == set()


def test_compute_fov_includes_wall_but_stops_before_cell_behind_it():
    dungeon = Dungeon(width=20, height=10)
    dungeon.tiles[5][5] = TILE_FLOOR
    dungeon.tiles[5][6] = TILE_FLOOR
    dungeon.tiles[5][7] = TILE_WALL
    dungeon.tiles[5][8] = TILE_FLOOR

    dungeon.compute_fov(5, 5, radius=3)

    assert (7, 5) in dungeon.visible
    assert (8, 5) not in dungeon.visible


def test_compute_fov_casts_360_one_degree_rays(monkeypatch):
    dungeon = Dungeon(width=20, height=10)
    dungeon.tiles[5][5] = TILE_FLOOR
    degrees_seen = []
    original_radians = dungeon_module.math.radians

    def record_radians(degrees):
        degrees_seen.append(degrees)
        return original_radians(degrees)

    monkeypatch.setattr(dungeon_module.math, "radians", record_radians)

    dungeon.compute_fov(5, 5, radius=1)

    assert degrees_seen == list(range(360))


def test_compute_fov_source_uses_range_360_for_degree_rays():
    compute_fov_ast = _method_ast(Dungeon.compute_fov)
    range_calls = [
        node
        for node in ast.walk(compute_fov_ast)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "range"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Constant)
    ]

    assert any(node.args[0].value == 360 for node in range_calls)


def test_upstairs_tile_is_walkable_when_manually_set():
    dungeon = Dungeon(width=20, height=10)
    dungeon.upstairs_pos = (2, 2)
    dungeon.tiles[2][2] = TILE_UPSTAIRS

    assert dungeon.is_walkable(2, 2) is True


def test_is_fully_explored_tracks_all_non_wall_cells():
    dungeon = Dungeon(width=20, height=10)
    dungeon.tiles[1][1] = TILE_FLOOR
    dungeon.tiles[1][2] = TILE_STAIRS

    assert dungeon.is_fully_explored() is False

    dungeon.explored = {(1, 1), (2, 1)}
    assert dungeon.is_fully_explored() is True

    dungeon.explored.remove((2, 1))
    assert dungeon.is_fully_explored() is False
