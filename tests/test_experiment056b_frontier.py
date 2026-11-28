import numpy as np
import pytest

from block_stack_ai import experiment036 as e36, experiment047 as e47
from block_stack_ai import experiment056b_frontier as frontier, native


@pytest.mark.integration
@pytest.mark.native
def test_native_frontier_with_unchanged_values_replays_v36():
    """The existing batch evaluator independently reconstructs the shallow native prior."""
    stored = e47.stored()
    seed = next(iter(stored))
    early = e36._bytes(e47.network_paths(e47.BASE)["early"])
    calls = []
    errors = []

    @native.FrontierValues
    def native_prior(rows, count, values):
        try:
            board = np.ctypeslib.as_array(rows, (count * frontier.STRIDE,)).reshape(count, -1)
            assert 0 < count <= frontier.CAPACITY
            assert ((board[:, native.WIDTH] >= 0) & (board[:, native.WIDTH] < 230)).all()
            dump = np.zeros((count, native.DUMP_STRIDE), dtype=np.int32)
            dump[:, :native.WIDTH + 1] = board[:, :native.WIDTH + 1]
            dump[:, native.WIDTH + 2:native.WIDTH + 4] = board[:, -2:]
            np.ctypeslib.as_array(values, (count,))[:] = native.net_values(
                early, dump.tobytes(), line_cap=430, start_level=18)
            calls.append(count)
            return 0
        except Exception as exc:
            errors.append(exc)
            return -1

    try:
        got = frontier.play_checked(seed, native_prior)
    except native.NativeError:
        if errors:
            raise errors[0]
        raise
    assert max(calls) > 64
    assert got["inputs"] == stored[seed]["inputs"]
    assert got["result"]["final_state_hash"] == stored[seed]["result"]["final_state_hash"]
