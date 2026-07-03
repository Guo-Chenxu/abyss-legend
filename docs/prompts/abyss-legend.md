# 《深渊传说》终端 Roguelike 复现提示词

> 通过此提示词可以从零复现完整项目，包含所有游戏逻辑、渲染、存档系统和测试。

---

## 项目概述

请帮我用 Python 实现一款名为**《深渊传说》（Abyss Legend）**的终端 Roguelike 游戏。

游戏使用 Python 标准库 `curses` 在终端中渲染，无需任何第三方依赖（Python 3.10+）。游戏是回合制的，玩家在随机生成的地牢中探索、战斗、拾取装备，并通过下楼梯深入更危险的层。支持永久死亡（Permadeath）、5 槽位存档、无尽模式（无楼层上限）和历史最高分追踪。

终端最小尺寸要求：**112 列 × 40 行**。

---

## 项目文件结构

```
abyss-legend/
├── main.py           # 入口：双层循环（标题→游戏）、键盘输入处理
├── game.py           # 游戏状态机：回合逻辑、楼层生成/缓存、物品使用
├── dungeon.py        # 地图生成（随机房间+走廊）、视野 FOV
├── entities.py       # Player / Enemy 类、属性、升级逻辑、敌人模板
├── items.py          # Weapon / Armor / Consumable 定义与掉落表
├── combat.py         # 伤害计算与战斗结算
├── renderer.py       # curses 渲染：地图、右侧面板、背包界面、死亡画面
├── save.py           # SQLite 存档系统（saves + scores 两张表）
├── titlescreen.py    # 标题画面（存档槽选择与管理）
├── config.json       # 配置文件（数据库路径）
└── tests/
    ├── __init__.py
    ├── test_combat.py
    ├── test_dungeon.py
    ├── test_entities.py
    ├── test_game.py
    ├── test_items.py
    └── test_save.py
```

---

## 模块详细规格

### `config.json`

```json
{
  "db_path": "abyss_legend.db"
}
```

数据库文件存放于项目目录（与 `save.py` 同级）。

---

### `dungeon.py` — 地图与视野

#### 常量

```python
TILE_WALL     = '#'
TILE_FLOOR    = '.'
TILE_STAIRS   = '>'   # 下楼梯
TILE_UPSTAIRS = '<'   # 上楼梯
```

#### `Room` 类

- 属性：`x, y, w, h`（左上角坐标、宽高）
- `center()` → `(x + w // 2, y + h // 2)`
- `intersects(other)` → 矩形相交检测（含边界）

#### `Dungeon` 类

- 默认尺寸：`width=80, height=40`
- 属性：
  - `tiles`：二维列表，初始全为 `TILE_WALL`
  - `rooms`：已生成的 `Room` 列表
  - `visible`：当前可见坐标集合 `set`
  - `explored`：已探索坐标集合 `set`
  - `stairs_pos`：下楼梯坐标 `(x, y)`，初始 `(0, 0)`
  - `upstairs_pos`：上楼梯坐标 `tuple | None`，初始 `None`

**`generate()` 方法**：
- 无对外参数；`max_rooms=12`、`min_size=4`、`max_size=10` 硬编码为方法内部局部变量（不可通过参数覆盖）
- 循环尝试最多 `max_rooms * 5` 次，每次随机生成不重叠的房间
- 后一个房间通过 L 形走廊连接前一个房间（随机选横竖顺序）
- 将楼梯 `>` 放置在最后一个房间的中心

**`compute_fov(x, y, radius=8)` 方法**：
- 360 度射线投射（每 1 度一条），每条射线步进 `radius` 步
- 遇到墙停止（但墙本身加入 visible）
- 每次调用后更新 `self.visible` 和 `self.explored`（取并集）

**`is_walkable(x, y)`**：`0 ≤ x < width` 且 `0 ≤ y < height` 且不是 `TILE_WALL`

**`is_fully_explored()`**：所有非墙格子都在 `self.explored` 中返回 `True`

---

### `entities.py` — 实体

#### `Player` 类

初始属性：

| 属性 | 初始值 |
|------|--------|
| `name` | `"勇者"` |
| `hp` / `max_hp` | `30` |
| `atk` | `5` |
| `defense` | `1` |
| `level` | `1` |
| `xp` | `0` |
| `xp_to_next` | `80`（公式：`80 + 50 * (level - 1)`） |
| `gold` | `0` |
| `inventory` | `[]` |
| `weapon` / `armor` | `None` |
| `x`, `y` | `0` |
| `alive` | `True` |

计算属性（`@property`）：
- `total_atk` = `atk + weapon.atk_bonus`（无武器为 0）
- `total_def` = `defense + armor.def_bonus`（无护甲为 0）
- `max_inventory` = `8 + (level - 1)`

