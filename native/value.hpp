// Features for the value networks and native training records.
#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <vector>

#include "board.hpp"
#include "reach.hpp"
#include "search.hpp"

namespace fallgorithm {

constexpr int board_features = 18;
constexpr int clear_points[5] = {0, 40, 100, 300, 1200};  // the engine's (game.cpp)

// The 18 board features, in this order:
//  0 holes (all columns)            7 row transitions
//  1 rows holding a hole            8 column transitions
//  2 hole depth (filled cells       9 well depth (lowest of columns 0-8 minus
//    above each hole, summed)          the well's height, at least 0)
//  3 aggregate height (cols 0-8)   10 well reserve (0-4)
//  4 bumpiness (cols 0-8)          11 the well column's height
//  5 max height (all columns)      12 edge depth
//  6 max height above 10 (or 0)    13 pits: columns 0-8 at least 3 below both
//                                     neighbours (one at the edges, the well not
//                                     counted as a neighbour)
// 14-17 max height at least 10, 13, 15, 17 (1 or 0): steps, so the danger near the
// top need not grow in a straight line with the height.
inline std::array<double, board_features> board_feature_values(const Columns& columns) {
    const auto heights = column_heights(columns);
    std::array<double, board_features> f{};
    std::uint32_t hole_rows = 0;
    int holes = 0, depth = 0;
    for (std::uint32_t column : columns) {
        const std::uint32_t visible = column >> hidden_rows;
        if (!visible) {
            continue;
        }
        int above = 0;
        for (int row = std::countr_zero(visible); row < height; ++row) {
            if ((visible >> row) & 1) {
                above += 1;
            } else {
                holes += 1;
                depth += above;
                hole_rows |= 1u << row;
            }
        }
    }
    const Features field = field_features(columns);
    int lowest = height;
    for (int index = 0; index < well_column; ++index) {
        lowest = std::min(lowest, heights[index]);
    }
    int pits = 0;
    for (int index = 0; index < well_column; ++index) {
        const int left = index > 0 ? heights[index - 1] : height;
        const int right = index + 1 < well_column ? heights[index + 1] : height;
        pits += std::min(left, right) - heights[index] >= 3;
    }
    const int tallest = stack_height(columns);
    f[0] = holes;
    f[1] = std::popcount(hole_rows);
    f[2] = depth;
    f[3] = field.aggregate_height;
    f[4] = field.bumpiness;
    f[5] = tallest;
    f[6] = std::max(0, tallest - 10);
    f[7] = row_transitions(columns);
    f[8] = column_transitions(columns);
    f[9] = std::max(0, lowest - heights[well_column]);
    f[10] = well_reserve(columns);
    f[11] = heights[well_column];
    f[12] = edge_depth(columns);
    f[13] = pits;
    f[14] = tallest >= 10;
    f[15] = tallest >= 13;
    f[16] = tallest >= 15;
    f[17] = tallest >= 17;
    return f;
}

// The points a clear of ``cleared`` rows earns when it brings the lines to
// ``lines_after`` (the engine updates the level first, then scores).
inline double clear_reward(int cleared, int lines_after, int start_level) {
    return static_cast<double>(clear_points[cleared]) *
           (level_for_lines(lines_after, start_level) + 1);
}

struct BoardSample {
    Columns columns;
    int lines;
    std::uint64_t score;
    // pieces since the last I (the piece that left the board counted),
    // and that piece (-1 before the first).
    int drought = 0;
    int last = -1;
};

}  // namespace fallgorithm
