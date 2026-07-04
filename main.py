import curses

import save
import titlescreen
from game import Game
from renderer import Renderer


MIN_COLS = 112
MIN_LINES = 40


def _safe_curs_set(visibility):
    try:
        curses.curs_set(visibility)
    except curses.error:
        pass


def _safe_keypad(stdscr, enabled):
    try:
        stdscr.keypad(enabled)
    except curses.error:
        pass


def _terminal_too_small(stdscr):
    try:
        lines, cols = stdscr.getmaxyx()
    except curses.error:
        lines, cols = MIN_LINES, MIN_COLS
    return cols < MIN_COLS or lines < MIN_LINES


def _show_too_small_message(stdscr):
    try:
        stdscr.erase()
        lines, cols = stdscr.getmaxyx()
        message = f"Terminal too small: need at least {MIN_COLS}x{MIN_LINES}."
        current = f"Current size: {cols}x{lines}. Press any key to exit."
        stdscr.addstr(max(0, lines // 2 - 1), max(0, (cols - len(message)) // 2), message)
        stdscr.addstr(max(0, lines // 2), max(0, (cols - len(current)) // 2), current)
        stdscr.refresh()
        stdscr.timeout(-1)
        stdscr.getch()
    except curses.error:
        pass


def _handle_inventory(key, game, renderer):
    inventory = game.player.inventory

    if key in (27, ord("i"), ord("I")):
        renderer.show_inventory = False
        return True

    if key in (curses.KEY_UP, ord("w"), ord("W")):
        renderer.inv_cursor = max(0, renderer.inv_cursor - 1)
        return True

    if key in (curses.KEY_DOWN, ord("s"), ord("S")):
        renderer.inv_cursor = min(max(0, len(inventory) - 1), renderer.inv_cursor + 1)
        return True

    if key in (ord("u"), ord("U"), ord("e"), ord("E"), 10, curses.KEY_ENTER):
        game.use_item(renderer.inv_cursor)
        renderer.inv_cursor = min(renderer.inv_cursor, max(0, len(game.player.inventory) - 1))
        return True

    if key in (ord("x"), ord("X")):
        game.drop_item(renderer.inv_cursor)
        renderer.inv_cursor = min(renderer.inv_cursor, max(0, len(game.player.inventory) - 1))
        return True

    return False


def _handle_game_key(key, game, renderer):
    if key in (ord("w"), ord("W"), curses.KEY_UP):
        return game.move_player(0, -1)
    if key in (ord("s"), ord("S"), curses.KEY_DOWN):
        return game.move_player(0, 1)
    if key in (ord("a"), ord("A"), curses.KEY_LEFT):
        return game.move_player(-1, 0)
    if key in (ord("d"), ord("D"), curses.KEY_RIGHT):
        return game.move_player(1, 0)
    if key in (ord("g"), ord("G")):
        return game.pickup_item()
    if key in (ord("i"), ord("I")):
        renderer.show_inventory = True
        renderer.inv_cursor = 0
        return True
    if key == ord("<"):
        return game.ascend_stairs()
    if key == ord(">"):
        return game.descend_stairs()
    return False


def main(stdscr):
    _safe_curs_set(0)
    _safe_keypad(stdscr, True)

    while True:
        if _terminal_too_small(stdscr):
            _show_too_small_message(stdscr)
            return

        try:
            stdscr.timeout(-1)
        except curses.error:
            pass

        action, slot = titlescreen.show_title(stdscr)
        if action == "quit":
            return
        if action == "new":
            game = Game()
            game.new_game()
            game.current_slot = slot
        elif action == "load":
            game = save.load_game(slot)
            if game is None:
                continue
            game.current_slot = slot
        else:
            continue

        renderer = Renderer(stdscr, game)
        try:
            stdscr.timeout(50)
        except curses.error:
            pass

        score_saved = False
        while True:
            current_slot = game.current_slot

            if game.state == "dead":
                if not score_saved:
                    save.save_score(game)
                    if current_slot:
                        save.delete_save(current_slot)
                    score_saved = True

                renderer.draw_game_over()
                try:
                    stdscr.timeout(-1)
                except curses.error:
                    pass
                key = stdscr.getch()
                try:
                    stdscr.timeout(50)
                except curses.error:
                    pass

                if key in (ord("q"), ord("Q")):
                    return
                if key in (ord("r"), ord("R")):
                    break
                continue

            renderer.draw()
            key = stdscr.getch()
            if key == -1:
                continue

            if renderer.show_inventory:
                _handle_inventory(key, game, renderer)
                if current_slot:
                    save.save_game(game, current_slot)
                continue

            if key in (ord("q"), ord("Q")):
                if current_slot:
                    save.save_game(game, current_slot)
                return

            acted = _handle_game_key(key, game, renderer)
            if acted and current_slot:
                save.save_game(game, current_slot)


if __name__ == "__main__":
    curses.wrapper(main)