**`gain_xp(amount)`** → 返回 `True` 表示升级：
- 当 `xp >= xp_to_next` 时调用 `_level_up()`

**`_level_up()`**：
- `xp -= xp_to_next`
- `level += 1`
- `xp_to_next = 80 + 50 * (level - 1)`
- `max_hp += 8`；`hp = max_hp`（升级时全回血）
- `atk += 2`；`defense += 1`

#### `Enemy` 类

属性：`name, char, hp, max_hp, atk, defense, xp_value, min_floor, max_floor, x, y, alive, turns_not_seen, is_boss`

- `turns_not_seen` 默认 `0`
- `is_boss` 默认 `False`

#### `make_enemy(template, floor)` 函数

返回以楼层和章节缩放的新 Enemy 实例：

```python
chapter      = (floor - 1) // 10
chapter_mult = 1.1 ** chapter
floor_hp_mult  = 1 + 0.1 * (floor - 1)
floor_atk_mult = 1 + 0.05 * (floor - 1)

scaled_hp  = int(template.max_hp  * floor_hp_mult  * chapter_mult)
scaled_atk = int(template.atk     * floor_atk_mult * chapter_mult)
scaled_def = int(template.defense  + floor // 5)
```

#### 敌人模板 `ENEMY_TEMPLATES`（7 个）

| 名称 | char | hp | atk | def | xp | min_floor |
|------|------|----|-----|-----|----|-----------|
| 老鼠 | `r` | 5 | 2 | 0 | 5 | 1 |
| 哥布林 | `g` | 12 | 4 | 1 | 15 | 1 |
| 兽人 | `o` | 20 | 7 | 2 | 30 | 3 |
| 巨魔 | `T` | 35 | 11 | 4 | 55 | 6 |
| 暗影巨龙 | `D` | 90 | 15 | 8 | 500 | 11 |
| 亡灵骑士 | `K` | 60 | 16 | 7 | 120 | 11 |
| 深渊领主 | `L` | 100 | 24 | 12 | 200 | 21 |

所有模板 `max_floor=999`。

**`get_enemies_for_floor(floor)`**：返回 `min_floor <= floor` 的所有模板列表。

---

### `items.py` — 物品

#### 基类 `Item`

- 属性：`name, char`
- `description` property：返回 `name`

#### `Weapon(Item)`

- 额外属性：`atk_bonus, min_floor, max_floor`
- `char = '/'`
- `description`：`f"ATK +{atk_bonus} | 出现于 {floor_range} 层 | 武器"`

#### `Armor(Item)`

- 额外属性：`def_bonus, min_floor, max_floor`
- `char = '['`
- `description`：`f"DEF +{def_bonus} | 出现于 {floor_range} 层 | 护甲"`

#### `Consumable(Item)`

- 额外属性：`effect`（字符串 key）
- `char = '!'`（heal 类）或 `'?'`（非 heal 类）
- `description`：从 `_CONSUMABLE_DESC` 字典查找

消耗品描述字典：

```python
_CONSUMABLE_DESC = {
    "heal_15":   "恢复 30% HP（至少 15 HP）",
    "heal_full": "完全恢复 HP",
    "fireball":  "对视野内最近敌人造成 20 点固定伤害",
    "teleport":  "传送到当前层随机位置",
}
```

#### 物品列表

**武器 `WEAPONS`**：

| 名称 | atk_bonus | min_floor |
|------|-----------|-----------|
| 匕首 | +2 | 1 |
| 短剑 | +4 | 2 |
| 长剑 | +6 | 4 |
| 战斧 | +9 | 6 |
| 圣剑 | +13 | 8 |
| 深渊之刃 | +18 | 11 |
| 混沌战锤 | +25 | 21 |

**护甲 `ARMORS`**：

| 名称 | def_bonus | min_floor |
|------|-----------|-----------|
| 皮甲 | +1 | 1 |
| 锁甲 | +3 | 3 |
| 板甲 | +5 | 5 |
| 龙鳞甲 | +8 | 8 |
| 暗影战甲 | +12 | 11 |
| 虚空护盾 | +18 | 21 |

**消耗品 `CONSUMABLES`**：

| 名称 | effect |
|------|--------|
| 红药水 | `heal_15` |
| 金药水 | `heal_full` |
| 火球卷轴 | `fireball` |
| 传送卷轴 | `teleport` |

**`get_items_for_floor(floor)`**：返回 `min_floor <= floor` 的所有武器 + 护甲 + 全部消耗品。

---

### `combat.py` — 战斗

