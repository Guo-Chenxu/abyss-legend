# Abyss Legend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete Python terminal Roguelike described by `docs/prompts/abyss-legend.md` and verify it with pytest in the `other` conda environment.

**Architecture:** Implement one focused module per responsibility: dungeon generation/FOV, entities, items, combat, game state, save system, curses renderer, title screen, and main loop. Runtime code uses only the Python standard library; tests use pytest and avoid curses integration where possible.

**Tech Stack:** Python 3.10 standard library (`curses`, `sqlite3`, `json`, `random`, `dataclasses`, `datetime`, `unicodedata`) plus pytest for tests.

**Git constraint:** Do not run `git commit`, `git push`, or PR commands unless the user explicitly allows it later.

---

## File structure

- Create `config.json`: database path configuration.
- Create `dungeon.py`: `Room`, `Dungeon`, tile constants, generation, FOV, walkability.
- Create `items.py`: item classes, item lists, descriptions, floor filters.
- Create `entities.py`: player/enemy classes, enemy templates, enemy scaling/filtering.
- Create `combat.py`: damage calculation and attack resolution.
- Create `game.py`: game state machine, player turns, enemy AI, floor cache, item use, stairs.
- Create `save.py`: SQLite schema/migrations, save/load/delete/list, score persistence.
- Create `renderer.py`: curses rendering helpers and UI drawing.
- Create `titlescreen.py`: title-slot UI and CJK-width helpers.
- Create `main.py`: curses entrypoint, title/game/death loops, input dispatch, autosave.
- Create `tests/`: pytest coverage for combat, dungeon, entities, items, game, save.

---

## Task 1: Item model and tests

**Files:**
- Create: `items.py`
- Create: `tests/__init__.py`
- Create: `tests/test_items.py`

- [ ] Write `tests/test_items.py` covering `Weapon`, `Armor`, `Consumable`, list sizes, descriptions, and `get_items_for_floor` boundaries from the prompt.
- [ ] Implement `items.py` with exact classes, item data, description strings, and floor filtering.
- [ ] Run: `conda run -n other pytest tests/test_items.py -v`
- [ ] Expected: all item tests pass.

## Task 2: Entity model and tests

**Files:**
- Create: `entities.py`
- Create: `tests/test_entities.py`

- [ ] Write entity tests for player defaults, equipment totals, leveling, inventory capacity, template count/order, floor filtering, `make_enemy` scaling, boss defaults.
- [ ] Implement `Player`, `Enemy`, `ENEMY_TEMPLATES`, `make_enemy`, `get_enemies_for_floor`.
- [ ] Run: `conda run -n other pytest tests/test_entities.py -v`
- [ ] Expected: all entity tests pass.

## Task 3: Combat model and tests

**Files:**
- Create: `combat.py`
- Create: `tests/test_combat.py`

- [ ] Write combat tests for damage minimum/range and attack messages/alive flags.
- [ ] Implement `calc_damage`, `player_attack`, `enemy_attack` using total player stats.
- [ ] Run: `conda run -n other pytest tests/test_combat.py -v`
- [ ] Expected: all combat tests pass.

## Task 4: Dungeon model and tests

**Files:**
- Create: `dungeon.py`
- Create: `tests/test_dungeon.py`

- [ ] Write dungeon tests for room geometry, initial walls, generation, stairs, walkability, FOV, upstairs, full exploration.
- [ ] Implement tile constants, `Room`, and `Dungeon` methods per prompt.
- [ ] Ensure `Dungeon.generate()` uses internal `max_rooms=12`, `min_size=4`, `max_size=10`, retries `max_rooms * 5`, and places `>` at the last room center.
- [ ] Run: `conda run -n other pytest tests/test_dungeon.py -v`
- [ ] Expected: all dungeon tests pass.

## Task 5: Game state and tests

**Files:**
- Create: `game.py`
- Create: `tests/test_game.py`

- [ ] Write game tests for `new_game`, messages, movement, pickup, inventory use/drop, stair movement, boss gating, cache LRU, default tracking fields.
- [ ] Implement `Game` public methods and private helpers exactly as specified.
- [ ] Implement floor generation with upstairs placement, enemy count/boss rules, item placement, FOV initialization.
- [ ] Implement enemy AI with sight checks, `turns_not_seen` ordering, wandering/chasing, attacks, and death state.
- [ ] Implement consumables: 30%/15 heal, full heal, nearest-visible fireball, random teleport.
- [ ] Run: `conda run -n other pytest tests/test_game.py -v`
- [ ] Expected: all game tests pass.

## Task 6: Save system and tests

**Files:**
- Create: `config.json`
- Create: `save.py`
- Create: `tests/test_save.py`

- [ ] Write save tests that patch `save.DB_PATH` to a temporary database and verify save/load/delete/list/score behavior.
- [ ] Implement config loading with relative path resolution.
- [ ] Implement `_connect()` with table creation and `ALTER TABLE ADD COLUMN` migrations for legacy score columns.
- [ ] Implement full game serialization/deserialization, including integer floor-cache keys and item-name restoration.
- [ ] Implement score save/load with prompt score formula and best/last semantics.
- [ ] Run: `conda run -n other pytest tests/test_save.py -v`
- [ ] Expected: all save tests pass.

## Task 7: Curses renderer and title screen

**Files:**
- Create: `renderer.py`
- Create: `titlescreen.py`

- [ ] Implement renderer constants and color pairs.
- [ ] Implement `Renderer.draw()` sequence and all panel/map/inventory/death drawing helpers.
- [ ] Ensure `_ch` and `_str` catch `curses.error`.
- [ ] Implement title-screen blocking UI, slot management, confirmation dialogs, high-score display, and CJK-aware `_display_width`/`_box_line`.
- [ ] Run: `conda run -n other python -m py_compile renderer.py titlescreen.py`
- [ ] Expected: no syntax errors.

## Task 8: Main loop

**Files:**
- Create: `main.py`

- [ ] Implement minimum terminal size checks: 112 columns × 40 lines.
- [ ] Implement title → game → title outer loop.
- [ ] Implement normal gameplay input bindings and autosave after successful actions.
- [ ] Implement inventory input handling and autosave after any inventory key when a slot exists.
- [ ] Implement death handling: save score once, delete save once, draw death screen, block for key, restore timeout to 50 ms before dispatching Q/R/other.
- [ ] Run: `conda run -n other python -m py_compile main.py`
- [ ] Expected: no syntax errors.

## Task 9: Full verification

**Files:**
- All runtime and test files.

- [ ] Run: `conda run -n other pytest tests/ -v`
- [ ] Expected: all tests pass.
- [ ] If pytest is missing, report that exact failure instead of installing anything without permission.
- [ ] Run: `conda run -n other python -m py_compile main.py game.py dungeon.py entities.py items.py combat.py renderer.py save.py titlescreen.py`
- [ ] Expected: no syntax errors.

---

## Self-review

- Spec coverage: all modules and runtime behaviors described by the design are represented by Tasks 1-9.
- Placeholder scan: no TBD/TODO/fill-later placeholders remain; each task names exact files and commands.
- Type consistency: class and function names match the prompt and design document.
- Git constraint: plan omits commit steps because the user explicitly prohibited unauthorized Git commits.
