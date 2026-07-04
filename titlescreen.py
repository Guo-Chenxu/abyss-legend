import curses
import unicodedata

import save


_BOX_W = 54


def show_title(stdscr):
    try:
        stdscr.timeout(-1)
    except curses.error:
        pass

    cursor = 0
    confirm = None
    while True:
        saves = save.list_saves()
        _draw(stdscr, saves, cursor, confirm)
        key = stdscr.getch()

        if confirm is not None:
            if key in (ord("y"), ord("Y")):
                action, slot = confirm
                if action == "new":
                    return "new", slot + 1
                if action == "delete":
                    save.delete_save(slot + 1)
                    confirm = None
                    continue
            elif key in (ord("n"), ord("N"), 27):
                confirm = None
            continue

        if key in (curses.KEY_UP, ord("w"), ord("W")):
            cursor = (cursor - 1) % 5
        elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
            cursor = (cursor + 1) % 5
        elif key in (ord("n"), ord("N")):
            if saves[cursor] is not None:
                confirm = ("new", cursor)
            else:
                return "new", cursor + 1
        elif key in (ord("l"), ord("L"), 10, 13, curses.KEY_ENTER):
            if saves[cursor] is not None:
                return "load", cursor + 1
        elif key in (ord("d"), ord("D")):
            if saves[cursor] is not None:
                confirm = ("delete", cursor)
        elif key in (ord("q"), ord("Q")):
            return "quit", 0


def _draw(stdscr, saves, cursor, confirm):
    try:
        stdscr.erase()
        h, w = stdscr.getmaxyx()
    except curses.error:
        h, w = 24, 80

    box_x = max(0, w // 2 - _BOX_W // 2)
    box_y = max(0, h // 2 - 7)
    lines = [
        "╔" + "═" * (_BOX_W - 2) + "╗",
        _box_line("★  深  渊  传  说  ★"),
        _box_line("Abyss Legend"),
        "╠" + "═" * (_BOX_W - 2) + "╣",
        _box_line("选择槽位  N新游戏  L/Enter读档  D删除  Q退出"),
    ]

    for index in range(5):
        entry = saves[index] if index < len(saves) else None
        prefix = "▶" if index == cursor else " "
        if entry is None:
            text = f"{prefix} 槽{index + 1}  [空]"
        else:
            saved_at = str(entry.get("saved_at", ""))[:16].replace("T", " ")
            text = (
                f"{prefix} 槽{index + 1}  第{entry.get('floor', 0)}层  "
                f"Lv.{entry.get('level', 0)}  击杀{entry.get('kills', 0)}  {saved_at}"
            )
        lines.append(_box_line(text, align="left"))

    lines.append("╠" + "═" * (_BOX_W - 2) + "╣")
    if confirm is not None:
        action, slot = confirm
        verb = "覆盖并开始新游戏" if action == "new" else "删除存档"
        bottom = f"确认{verb} 槽{slot + 1}?  Y确认  N/ESC取消"
    else:
        best = save.load_best_score()
        if best:
            saved_at = str(best.get("saved_at", ""))[:16].replace("T", " ")
            bottom = (
                f"最高分: 第{best.get('floor', 0)}层  Lv.{best.get('level', 0)}  "
                f"击杀{best.get('kills', 0)}  {saved_at}"
            )
        else:
            bottom = "暂无历史最高分"
    lines.append(_box_line(bottom))
    lines.append("╚" + "═" * (_BOX_W - 2) + "╝")

    for offset, line in enumerate(lines):
        try:
            stdscr.addstr(box_y + offset, box_x, line)
        except curses.error:
            pass

    try:
        stdscr.refresh()
    except curses.error:
        pass


def _display_width(s):
    width = 0
    for ch in str(s):
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _box_line(text, align="center"):
    inner = _BOX_W - 6
    text = str(text)
    text_width = _display_width(text)
    if text_width > inner:
        text = _clip_display(text, inner)
        text_width = _display_width(text)

    if align == "left":
        left = 0
        right = max(0, inner - text_width)
    else:
        left = max(0, (inner - text_width) // 2)
        right = max(0, inner - text_width - left)
    return "║  " + " " * left + text + " " * right + "  ║"


def _clip_display(text, max_width):
    out = []
    used = 0
    for ch in str(text):
        ch_width = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + ch_width > max_width:
            break
        out.append(ch)
        used += ch_width
    return "".join(out)