```python
def calc_damage(attacker_atk, defender_def) -> int:
    raw = attacker_atk - defender_def + random.randint(-1, 2)
    return max(1, raw)   # 最低 1 点伤害

def player_attack(player, enemy) -> str:
    # 使用 player.total_atk 和 enemy.defense
    # 击杀时：enemy.alive = False，返回含"击败"的消息
    # 非击杀：返回含"伤害"的消息

def enemy_attack(enemy, player) -> str:
    # 使用 enemy.atk 和 player.total_def
    # 击杀时：player.alive = False，返回含"击败"的消息
    # 非击杀：返回含"伤害"的消息
```

---

### `game.py` — 游戏状态机

#### 常量

```python
ENEMY_SIGHT_RANGE = 5    # 敌人感知距离（曼哈顿距离）
FLOOR_CACHE_MAX   = 10   # 楼层缓存最大数量
```

#### `Game` 类初始属性

```python
floor = 1
player = Player()
dungeon = Dungeon()
enemies = []
items_on_floor = []    # List of (x, y, Item)
messages = []          # 最多保存 20 条
state = "playing"      # "playing" | "dead"
turn = 0
kills = 0
current_slot = None    # int | None
floor_cache = {}       # {floor_int: snapshot_dict}
floor_cache_order = [] # LRU 顺序
total_enemies_on_floor = 0
max_floor_reached = 1
```

#### 公开方法

**`new_game()`**：重置所有属性，调用 `_generate_floor()`

**`move_player(dx, dy)`** → `bool`：
1. 计算 `nx, ny = player.x + dx, player.y + dy`
2. 若不可通行返回 `False`
3. 若目标格有存活敌人：调用 `combat.player_attack`，若击杀调用 `player.gain_xp`、`kills += 1`，升级时加消息
4. 否则：移动玩家，调用 `dungeon.compute_fov`
5. 调用 `_end_player_turn()`，返回 `True`

**`pickup_item()`** → `bool`：
- 若背包已满：消息"背包已满!"，返回 `False`
- 找到脚下第一个物品，移入背包，消息"拾起了{name}"

**`use_item(index)`** → `bool`：
- Weapon：换装（旧装备回背包），消息含"装备了"
- Armor：换装（旧装备回背包）
- Consumable：调用 `_apply_consumable`，从背包移除

**`drop_item(index)`** → `bool`：从背包移除，放置到 `items_on_floor`，消息"丢弃了{name}"

**`descend_stairs()`** → `bool`：
- 必须站在 `>` 上
- 若当前层为 10 的倍数且 Boss 存活：拒绝，提示"需要击败Boss才能离开!"
- 保存当前楼层到缓存，`floor += 1`，更新 `max_floor_reached`，调用 `_load_or_generate_floor`

**`ascend_stairs()`** → `bool`：
- 若 `floor == 1`：提示"已在最浅层，无法上行"
- 必须站在 `<` 上（检查 `dungeon.upstairs_pos`）
- 保存当前楼层到缓存，`floor -= 1`，调用 `_load_or_generate_floor`

**`add_message(msg)`**：追加消息，超过 20 条时保留最后 20 条

#### 楼层缓存

`_save_floor_to_cache(floor)`：LRU 逻辑，缓存超出 `FLOOR_CACHE_MAX` 时淘汰最早条目

`_load_or_generate_floor(floor)`：命中缓存则还原，否则新生成

**序列化快照** `_serialize_current_floor()` 包含：
- `tiles`（行字符串列表）、`rooms`、`explored`、`stairs_pos`、`upstairs_pos`
- `enemies`（含所有属性：name/char/hp/max_hp/atk/defense/xp_value/min_floor/max_floor/x/y/alive/turns_not_seen/is_boss）
- `items_on_floor`（含 x/y/item.name）
- `total_enemies`

**还原缓存** `_restore_floor_from_cache(floor)`：重建 `Dungeon`、`Enemy` 列表、物品列表，玩家传送至 rooms[0].center()

#### 楼层生成 `_generate_floor()`

1. 新建 `Dungeon` 并调用 `generate()`
2. 若 `floor > 1`：在 `rooms[0]` 的左上角（`room.x, room.y`）放置上楼梯 `<`，设置 `dungeon.upstairs_pos`
3. 玩家位置设为 `rooms[0].center()`
4. 敌人数量：`target_count = min(4 + int(floor * 2), 15)`（普通层，保证升级节奏）；**Boss 层（`floor % 10 == 0`）额外限制为 `min(target_count, 5)`**，从 `rooms[1:]` 随机放置（每房 **1-2 只**，保证每房至少 1 只）
5. **章节 Boss**：`floor % 10 == 0` 时在 `rooms[-1].center()` 放置 `ENEMY_TEMPLATES[4]`（暗影巨龙），`is_boss = True`；Boss 层普通怪上限为 5 只，给玩家专注挑战 Boss 的空间
6. 物品：随机放置 2-5 件到非 rooms[0] 的房间

