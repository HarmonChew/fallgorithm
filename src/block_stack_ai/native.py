"""Native game and training interfaces for both Fallgorithm agents."""
from __future__ import annotations

import ctypes as C
from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = PROJECT_ROOT / ".build" / "native"
STOP_REASONS = ("game_over", "challenge_complete", "line_cap", "frame_limit")
WIDTH, BOARD_FEATURES = 10, 18
DUMP_STRIDE = WIDTH + 4 + BOARD_FEATURES
DUMP_CAPACITY = 2000 * DUMP_STRIDE


@dataclass(frozen=True)
class Limits:
    tap_hz: int
    reaction_ms: int = 300

    def __post_init__(self):
        if self.tap_hz not in (20, 30) or self.reaction_ms != 300:
            raise ValueError("expected 20 or 30 Hz and a 300 ms reaction")

    @property
    def tap_interval(self):
        return 60 // self.tap_hz

    @property
    def reaction_frames(self):
        return 18


class NativeError(RuntimeError):
    pass


def library_path() -> Path:
    override = os.environ.get("FALLGORITHM_NATIVE_LIB")
    if override:
        path = Path(override).expanduser().resolve()
        if not path.is_file():
            raise NativeError(f"FALLGORITHM_NATIVE_LIB points to a missing file: {path}")
        return path
    names = (
        ("fallgorithm_native.dll", "libfallgorithm_native.dll") if sys.platform == "win32" else
        ("libfallgorithm_native.dylib",) if sys.platform == "darwin" else
        ("libfallgorithm_native.so",)
    )
    for directory in (BUILD_DIR, BUILD_DIR / "Release"):
        for name in names:
            if (directory / name).is_file():
                return (directory / name).resolve()
    raise NativeError(f"Native library not found in {BUILD_DIR}. Run "
                      "`python3 scripts/build_native.py`.")


SOURCE_DIR = PROJECT_ROOT / "native"


def _engine_sources() -> set[Path]:
    """The engine core the library was built from (its ``BLOCK_STACK_ROOT``), if known."""
    cache = BUILD_DIR / "CMakeCache.txt"
    if not cache.is_file():
        return set()
    for line in cache.read_text(encoding="utf-8").splitlines():
        if line.startswith("BLOCK_STACK_ROOT:"):
            core = Path(line.partition("=")[2]) / "core"
            return {path for pattern in ("src/*.cpp", "include/blocks/*")
                    for path in core.glob(pattern)}
    return set()


def _build_sources() -> set[Path]:
    """``native/CMakeLists.txt``, the ``.cpp`` files, every ``native/`` header they include, and
    the engine core it links."""
    found = {SOURCE_DIR / "CMakeLists.txt"} | _engine_sources()
    pending = sorted(SOURCE_DIR.glob("*.cpp"))
    while pending:
        source = pending.pop()
        if source in found or not source.is_file():
            continue
        found.add(source)
        for line in source.read_text(encoding="utf-8").splitlines():
            if line.startswith('#include "'):
                pending.append(SOURCE_DIR / line.split('"')[1])
    return found


def _check_fresh(path: Path) -> None:
    """Refuse a library built before the latest edit to a source it is built from.

    Otherwise a C++ edit without a rebuild would be tested as the old code.
    """
    built = path.stat().st_mtime
    newer = [source.name for source in _build_sources() if source.stat().st_mtime > built]
    if newer:
        raise NativeError(f"{path} is older than native/{', native/'.join(sorted(newer))}. "
                          "Rebuild with `python3 scripts/build_native.py`.")


@lru_cache(maxsize=None)
def load() -> Any:
    """The loaded library, with its signatures declared and its layout checked."""
    path = library_path()
    if not os.environ.get("FALLGORITHM_NATIVE_LIB"):
        _check_fresh(path)
    try:
        lib = C.CDLL(str(path))
    except OSError as error:
        raise NativeError(f"Could not load {path}: {error}") from error
    lib.fn_abi_version.restype = C.c_int
    if lib.fn_abi_version() != 100 or lib.fn_dump_stride() != DUMP_STRIDE:
        raise NativeError("Incompatible library. Run python3 scripts/build_native.py")
    lib.fn_backup_values.argtypes = [C.c_char_p, C.c_int, C.POINTER(C.c_int32), C.c_int,
                                     C.c_int, C.c_int, C.c_int, C.c_int,
                                     C.POINTER(C.c_double), C.POINTER(C.c_int32)]
    lib.fn_backup_values.restype = C.c_int
    lib.fn_backup2_values.argtypes = [C.c_char_p, C.c_int, C.c_int, C.POINTER(C.c_int32),
                                      C.c_int, C.c_int, C.c_int, C.c_int, C.c_int,
                                      C.POINTER(C.c_double)]
    lib.fn_backup2_values.restype = C.c_int
    integer, string = C.c_int, C.c_char_p
    lib.fn_deep3_game.argtypes = [
        string, integer, string, integer, integer, string, integer, integer,
        integer, integer, integer, integer, integer,
        string, string, integer, integer, integer, integer, integer, integer, integer,
        C.c_double, integer, integer, C.c_uint64, C.POINTER(C.c_uint8), integer,
        C.POINTER(C.c_int64), C.POINTER(C.c_int32), integer, C.POINTER(integer),
        C.POINTER(integer)]
    lib.fn_deep3_game.restype = integer
    return lib


