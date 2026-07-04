# Abyss Legend Implementation Design

## Context

The repository currently contains the source prompt at `docs/prompts/abyss-legend.md` and no implementation modules. The target is a Python 3.10+ standard-library terminal Roguelike using `curses`, with SQLite persistence and a pytest suite. All commands should run in the `other` conda environment. No Git commits are allowed without explicit user permission.

## Goal

Implement the game described by `docs/prompts/abyss-legend.md` as a full project rooted at the repository top level:

- Runtime modules: `main.py`, `game.py`, `dungeon.py`, `entities.py`, `items.py`, `combat.py`, `renderer.py`, `save.py`, `titlescreen.py`.
- Configuration: `config.json`.
- Tests under `tests/`, matching the prompt’s behavioral requirements.
- Verification command: `conda run -n other pytest tests/ -v`.

## Considered approaches

### Approach A: Spec-first full implementation with tests

Build the modules to match the prompt exactly, then create tests that exercise the specified behavior and run them in the target conda environment. This is the recommended approach because the prompt is already a precise module-by-module contract and the project starts empty.

### Approach B: Runtime-first implementation, tests later

Build only playable game files first, then add tests after manual checks. This risks drifting from edge-case requirements such as floor cache serialization, score migration, FOV behavior, and boss-gated descent.

### Approach C: Minimal test-satisfying implementation

Implement only enough behavior to satisfy likely tests. This would be faster but would not meet the user’s requirement to reproduce the game consistently with the prompt, including curses title/rendering behavior and save semantics.

## Chosen design

Use Approach A. The implementation will follow the prompt’s file boundaries and constants closely so that each module has one clear responsibility:

- `dungeon.py`: map generation, room geometry, walkability, FOV, exploration tracking.
- `entities.py`: player/enemy data models, level scaling, enemy templates.
- `items.py`: item models, descriptions, floor-based availability.
- `combat.py`: damage and attack resolution.
- `game.py`: central turn loop state, floor generation/cache, enemy AI, item effects, stair transitions.
- `save.py`: SQLite schema, migrations, JSON serialization/deserialization, score persistence.
- `renderer.py`: curses drawing only; no game-state mutation besides renderer UI state.
- `titlescreen.py`: blocking title/menu UI and CJK-aware box formatting.
- `main.py`: outer title loop, inner game loop, key bindings, autosave/death handling.

## Data flow

1. `main.py` starts curses and checks terminal size.
2. `titlescreen.show_title()` returns whether to start, load, or quit and which slot to use.
3. `Game.new_game()` or `save.load_game()` produces a live `Game` instance.
4. Input mutates `Game` through public methods such as `move_player`, `pickup_item`, `use_item`, `descend_stairs`, and `ascend_stairs`.
5. Successful actions trigger autosave through `save.save_game()` when a slot is active.
6. `Renderer.draw()` renders the current state from `Game` without owning game rules.
7. Death switches `Game.state` to `dead`; `main.py` saves score once and deletes the save slot for permadeath.

## Serialization design

The save layer stores a full JSON snapshot in SQLite. Object references are represented by stable names for items, and enemies are serialized as plain dictionaries. Dungeon tiles are stored as row strings. Floor cache keys are restored as integers after JSON load. Missing legacy enemy fields follow the prompt defaults.

## Error handling

- Curses drawing helpers catch and ignore `curses.error` so boundary writes do not crash the UI.
- Save/load/delete/score public functions tolerate SQLite/JSON failures according to the prompt: save/delete failures are silent, load failures return `None`, and missing best score returns `{}`.
- Game methods return `False` for invalid actions and add user-facing messages where specified.

## Testing design

Tests will be written with pytest and will focus on deterministic, non-curses logic:

- Combat damage bounds and kill messages.
- Player/enemy defaults, leveling, scaling, and floor filters.
- Dungeon generation, stairs, FOV, and exploration.
- Item descriptions and floor availability.
- Game state transitions, inventory, stairs, cache behavior, and consumables.
- Save/load/delete/list score round trips using a temporary database path patched in tests.

Renderer and title screen code will be implemented to specification but not deeply terminal-integration-tested because curses is environment-sensitive.

## Verification

The required verification is:

```bash
conda run -n other pytest tests/ -v
```

If pytest is unavailable in the `other` environment, the next step is to report that explicitly and ask before installing dependencies, because the game itself has no third-party runtime dependencies.

## Constraints

- Use Python standard library for runtime code.
- Preserve Chinese UI strings and score formulas from the prompt.
- Run implementation and tests in the `other` conda environment.
- Do not run `git commit`, push, or create PRs without explicit user permission.
