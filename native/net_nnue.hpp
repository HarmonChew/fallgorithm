#pragma once

#include <vector>

#include "nnue_features.hpp"

namespace fallgorithm {

constexpr std::uint32_t nnue_magic = 0x45554e4e;
constexpr int nnue_hidden = 512;
constexpr int nnue_head = 64;
constexpr int nnue_bins = 51;

struct NnueNetwork {
    using SparseWeights = std::array<std::int16_t, nnue_hidden>;
    using ContextSums = std::array<std::int32_t, nnue_hidden>;

    NnueCeilings ceiling;
    NnueStage stage;
    std::array<float, nnue_cap + 1> baseline;
    std::vector<SparseWeights> w1;
    ContextSums b1;
    std::vector<ContextSums> stage_sums, drought_sums;
    std::array<SparseWeights, piece_types + 1> last_weights;

    // Both backends use the same packing: for every four input bytes, four
    // consecutive groups of sixteen output neurons, each with four weights.
    std::array<std::int8_t, nnue_hidden * nnue_head> w2;
    std::array<std::int8_t, nnue_head * nnue_head> w3;
    std::array<std::int32_t, nnue_head> b2, b3;
    std::array<float, nnue_bins * nnue_head> w4;
    std::array<float, nnue_bins> b4;

    bool load(const unsigned char* bytes, std::size_t size);
};

bool nnue_has_vnni();
using NnueForward = float (*)(const NnueNetwork&, const Columns&, int, int, int);
NnueForward nnue_forward(bool force_scalar);

}  // namespace fallgorithm
