// Experiment 056a, 20 Hz / level 18 start. Columns here contain only visible
// rows, with the low bit at the top. The feature indices run bottom first.
#pragma once

#include "board.hpp"

namespace fallgorithm {

constexpr int nnue_sparse = 691;
constexpr int nnue_context = 32;
constexpr int nnue_cap = 430;

using NnueCeilings = std::array<std::array<std::int8_t, width>, 4>;
using NnueStage = std::array<std::array<std::uint8_t, nnue_context>, nnue_cap + 1>;

inline int nnue_band(int lines) {
    return (lines >= 130) + (lines >= 230) + (lines >= 330);
}

struct NnueFeatures {
    // A row activates at most ten features, including its cells and fill count.
    std::array<std::uint16_t, 200 + 49> indices;
    int size = 0;

    void add(int index) { indices[size++] = static_cast<std::uint16_t>(index); }
};

inline NnueFeatures nnue_features(const Columns& columns, const NnueCeilings& ceiling, int lines) {
    NnueFeatures features;
    int heights[width];
    int filled[height]{};
    for (int c = 0; c < width; ++c) {
        auto bits = columns[c];
        heights[c] = bits ? height - std::countr_zero(bits) : 0;
        const int holes = heights[c] - std::popcount(bits);
        features.add(200 + 21 * c + heights[c]);
        features.add(541 + 5 * c + std::min(holes, 4));
        features.add(651 + 4 * c + std::clamp(heights[c] - ceiling[nnue_band(lines)][c], 0, 3));
        while (bits) {
            const int y = height - 1 - std::countr_zero(bits);
            features.add(width * y + c);
            ++filled[y];
            bits &= bits - 1;
        }
    }
    for (int c = 0; c < width - 1; ++c) {
        features.add(410 + 9 * c + 4 + std::clamp(heights[c + 1] - heights[c], -4, 4));
    }
    for (int c = 0; c < width; ++c) {
        int reserve = 0;
        for (int y = heights[c]; y < std::min(heights[c] + 4, height); ++y) {
            reserve += filled[y] == 9;
        }
        features.add(491 + 5 * c + reserve);
    }
    for (int y = 0; y < height; ++y) {
        switch (filled[y]) {
            case 9: features.add(591 + 3 * y); break;
            case 8: features.add(592 + 3 * y); break;
            case 0: features.add(593 + 3 * y); break;
        }
    }
    return features;
}

inline int nnue_drought_index(int drought) { return std::min(drought, 64); }
inline int nnue_drought_byte(int drought) { return (nnue_drought_index(drought) * 127 + 32) / 64; }

inline auto nnue_context_bytes(const NnueStage& stage, int lines, int drought, int last) {
    auto bytes = stage[std::min(lines, nnue_cap)];
    bytes[13] = static_cast<std::uint8_t>(nnue_drought_byte(drought));
    bytes[14] = drought >= 12 ? 127 : 0;
    if (last >= 0) {
        bytes[15 + last] = 127;
    }
    return bytes;
}

}  // namespace fallgorithm