#### 敌人 AI `_do_enemy_turns()`

对每个存活敌人：
- 判断"在视野中"：曼哈顿距离 `≤ ENEMY_SIGHT_RANGE` **且** 坐标在 `dungeon.visible` 中
- **不在视野中**：
  - `turns_not_seen += 1`（**先递增，再判断**）
  - 若递增后 `turns_not_seen >= 3`：随机游荡（四方向随机一个），不与其他敌人/玩家重叠
  - 否则（`turns_not_seen < 3`）：追踪最后已知方向（先 dx 后 dy），不与其他敌人/玩家重叠
- **在视野中**：`turns_not_seen = 0`
  - 距离 1：调用 `combat.enemy_attack`；玩家死亡时设 `state = "dead"` 并立即返回
  - 距离 >1：向玩家逼近（先 dx 后 dy，不与其他敌人/玩家重叠）

#### 消耗品效果 `_apply_consumable(item)`

- `heal_15`：`heal = max(15, int(max_hp * 0.30))`，实际回复不超过上限
- `heal_full`：`hp = max_hp`
- `fireball`：视野内最近存活敌人受 20 点固定伤害；击杀时获得 XP 并可触发升级
- `teleport`：随机传送到非墙格，重算 FOV

---

### `renderer.py` — 渲染

#### 布局常量

```python
MAP_W   = 80
MAP_H   = 38
PANEL_X = MAP_W + 1   # = 81
PANEL_W = 30
```

#### 颜色对（Color Pairs）

| ID | 用途 | 颜色 |
|----|------|------|
| CP_PLAYER=1 | 玩家 `@` | YELLOW |
| CP_ENEMY=2 | 普通敌人 | RED |
| CP_BOSS=3 | Boss 敌人 | MAGENTA |
| CP_ITEM=4 | 物品 | CYAN |
| CP_STAIRS=5 | 楼梯 `>` `<` | GREEN |
| CP_WALL=6 | 墙 `#` | WHITE |
| CP_FLOOR=7 | 地板 `.` | WHITE |
| CP_DARK=8 | 已探索但不可见 | WHITE |
| CP_UI=9 | UI 文字 | WHITE |
| CP_HP_GREEN=10 | HP > 50% | GREEN |
| CP_HP_RED=11 | HP ≤ 50% | RED |
| CP_MSG=12 | 消息 | YELLOW |

所有颜色背景为 `-1`（默认终端背景）。

#### `Renderer` 类

构造函数接收 `stdscr, game`，初始化 `show_inventory=False, inv_cursor=0`，调用 `init_colors()`。

**`draw()`** 主渲染入口，顺序调用：
1. `stdscr.erase()`
2. `_draw_map()`
3. `_draw_panel()`
4. `_draw_enemy_panel()`
5. `_draw_statusbar()`
6. `_draw_inventory()`（若 `show_inventory`）
7. `stdscr.refresh()`

**`_draw_map()`**：
- 摄像机偏移：玩家居中，不超出地图边界
- 已探索 + 可见：显示实际 tile；墙 `#` → `CP_WALL`（无特殊属性）；楼梯 `>` `<` → `CP_STAIRS, A_BOLD`；地板 `'.'` → `CP_FLOOR, A_DIM`
- 已探索 + 不可见：`CP_DARK, A_DIM`（字符与实际 tile 一致，显示 `#` / `>` / `<` / `.`）
- 未探索：不渲染
- 物品：仅在 `visible` 中显示，`CP_ITEM`
- 敌人：仅在 `visible` 中显示，Boss 用 `CP_BOSS`，`A_BOLD`；
- **雷达模式**：`dungeon.is_fully_explored()` 为 True 时，将**不在视野内**的存活敌人也以 `A_DIM` 显示
- 玩家 `@`：`CP_PLAYER, A_BOLD`

**`_draw_panel()`**（右侧面板，`PANEL_X` 列起）：

```
行0:  深渊传说  第{floor}层  怪:{alive}/{total}   (CP_PLAYER, BOLD)
行1:  ─────────────────────────────
行2:  勇者  Lv.{level}
行3:  HP [████████░░░░]              (12格条，>50%绿，≤50%红)
行4:     {hp}/{max_hp}
行5:  ATK {total_atk}   DEF {total_def}
行6:  XP [▪▪▪▪▪·······]            (12格条，▪=已填 ·=空)
行7:     {xp}/{xp_to_next}
行8:  金币: {gold} 枚
行10: ─ 装备 ──────────────────────
行11: / {weapon.name 或"（无）"}      (CP_ITEM)
行12: [ {armor.name 或"（无）"}       (CP_ITEM)
行13: ▼ {脚下物品名}（有则显示）      (CP_ITEM)
行14: ─ 背包 ──────────────────────
行15: [I]打开  ({count}/{max})
行16~19: 前4件物品名（缩略）
行21: ─ 消息 ──────────────────────
行22~29: 最近8条消息                  (CP_MSG)
```

