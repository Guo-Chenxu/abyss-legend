import curses
import unicodedata

from dungeon import TILE_FLOOR, TILE_STAIRS, TILE_UPSTAIRS, TILE_WALL


MAP_W = 80
MAP_H = 38
PANEL_X = MAP_W + 1
PANEL_W = 30

CP_PLAYER = 1
CP_ENEMY = 2
CP_BOSS = 3
CP_ITEM = 4
CP_STAIRS = 5
CP_WALL = 6
CP_FLOOR = 7
CP_DARK = 8
CP_UI = 9
CP_HP_GREEN = 10
CP_HP_RED = 11
CP_MSG = 12


class Renderer:
    def __init__(self, stdscr, game):
        self.stdscr = stdscr
        self.game = game
        self.show_inventory = False
        self.inv_cursor = 0
        self._colors_enabled = False
        self.init_colors()

    def init_colors(self):
        try:
            curses.start_color()
            curses.use_default_colors()
            pairs = (
                (CP_PLAYER, curses.COLOR_YELLOW),
                (CP_ENEMY, curses.COLOR_RED),
                (CP_BOSS, curses.COLOR_MAGENTA),
                (CP_ITEM, curses.COLOR_CYAN),
                (CP_STAIRS, curses.COLOR_GREEN),
                (CP_WALL, curses.COLOR_WHITE),
                (CP_FLOOR, curses.COLOR_WHITE),
                (CP_DARK, curses.COLOR_WHITE),
                (CP_UI, curses.COLOR_WHITE),
                (CP_HP_GREEN, curses.COLOR_GREEN),
                (CP_HP_RED, curses.COLOR_RED),
                (CP_MSG, curses.COLOR_YELLOW),
            )
            for pair_id, fg in pairs:
                curses.init_pair(pair_id, fg, -1)
            self._colors_enabled = True
        except curses.error:
            self._colors_enabled = False

    def draw(self):
        try:
            self.stdscr.erase()
        except curses.error:
            pass
        self._draw_map()
        self._draw_panel()
        self._draw_enemy_panel()
        self._draw_statusbar()
        if self.show_inventory:
            self._draw_inventory()
        try:
            self.stdscr.refresh()
        except curses.error:
            pass

    def _draw_map(self):
        dungeon = self.game.dungeon
        player = self.game.player
        cam_x = max(0, min(player.x - MAP_W // 2, max(0, dungeon.width - MAP_W)))
        cam_y = max(0, min(player.y - MAP_H // 2, max(0, dungeon.height - MAP_H)))

        for sy in range(MAP_H):
            y = cam_y + sy
            if y >= dungeon.height:
                continue
            for sx in range(MAP_W):
                x = cam_x + sx
                if x >= dungeon.width:
                    continue
                pos = (x, y)
                if pos in dungeon.visible:
                    tile = dungeon.tiles[y][x]
                    if tile == TILE_WALL:
                        self._ch(sy, sx, tile, CP_WALL)
                    elif tile in (TILE_STAIRS, TILE_UPSTAIRS):
                        self._ch(sy, sx, tile, CP_STAIRS, curses.A_BOLD)
                    else:
                        self._ch(sy, sx, tile, CP_FLOOR, curses.A_DIM)
                elif pos in dungeon.explored:
                    self._ch(sy, sx, dungeon.tiles[y][x], CP_DARK, curses.A_DIM)

        for x, y, item in self.game.items_on_floor:
            if (x, y) in dungeon.visible and cam_x <= x < cam_x + MAP_W and cam_y <= y < cam_y + MAP_H:
                self._ch(y - cam_y, x - cam_x, item.char, CP_ITEM)

        radar = False
        try:
            radar = dungeon.is_fully_explored()
        except Exception:
            radar = False
        for enemy in self.game.enemies:
            if not enemy.alive:
                continue
            visible = (enemy.x, enemy.y) in dungeon.visible
            if not visible and not radar:
                continue
            if cam_x <= enemy.x < cam_x + MAP_W and cam_y <= enemy.y < cam_y + MAP_H:
                cp = CP_BOSS if enemy.is_boss else CP_ENEMY
                attr = curses.A_BOLD if enemy.is_boss and visible else 0
                if not visible:
                    attr |= curses.A_DIM
                self._ch(enemy.y - cam_y, enemy.x - cam_x, enemy.char, cp, attr)

        if cam_x <= player.x < cam_x + MAP_W and cam_y <= player.y < cam_y + MAP_H:
            self._ch(player.y - cam_y, player.x - cam_x, "@", CP_PLAYER, curses.A_BOLD)

    def _draw_panel(self):
        game = self.game
        player = game.player
        alive = sum(1 for enemy in game.enemies if enemy.alive)
        total = getattr(game, "total_enemies_on_floor", len(game.enemies))

        self._str(0, PANEL_X, f"深渊传说  第{game.floor}层  怪:{alive}/{total}", CP_PLAYER, curses.A_BOLD)
        self._str(1, PANEL_X, "─" * (PANEL_W - 1), CP_UI)
        self._str(2, PANEL_X, f"{player.name}  Lv.{player.level}", CP_UI)

        hp_ratio = _ratio(player.hp, player.max_hp)
        hp_fill = int(hp_ratio * 12)
        hp_bar = "█" * hp_fill + "░" * (12 - hp_fill)
        hp_cp = CP_HP_GREEN if hp_ratio > 0.5 else CP_HP_RED
        self._str(3, PANEL_X, "HP [", CP_UI)
        self._str(3, PANEL_X + 4, hp_bar, hp_cp)
        self._str(3, PANEL_X + 16, "]", CP_UI)
        self._str(4, PANEL_X, f"   {player.hp}/{player.max_hp}", CP_UI)
        self._str(5, PANEL_X, f"ATK {player.total_atk}   DEF {player.total_def}", CP_UI)

        xp_ratio = _ratio(player.xp, player.xp_to_next)
        xp_fill = int(xp_ratio * 12)
        xp_bar = "▪" * xp_fill + "·" * (12 - xp_fill)
        self._str(6, PANEL_X, f"XP [{xp_bar}]", CP_UI)
        self._str(7, PANEL_X, f"   {player.xp}/{player.xp_to_next}", CP_UI)
        self._str(8, PANEL_X, f"金币: {player.gold} 枚", CP_UI)

        self._str(10, PANEL_X, "─ 装备 ─────────────────────", CP_UI)
        weapon = player.weapon.name if player.weapon is not None else "（无）"
        armor = player.armor.name if player.armor is not None else "（无）"
        self._str(11, PANEL_X, f"/ {weapon}", CP_ITEM)
        self._str(12, PANEL_X, f"[ {armor}", CP_ITEM)
        underfoot = self._item_underfoot()
        if underfoot is not None:
            self._str(13, PANEL_X, f"▼ {underfoot.name}", CP_ITEM)

        self._str(14, PANEL_X, "─ 背包 ─────────────────────", CP_UI)
        self._str(15, PANEL_X, f"[I]打开  ({len(player.inventory)}/{player.max_inventory})", CP_UI)
        for offset, item in enumerate(player.inventory[:4]):
            self._str(16 + offset, PANEL_X, item.name, CP_ITEM)

        self._str(21, PANEL_X, "─ 消息 ─────────────────────", CP_UI)
        for offset, msg in enumerate(game.messages[-8:]):
            self._str(22 + offset, PANEL_X, msg, CP_MSG)

    def _draw_statusbar(self):
        self._str(MAP_H, 0, "WASD移动 | G拾取 | I背包 | <上楼 | >下楼 | Q退出", CP_UI, curses.A_BOLD)

    def _draw_enemy_panel(self):
        player = self.game.player
        visible_enemies = [
            enemy for enemy in self.game.enemies
            if enemy.alive and (enemy.x, enemy.y) in self.game.dungeon.visible
        ]
        visible_enemies.sort(key=lambda enemy: abs(enemy.x - player.x) + abs(enemy.y - player.y))
        for offset, enemy in enumerate(visible_enemies[:4]):
            row = 30 + offset
            fill = int(_ratio(enemy.hp, enemy.max_hp) * 4)
            hp_bar = "█" * fill + "░" * (4 - fill)
            text = f"{enemy.char} {enemy.name} {hp_bar} {enemy.hp}/{enemy.max_hp} A{enemy.atk} D{enemy.defense}"
            self._str(row, PANEL_X, text, CP_BOSS if enemy.is_boss else CP_ENEMY)

    def _draw_inventory(self):
        sy, sx, w = 5, 10, 36
        inv = self.game.player.inventory
        h = max(8, min(18, len(inv) + 6))
        self._str(sy, sx, "┌" + "─" * (w - 2) + "┐", CP_UI)
        self._str(sy + 1, sx, _bordered("  背包  U:使用/装备  X:丢弃  ESC:关闭", w), CP_UI)
        self._str(sy + 2, sx, "├" + "─" * (w - 2) + "┤", CP_UI)

        if not inv:
            self._str(sy + 3, sx, _bordered("  （空）", w), CP_UI)
        else:
            self.inv_cursor = max(0, min(self.inv_cursor, len(inv) - 1))
            max_items = h - 5
            start = 0
            if self.inv_cursor >= max_items:
                start = self.inv_cursor - max_items + 1
            for line, index in enumerate(range(start, min(len(inv), start + max_items))):
                item = inv[index]
                arrow = "▶" if index == self.inv_cursor else " "
                text = f"{arrow} {index + 1}. {item.name}"
                row = sy + 3 + line
                attr = curses.A_REVERSE if index == self.inv_cursor else 0
                self._str(row, sx, _bordered(text, w), CP_ITEM, attr)

            desc = inv[self.inv_cursor].description
            self._str(sy + h - 2, sx, _bordered(desc, w), CP_UI)

        self._str(sy + h - 1, sx, "└" + "─" * (w - 2) + "┘", CP_UI)

    def draw_game_over(self):
        try:
            self.stdscr.erase()
        except curses.error:
            pass
        try:
            height, width = self.stdscr.getmaxyx()
        except curses.error:
            height, width = 40, 112
        player = self.game.player
        score = self.game.max_floor_reached * 10 + self.game.kills * 2 + player.level * 5
        lines = [
            ("✦ ✦ ✦  你死了  ✦ ✦ ✦", CP_HP_RED, curses.A_BOLD),
            (f"倒下层数: 第{self.game.floor}层", CP_UI, 0),
            (f"最深探索层: 第{self.game.max_floor_reached}层", CP_UI, 0),
            (f"击杀数: {self.game.kills}", CP_UI, 0),
            (f"最终等级: Lv.{player.level}", CP_UI, 0),
            (f"本局得分: {score}", CP_MSG, curses.A_BOLD),
            ("按 R 返回标题  |  按 Q 退出", CP_UI, 0),
        ]
        start_y = max(0, height // 2 - len(lines) // 2)
        for offset, (text, cp, attr) in enumerate(lines):
            self._str(start_y + offset, max(0, (width - _display_width(text)) // 2), text, cp, attr)
        try:
            self.stdscr.refresh()
        except curses.error:
            pass

    def _item_underfoot(self):
        px, py = self.game.player.x, self.game.player.y
        for x, y, item in self.game.items_on_floor:
            if (x, y) == (px, py):
                return item
        return None

    def _attr(self, cp, attr=0):
        try:
            color = curses.color_pair(cp) if self._colors_enabled else 0
        except curses.error:
            color = 0
        return color | attr

    def _ch(self, y, x, ch, cp, attr=0):
        try:
            self.stdscr.addch(y, x, ch, self._attr(cp, attr))
        except curses.error:
            pass

    def _str(self, y, x, s, cp, attr=0):
        try:
            height, width = self.stdscr.getmaxyx()
        except curses.error:
            height, width = MAP_H + 2, PANEL_X + PANEL_W
        if y < 0 or y >= height or x >= width:
            return
        s = str(s)
        if x < 0:
            s = _clip_display_left(s, -x)
            x = 0
        max_width = max(0, min(width - x, PANEL_W if x >= PANEL_X else width - x))
        if max_width <= 0:
            return
        try:
            self.stdscr.addstr(y, x, _clip_display(s, max_width), self._attr(cp, attr))
        except curses.error:
            pass


def _ratio(value, maximum):
    if maximum <= 0:
        return 0.0
    return max(0.0, min(1.0, value / maximum))


def _display_width(s):
    width = 0
    for ch in str(s):
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _clip_display(s, max_width):
    out = []
    used = 0
    for ch in str(s):
        ch_width = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + ch_width > max_width:
            break
        out.append(ch)
        used += ch_width
    return "".join(out)


def _clip_display_left(s, columns_to_remove):
    used = 0
    chars = list(str(s))
    for index, ch in enumerate(chars):
        ch_width = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + ch_width > columns_to_remove:
            return "".join(chars[index:])
        used += ch_width
    return ""


def _pad_display(s, width):
    clipped = _clip_display(s, width)
    return clipped + " " * max(0, width - _display_width(clipped))


def _bordered(text, width):
    inner = width - 2
    return "│" + _pad_display(text, inner) + "│"
