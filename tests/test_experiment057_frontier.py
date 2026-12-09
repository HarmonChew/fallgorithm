import numpy as np
import pytest

from block_stack_ai import experiment036 as e36, experiment047 as e47
from block_stack_ai import experiment056b_frontier as f56, experiment057_frontier as e57, native


def test_guard_admits_only_close_values_on_positive_backups():
    backup = np.array([1000.0, 1000.0, 0.0, -5.0, 1000.0])
    difference = np.array([22_800.0, 22_800.5, 100.0, 100.0, -400.0])
    assert e57.guarded(backup, difference).tolist() == [6700.0, 1000.0, 0.0, -5.0, 900.0]


def test_guard_on_retained_audit_rows():
    found = e57.formula_check(e57.read(e57.AUDIT))
    assert found["native_picks_recovered"] == 4
    assert found["near_topout_filtered"] == 16
    assert found["opening_afterstates_admitted"] == 448


def test_probe_positions():
    chosen, *_ = e57.seeds()
    assert (len(chosen), chosen[0], chosen[-1]) == (100, 4658, 58315)


@pytest.mark.integration
@pytest.mark.native
def test_guarded_frontier_filters_far_values_and_replays_v36():
    """Every value one limit above the shallow prior is filtered, so v36 replays exactly."""
    stored = e47.stored()
    seed = next(iter(stored))
    early = e36._bytes(e47.network_paths(e47.BASE)["early"])
    errors = []

    @native.FrontierValues
    def far(rows, count, values):
        try:
            board = np.ctypeslib.as_array(rows, (count * f56.STRIDE,)).reshape(count, -1)
            dump = np.zeros((count, native.DUMP_STRIDE), dtype=np.int32)
            dump[:, :native.WIDTH + 1] = board[:, :native.WIDTH + 1]
            dump[:, native.WIDTH + 2:native.WIDTH + 4] = board[:, -2:]
            prior = np.array(native.net_values(early, dump.tobytes(), line_cap=430,
                                               start_level=18))
            np.ctypeslib.as_array(values, (count,))[:] = prior + 2 * e57.LIMIT
            return 0
        except Exception as exc:
            errors.append(exc)
            return -1

    try:
        got = f56.play_checked(seed, far, e57.GUARD, e57.AGENT)
    except native.NativeError:
        if errors:
            raise errors[0]
        raise
    assert got["inputs"] == stored[seed]["inputs"]
    assert got["result"]["final_state_hash"] == stored[seed]["result"]["final_state_hash"]


def test_guard_requires_a_frontier():
    with pytest.raises(ValueError):
        e47._game(next(iter(e47.stored())), e47.BASE, frontier_guard=e57.GUARD)


def test_continuation_positions_and_pilot_archive():
    chosen, *_ = e57.seeds()
    rest = chosen[e57.PILOT:]
    assert (len(rest), rest[0], rest[-1]) == (76, 53709, 58315)
    assert e57.sha(e57.PILOT_ARCHIVE) == e57.PILOT_SHA