**`_draw_statusbar()`**：第 `MAP_H` 行显示：
`WASD移动 | G拾取 | I背包 | <上楼 | >下楼 | Q退出`

**`_draw_enemy_panel()`**（行30+，右侧面板）：
- 显示视野内存活敌人，按曼哈顿距离升序，最多4只
- 每行格式：`{char} {name} {hp_bar(4格)} {hp}/{max_hp} A{atk} D{defense}`
- Boss 用 `CP_BOSS`，普通敌人用 `CP_ENEMY`

**`_draw_inventory()`**（背包浮层）：
- 起始位置：`sy=5, sx=10`，宽度 `w=36`
- 带 Unicode 边框（`┌┐├┤└┘─│`）
- 标题行：`│  背包  U:使用/装备  X:丢弃  ESC:关闭`
- 每项格式：`│{▶或空} {序号}. {物品名}│`，当前项高亮反色
- 描述行：显示 `item.description`
- 空背包时显示 `（空）`

**`draw_game_over()`**：
- 居中显示死亡信息（无 won/lost 区分，只有死亡）
- 计算得分：`score = max_floor_reached * 10 + kills * 2 + player.level * 5`
- 显示行：`✦ ✦ ✦  你死了  ✦ ✦ ✦`（红色加粗）、倒下层数、最深探索层、击杀数、最终等级、本局得分
- 按键提示：`按 R 返回标题  |  按 Q 退出`

低级帮助方法：
- `_ch(y, x, ch, cp, attr)` — 单字符，使用 `addch`
- `_str(y, x, s, cp, attr)` — 字符串，使用 `addstr`，自动裁剪宽度

---

### `save.py` — 存档系统

#### 数据库路径

从 `config.json` 读取 `db_path`，相对路径以 `save.py` 所在目录为基础，默认 `abyss_legend.db`。

#### SQLite 表结构

**`saves` 表**：

```sql
CREATE TABLE IF NOT EXISTS saves (
    slot     INTEGER PRIMARY KEY,
    floor    INTEGER NOT NULL,
    level    INTEGER NOT NULL,
    kills    INTEGER NOT NULL,
    saved_at TEXT    NOT NULL,
    data     TEXT    NOT NULL   -- JSON 全量存档
);
```

**`scores` 表**：

```sql
CREATE TABLE IF NOT EXISTS scores (
    id              INTEGER PRIMARY KEY,
    best_floor      INTEGER DEFAULT 0,
    best_kills      INTEGER DEFAULT 0,
    best_level      INTEGER DEFAULT 0,
    best_saved_at   TEXT    DEFAULT '',
    best_score      INTEGER DEFAULT 0,
    best_max_floor  INTEGER DEFAULT 0,
    last_floor      INTEGER DEFAULT 0,
    last_kills      INTEGER DEFAULT 0,
    last_level      INTEGER DEFAULT 0,
    last_score      INTEGER DEFAULT 0,
    last_max_floor  INTEGER DEFAULT 0
);
```

`_connect()` 在连接时自动建表，并用 `ALTER TABLE ADD COLUMN` 做旧库迁移（包含 `best_saved_at`, `best_score`, `best_max_floor`, `last_score`, `last_max_floor`）。

#### 存档序列化格式（`data` JSON）

```json
{
  "version": 1,
  "saved_at": "ISO时间戳",
  "floor": <int>,
  "turn": <int>,
  "kills": <int>,
  "state": "playing",
  "player": {
    "hp": <int>, "max_hp": <int>, "atk": <int>,
    "defense": <int>, "level": <int>, "xp": <int>, "xp_to_next": <int>,
    "gold": <int>, "x": <int>, "y": <int>,
    "weapon": "<name 或 null>",
    "armor":  "<name 或 null>",
    "inventory": ["<name>", ...]
  },
  "dungeon": {
    "width": 80, "height": 40,
    "tiles": ["行字符串", ...],
    "explored": [[x, y], ...],
    "stairs_pos": [x, y],
    "upstairs_pos": [x, y] 或 null,
    "rooms": [{"x": <int>, "y": <int>, "w": <int>, "h": <int>}, ...]
  },
  "enemies": [
    {
      "name": <str>, "char": <str>,
      "hp": <int>, "max_hp": <int>,
      "atk": <int>, "defense": <int>, "xp_value": <int>,
      "min_floor": <int>, "max_floor": <int>,
      "x": <int>, "y": <int>,
      "alive": <bool>,
      "turns_not_seen": <int>,
      "is_boss": <bool>
    }, ...
  ],
  "items_on_floor": [{"x": <int>, "y": <int>, "item": "<name>"}, ...],
  "floor_cache": {"<floor_int>": <snapshot>, ...},
  "floor_cache_order": [<int>, ...],
  "max_floor_reached": <int>,
  "total_enemies_on_floor": <int>
}
```

