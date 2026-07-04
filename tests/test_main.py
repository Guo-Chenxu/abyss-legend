import curses

from game import Game
from items import CONSUMABLES, WEAPONS

import main


class DummyRenderer:
    def __init__(self):
        self.show_inventory = True
        self.inv_cursor = 0


class DummyScreen:
    def __init__(self):
        self.keypad_calls = []
        self.timeouts = []

    def getmaxyx(self):
        return (main.MIN_LINES, main.MIN_COLS)

    def timeout(self, value):
        self.timeouts.append(value)

    def keypad(self, enabled):
        self.keypad_calls.append(enabled)


def test_main_enables_keypad_for_arrow_keys(monkeypatch):
    screen = DummyScreen()
    monkeypatch.setattr(main, "_safe_curs_set", lambda visibility: None)
    monkeypatch.setattr(main.titlescreen, "show_title", lambda stdscr: ("quit", 0))

    main.main(screen)

    assert screen.keypad_calls == [True]


def test_handle_inventory_closes_with_escape_and_i_keys():
    game = Game()
    renderer = DummyRenderer()

    assert main._handle_inventory(27, game, renderer) is True
    assert renderer.show_inventory is False

    renderer.show_inventory = True
    assert main._handle_inventory(ord("i"), game, renderer) is True
    assert renderer.show_inventory is False


def test_handle_inventory_moves_cursor_within_inventory_bounds():
    game = Game()
    game.player.inventory = [WEAPONS[0], CONSUMABLES[0]]
    renderer = DummyRenderer()

    assert main._handle_inventory(curses.KEY_DOWN, game, renderer) is True
    assert renderer.inv_cursor == 1
    assert main._handle_inventory(curses.KEY_DOWN, game, renderer) is True
    assert renderer.inv_cursor == 1
    assert main._handle_inventory(ord("w"), game, renderer) is True
    assert renderer.inv_cursor == 0
    assert main._handle_inventory(curses.KEY_UP, game, renderer) is True
    assert renderer.inv_cursor == 0


def test_handle_inventory_uses_and_drops_selected_item_and_adjusts_cursor():
    game = Game()
    game.player.inventory = [CONSUMABLES[0], WEAPONS[0]]
    renderer = DummyRenderer()
    renderer.inv_cursor = 1

    assert main._handle_inventory(ord("x"), game, renderer) is True
    assert game.player.inventory == [CONSUMABLES[0]]
    assert renderer.inv_cursor == 0

    assert main._handle_inventory(10, game, renderer) is True
    assert game.player.inventory == []
    assert renderer.inv_cursor == 0