def _played(inputs: Any, out: Any) -> dict[str, Any]:
    count, frames, reason, pieces, adjusts, switches, score, lines, level, start, end = out
    return {"inputs": bytes(inputs[:count]), "frames": frames,
            "stopping_reason": STOP_REASONS[reason], "pieces": pieces, "adjusts": adjusts,
            "switches": switches, "score": score, "lines": lines, "level": level,
            "initial_state_hash": f"{start & (1 << 64) - 1:016x}",
            "final_state_hash": f"{end & (1 << 64) - 1:016x}"}


def backup_values(net: bytes, rows: bytes, *, line_cap: int, start_level: int,
                  double_killscreen: bool, tap_interval: int,
                  children: bool = False) -> tuple[list[float], bytes | None]:
    """Each board's backup (native/netsearch.hpp NetSearcher::backup), in
    points, for boards in play_game's row layout, and with ``children`` each
    board's 7 best next boards (one per next piece) in the same layout (lines -1: none)."""
    count = len(rows) // (4 * DUMP_STRIDE)
    buffer = (C.c_int32 * max(1, count * DUMP_STRIDE)).from_buffer_copy(
        rows.ljust(4 * max(1, count * DUMP_STRIDE), b"\0"))
    out = (C.c_double * max(1, count))()
    found = (C.c_int32 * max(1, 7 * count * DUMP_STRIDE))() if children else None
    if load().fn_backup_values(net, len(net), buffer, count, line_cap, start_level,
                               int(double_killscreen), tap_interval, out, found):
        raise NativeError("fn_backup_values failed (not a network for these inputs?)")
    return list(out[:count]), (C.string_at(found, 7 * count * DUMP_STRIDE * 4)
                               if children else None)


def backup2_values(net: bytes, rows: bytes, *, k: int, line_cap: int, start_level: int,
                   double_killscreen: bool, tap_interval: int) -> list[float]:
    """Each board's backup2 (NetSearcher::backup2: two unknown pieces deep,
    the best ``k`` placements of each next piece), in points, for boards in
    play_game's row layout."""
    count = len(rows) // (4 * DUMP_STRIDE)
    buffer = (C.c_int32 * max(1, count * DUMP_STRIDE)).from_buffer_copy(
        rows.ljust(4 * max(1, count * DUMP_STRIDE), b"\0"))
    out = (C.c_double * max(1, count))()
    if load().fn_backup2_values(net, len(net), k, buffer, count, line_cap, start_level,
                                int(double_killscreen), tap_interval, out):
        raise NativeError("fn_backup2_values failed (not a network for these inputs?)")
    return list(out[:count])


def play_game(net: bytes, game: dict[str, Any], seed: int, *, late: bytes, mid: bytes,
              late_from_lines: int, mid_from_lines: int, commit_level: int, adjust_k: int,
              adjust_max_level: int, deep2_level: int, deep2_k: int, deep3: list[int],
              line_cap: int, frame_cap: int, limits: Limits, explore: float = 0.0,
              explore_from_lines: int = 0, explore_to_lines: int = 0,
              explore_seed: int = 0, dump: bool = False):
    """Play one headless game, optionally retaining board samples for training."""
    if len(deep3) != 5:
        raise ValueError("expected five third-piece search parameters")
    inputs = (C.c_uint8 * max(1, frame_cap))()
    out = (C.c_int64 * 11)()
    rows = (C.c_int32 * DUMP_CAPACITY)() if dump else None
    count = C.c_int(0)
    arguments = [
        net, len(net), late, len(late) if late is not None else 0, late_from_lines,
        mid, len(mid) if mid is not None else 0, mid_from_lines,
        commit_level, adjust_k, adjust_max_level, deep2_level, deep2_k,
        game["ruleset"].encode(), game["mode"].encode(), game["start_level"],
        game["height"], seed, line_cap, frame_cap, limits.tap_interval,
        limits.reaction_frames, explore, explore_from_lines, explore_to_lines, explore_seed,
        inputs,
        max(1, frame_cap), out, rows, DUMP_CAPACITY if dump else 0, C.byref(count)]
    status = load().fn_deep3_game(*arguments, (C.c_int * 5)(*deep3))
    if status:
        raise NativeError(f"fn_deep3_game failed with {status}")
    return _played(inputs, out), (C.string_at(rows, count.value * DUMP_STRIDE * 4)
                                  if dump else None)