物品名称通过 `_name_to_item(name)` 从 `WEAPONS + ARMORS + CONSUMABLES` 查找恢复对象（未找到则跳过）。

#### 公开函数

- `save_game(game, slot)` → `None`：全量 JSON 存入 `saves` 表，异常静默
- `load_game(slot)` → `Game | None`：读取反序列化，失败返回 `None`
- `delete_save(slot)` → `None`：删除对应槽位，异常静默
- `list_saves()` → `list`：返回 5 元素列表（dict 或 None），dict 含 `{floor, level, kills, saved_at}`

#### 得分函数

**`save_score(game)`**：
- 计算 `score = max_floor_reached * 10 + kills * 2 + level * 5`
- 若 `score > best_score`：更新 best 和 last 字段；否则仅更新 last 字段
- **注意**：`best_floor` 与 `best_max_floor` 均存储 `max_floor_reached`（两列始终相同）；`last_floor` 存储 `game.floor`（当局终止层）

**`load_best_score()`** → `dict`：
- 返回 `{floor, kills, level, saved_at, score, max_floor}`
- 若无记录或 `best_score == 0` 返回 `{}`

---

### `titlescreen.py` — 标题画面

常量：`_BOX_W = 54`

**`show_title(stdscr)`** → `("new"|"load"|"quit", slot_int)`：

进入阻塞模式（`stdscr.timeout(-1)`），循环处理按键：

- `W/↑`：光标上移（5 槽循环）
- `S/↓`：光标下移（5 槽循环）
- `N`：新游戏 — 若槽有存档弹出覆盖确认，否则直接返回 `("new", slot)`
- `L / Enter / KEY_ENTER`：读档 — 仅当槽有存档时返回 `("load", slot+1)`
- `D`：删除 — 弹出删除确认
- `Q`：返回 `("quit", 0)`
- 确认对话框（`confirm` 状态）：`Y` 执行，`N/ESC` 取消

**`_draw(stdscr, saves, cursor, confirm)`**：
- 盒子居中于终端（`box_x = w // 2 - _BOX_W // 2`，`box_y = h // 2 - 7`）
- 标题框架使用 `╔═╗╠╣╚╝║` 字符
- 游戏标题：`★  深  渊  传  说  ★` / `Abyss Legend`（居中）
- 说明行：`选择槽位  N新游戏  L/Enter读档  D删除  Q退出`
- 5 个存档槽：有存档显示 `槽N  第F层  Lv.L  击杀K  YYYY-MM-DD HH:MM`，空槽显示 `[空]`；当前光标行前缀 `▶`
- 底部：确认对话时显示确认文字，否则显示最高分行（或"暂无历史最高分"）；最高分格式为 `最高分: 第{floor}层  Lv.{level}  击杀{kills}  {saved_at前16字符}`（不显示 score 数值和 max_floor）
- 存档时间字段截取前 16 字符并将 `T` 替换为空格

CJK 感知宽度函数 `_display_width(s)`：
- 使用 `unicodedata.east_asian_width`，W/F 类字符计 2，其余计 1

`_box_line(text, align="center")` → 带边框的行字符串：
- 内容区 `inner = _BOX_W - 6`（`║  ...  ║`，两侧各 2 空格）
- 居中时根据 `_display_width` 计算 padding；左对齐时右补空格

---

### `main.py` — 入口

最小终端尺寸检查：

```python
MIN_COLS  = 112
MIN_LINES = 40
```

**外层循环**（标题→游戏→标题）：

1. `curses.curs_set(0)` 隐藏光标
2. `stdscr.timeout(-1)` 阻塞等待标题
3. 调用 `titlescreen.show_title(stdscr)` 获取 `action, slot`
4. 根据 action 创建或加载 `Game`，设置 `game.current_slot`
5. 创建 `Renderer`，`stdscr.timeout(50)` 非阻塞

**内层循环**（游戏进行中）：

