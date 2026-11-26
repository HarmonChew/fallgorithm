import numpy as np

from block_stack_ai import experiment055 as e55


def test_interleave_round_robin():
    rounds, rows = e55.interleave([np.array([10, 11]), np.array([20, 21]), np.array([30, 31])])
    assert rounds.tolist() == [0, 1, 2, 0, 1, 2]
    assert rows.tolist() == [10, 20, 30, 11, 21, 31]


def test_interleave_uneven():
    rounds, rows = e55.interleave([np.array([1, 2]), np.array([3])])
    assert rounds.tolist() == [0, 1, 0] and rows.tolist() == [1, 3, 2]


def test_shortlist_is_stable_descending():
    assert e55.shortlist(np.array([1.0, 3.0, 3.0, 2.0, 5.0]), 4).tolist() == [4, 1, 2, 3]


def test_narrow_stable_on_ties():
    order = np.array([4, 1, 2, 3])
    assert e55.narrow(order, np.array([1.0, 1.0, 0.5, 2.0])).tolist() == [3, 4]
    assert e55.narrow(order, np.array([1.0, 1.0, 1.0, 1.0])).tolist() == [4, 1]


def test_winner_first_on_tie_strict_greater_otherwise():
    q = np.array([0.0, 2.0, 0.0, 2.0, 1.0])
    assert e55.winner(np.array([3, 1]), q) == 3
    assert e55.winner(np.array([1, 3]), q) == 1
    assert e55.winner(np.array([4, 3]), q) == 3


def test_tie_in_max():
    assert e55.tie_in_max(np.array([1.0, 2.0, 2.0]))
    assert not e55.tie_in_max(np.array([1.0, 2.0, 1.0]))
