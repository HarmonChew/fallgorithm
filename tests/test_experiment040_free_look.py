"""Experiment 040's free look: the reach check behind "every next piece a place to go" and
the board row it sends to the search's ranking (no games, no replay)."""

from __future__ import annotations

import importlib.util

from block_stack_ai import engine, native
from block_stack_ai.heuristic import GRID_ROWS, HIDDEN_ROWS


def _module():
    path = (engine.PROJECT_ROOT / "experiments" / "040-wide-search-230-319" / "free_look.py")
    spec = importlib.util.spec_from_file_location("free_look_040", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CFG = {"game": {"ruleset": "classic_ntsc_double_killscreen"}, "start_level": 18}


def _filled_to(rows: int) -> int:
    """A column filled from the floor up ``rows`` rows (bit r is grid row r, 0 at the top)."""
    return sum(1 << r for r in range(GRID_ROWS - rows, GRID_ROWS))


def test_empty_board_leaves_every_piece_a_place_one_and_two_plies():
    m = _module()
    empty = (0,) * native.WIDTH
    assert m._has_place(empty, 250, CFG, 1)
    assert m._has_place(empty, 250, CFG, 2)


def test_full_stack_leaves_no_place():
    m = _module()
    # the whole visible field filled (only the two hidden rows free): no piece fits
    full = tuple(_filled_to(GRID_ROWS - HIDDEN_ROWS) for _ in range(native.WIDTH))
    assert not m._has_place(full, 250, CFG, 1)


def test_row_sends_visible_rows_and_the_agent_fields():
    m = _module()
    cols = tuple(_filled_to(3) for _ in range(native.WIDTH))
    row = m._row(cols, 251, 7, 2)
    assert list(row[:native.WIDTH]) == [c >> HIDDEN_ROWS for c in cols]
    assert row[native.WIDTH] == 251 and row[native.WIDTH + 2] == 7 and row[native.WIDTH + 3] == 2