- `state == "dead"` 时：首次调用 `game.save_score()` + `save.delete_save(slot)`（score_saved 标记防重复），渲染死亡画面 → `timeout(-1)` → `getch()` → **`timeout(50)`** → 按键分发：`Q` 退出程序，`R` 返回标题；其余按键 `continue` 回到循环顶部
- 正常游戏：`renderer.draw()`，`stdscr.getch()` 获取按键

**键盘绑定**：

| 按键 | 动作 |
|------|------|
| `W/w/KEY_UP` | `move_player(0, -1)` |
| `S/s/KEY_DOWN` | `move_player(0, 1)` |
| `A/a/KEY_LEFT` | `move_player(-1, 0)` |
| `D/d/KEY_RIGHT` | `move_player(1, 0)` |
| `G/g` | `pickup_item()` |
| `I/i` | 打开背包（`renderer.show_inventory = True`，`inv_cursor = 0`） |
| `<` | `ascend_stairs()` |
| `>` | `descend_stairs()` |
| `Q/q` | 保存并退出程序 |

每次 `acted == True` 后自动存档（若有 `current_slot`）。

**背包处理 `_handle_inventory(key, game, renderer)`**：

| 按键 | 动作 |
|------|------|
| `ESC(27) / I/i` | 关闭背包 |
| `KEY_UP / W/w` | 光标上移（最小 0） |
| `KEY_DOWN / S/s` | 光标下移（最大 `len-1`） |
| `U/u / E/e / Enter(10)` | `game.use_item(cursor)` |
| `X/x` | `game.drop_item(cursor)` |

背包处于打开状态时，**任意按键**（含光标移动 W/S）后均调用 `save.save_game()`。

---

## 游戏机制总结

### 视野系统

- FOV 半径 8 格，360 度射线投射
- 可见区域（亮色）、已探索不可见（暗色）、未探索（不渲染）

### 战斗流程

1. 玩家移动到敌人相邻格 → 自动攻击
2. 伤害 = `max(1, total_atk − enemy.def + randint(-1, 2))`
3. 玩家行动结束 → 所有存活敌人行动（敌人 AI）

### 敌人视野

敌人感知范围：**曼哈顿距离 ≤ 5** 且坐标在 `dungeon.visible` 中。

### 章节系统

- 每 10 层出现章节 Boss（暗影巨龙），必须击败才能下楼
- 每进入新章节（第 11、21、31...层），敌人额外获得 `1.1^chapter` 倍属性加成

### 楼层缓存

- 离开楼层时序列化保存（含敌人状态、物品位置）
- 最多缓存 10 层（LRU 淘汰）
- 返回上一层时恢复缓存状态（不重新生成）

### 存档机制

- 每次玩家行动后自动存档至对应槽位
- 死亡时删除存档（Permadeath）
- 5 个存档槽，标题画面管理

### 得分公式

`score = max_floor_reached × 10 + kills × 2 + player.level × 5`

---

## 测试要求

使用 `pytest` 编写测试，运行 `pytest tests/ -v` 应全部通过（约 94 个测试）。

### `tests/test_combat.py`

- `calc_damage` 最低为 1（即使防御极高）
- 正常范围验证（atk=10, def=3 时伤害 6-9）
- `player_attack` 减少敌人 HP、击杀时 `alive=False`、消息含"击败"/"伤害"
- `enemy_attack` 减少玩家 HP、击杀时 `alive=False`、消息含"击败"/"伤害"

### `tests/test_entities.py`

- Player 初始属性验证（hp/max_hp/atk/defense/level/xp/xp_to_next/gold/inventory/weapon/armor/alive；**不**验证 name、x、y）
- `total_atk/total_def` 含装备和不含装备的计算
- `gain_xp` 升级和不升级的情形（升级后不验证 xp 余量）
- 升级后属性变化：level+1, max_hp+8, hp=max_hp, atk+2, def+1
- `xp_to_next` 公式验证（`80 + 50 * (level-1)`）
- `max_inventory` = `8 + level - 1`
- `ENEMY_TEMPLATES` 共 7 个，最后一个为深渊领主
- `get_enemies_for_floor` 过滤验证（含边界测试 floor=10、11、20、21）：floor=10 不包含暗影巨龙（min_floor=11 > 10）；floor=11 包含暗影巨龙和亡灵骑士
- `make_enemy` 缩放验证（HP 精确值；chapter 系数仅验证 `floor=11 > floor=1`；DEF 精确值）
- `is_boss` 默认 `False`，`turns_not_seen` 默认 `0`

### `tests/test_dungeon.py`

