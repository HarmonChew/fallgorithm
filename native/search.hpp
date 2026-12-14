// Input state, candidate moves and piece probabilities.
#pragma once

#include <algorithm>
#include <cstdint>
#include <limits>
#include <vector>

#include "board.hpp"
#include "reach.hpp"

namespace fallgorithm {

constexpr double minus_infinity = -std::numeric_limits<double>::infinity();

// the engine's NES randomizer (block-stack core/src/rng.cpp), as odds.
// A roll of 0-7 picks from the NES order (T J Z O S L I); a 7 or a repeat of the
// previous piece rerolls once, as (roll of 0-7 + the previous piece's spawn id) % 7,
// which picks the NES order's entry (spawn id % 7) twice in eight. In 64ths:
// 8 for a piece other than the previous, plus 2 (4 for that entry) from the reroll.
constexpr int nes_order[piece_types] = {T, J, Z, O, S, L, I};
constexpr int nes_spawn_id[piece_types] = {18, 7, 14, 10, 11, 2, 8};  // in I J L O S T Z

constexpr double nes_odds(int previous, int piece) {
    const int doubled = nes_order[nes_spawn_id[previous] % piece_types];
    return ((piece != previous ? 8 : 0) + (piece == doubled ? 4 : 2)) / 64.0;
}

// next_drought
inline int next_drought(int drought, int piece) { return piece == I ? 0 : drought + 1; }

struct Position {
    Columns columns;
    int piece;
    int next_piece;  // -1: not known yet (the commit search)
    Flight flight;
    int drought, level, lines, start_level;
    bool double_killscreen;
    int interval;  // limits.Limits.tap_interval
};

struct Choice {
    bool found = false;
    int orientation = 0, x = 0, y = 0;
    std::vector<std::uint8_t> masks;
};

}  // namespace fallgorithm