- `Room.center()` 和 `intersects()`（重叠为 True、分离为 False；**不**测试边界接触情形）
- `Dungeon(width=20, height=10)` 初始全墙（用小尺寸加速测试）
- `generate()` 生成至少 2 个房间、有非墙格子、`stairs_pos` 指向 `TILE_STAIRS`
- `is_walkable` 地板可通行、越界返回 False（**不**显式测试墙格返回 False）
- `compute_fov` 玩家位置始终可见；调用后 `explored` 非空且 `>= 首次数量`
- `TILE_UPSTAIRS == '<'`
- `upstairs_pos` 默认 None；可手动设置并验证可通行
- `is_fully_explored` 初始 False；手动标记全部非墙格后 True；移除一格后 False

### `tests/test_items.py`

- `Weapon` 属性验证：`atk_bonus`、`char='/'`、`name`
- `Armor` 属性验证：`def_bonus`、`char='['`
- `Consumable` 属性验证：`heal_15` → `char='!'`；`fireball` → `char='?'`
- 列表数量：`len(WEAPONS)==7`、`len(ARMORS)==6`、`len(CONSUMABLES)==4`
- 全部 4 种消耗品 `description` 字符串精确匹配
- `Weapon.description` / `Armor.description` 精确匹配（含上限 `max_floor` 和开放式 `999+`）
- `get_items_for_floor` 按楼层过滤：floor=1（含匕首/不含圣剑）、floor=10（含圣剑/龙鳞甲）、floor=11（含深渊之刃/暗影战甲）、floor=20/21（混沌战锤/虚空护盾边界）；消耗品在所有楼层均返回 4 种
- **注意**：WEAPONS/ARMORS 列表中每个条目的具体 `atk_bonus`/`def_bonus`/`min_floor` 数值**不**在测试中单独断言

### `tests/test_game.py`

- `new_game` 后基本状态验证（floor=1、player.alive、player.hp=30、玩家在 rooms[0].center()）
- `add_message` 保留最近 20 条
- `move_player` 碰墙返回 False；可走地板返回 True
- `pickup_item` 正常拾取、背包满时拒绝；`max_inventory` 随等级增长
- `use_item` 武器/护甲换装（旧装备回背包）、消耗品效果（heal_15 / heal_full）、不越疗上限
- `drop_item` 移出背包、放置到玩家位置、越界索引返回 False
- `descend_stairs` 不在楼梯上返回 False；成功后 floor=2；第10层**清空敌人**后可下楼（floor→11）
- `ascend_stairs` floor=1 返回 False；不在上楼梯格返回 False；成功后 floor 减 1
- `total_enemies_on_floor` / `max_floor_reached` 属性存在且默认值正确
- `max_floor_reached` 下楼后更新
- 楼层缓存：`_save_floor_to_cache` 存入；缓存满 10 层时淘汰最旧条目
- `current_slot` 初始为 None

### `tests/test_save.py`

- `save_game / load_game` 往返验证：floor、player 属性（hp/level/gold）、背包物品、装备武器、`max_floor_reached`、`floor_cache`（含 int 键还原）
- `delete_save` 后 `load_game` 返回 None；`list_saves` 返回 5 元素列表；有存档槽返回含 floor/kills 的 dict
- `save_score / load_best_score`：得分公式验证、高分更新（score 比较）、低分不覆盖最高分、`load_best_score` 返回 `{floor, kills, level, score, max_floor}`

---

## 注意事项

1. **CJK 字符宽度**：标题画面使用 `unicodedata.east_asian_width` 处理中文字符（全角/宽字符计 2 列），否则框线对不齐
2. **curses.error 静默处理**：所有 `addch/addstr` 调用需在 `try/except curses.error` 中（终端边界写入会报错）
3. **向下楼梯 `>` 可通行**：`is_walkable` 判断非 `TILE_WALL` 即可通行，楼梯 tile 也是可走的
4. **上楼梯放置位置**：放在 `rooms[0]` 的 `(room.x, room.y)` 左上角，而非中心
5. **JSON 反序列化**：`floor_cache` 键从 JSON 还原为 `int`（JSON 只能有字符串键）；`save.py._deserialize()` 中敌人 `min_floor` 缺失默认 `1`、`max_floor` 缺失默认 `10`；`game.py._restore_floor_from_cache()` 中同字段缺失时 `max_floor` 默认 `999`
6. **数据库迁移**：`_connect()` 用 `ALTER TABLE ADD COLUMN` + 捕获异常实现向前兼容
7. **score_saved 标记**：死亡屏幕循环中防止重复写分、重复删档
8. **`timeout` 切换**：标题画面阻塞 `-1`；游戏进行中 50ms 非阻塞；死亡画面：先 `timeout(-1)` 阻塞等待 `getch()`，**获取按键后立即 `timeout(50)`**，再分发按键（Q/R/其他）

---

## 运行方式

```bash
# Python 3.10+ 环境
python main.py
```

运行测试：

```bash
pytest tests/ -v
```

