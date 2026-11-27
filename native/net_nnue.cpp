#include "net_nnue.hpp"

#include <cmath>
#include <cstring>
#include <span>

#if (defined(__x86_64__) || defined(__i386__)) && (defined(__GNUC__) || defined(__clang__))
#include <immintrin.h>
#define FALLGORITHM_NNUE_VNNI
#define NNUE_TARGET __attribute__((target("avx512f,avx512bw,avx512vnni")))
#endif

namespace fallgorithm {
namespace {

template<class Array>
bool read_array(std::span<const unsigned char>& bytes, Array& array) {
    if (bytes.size() < sizeof(array)) {
        return false;
    }
    std::memcpy(array.data(), bytes.data(), sizeof(array));
    bytes = bytes.subspan(sizeof(array));
    return true;
}

template<class Array>
bool finite(const Array& array) {
    return std::all_of(array.begin(), array.end(), [](float value) {
        return std::isfinite(value);
    });
}

template<class Array>
bool valid_bias(const Array& array) {
    return std::all_of(array.begin(), array.end(), [](int value) {
        return value >= -1'000'000 && value <= 1'000'000;
    });
}

int divide127(int n) {
    return n >= 0 ? (n + 63) / 127 : -((-n + 63) / 127);
}

float value_readout(const NnueNetwork& net, const std::uint8_t* hidden, int lines) {
    alignas(64) float input[nnue_head];
    for (int i = 0; i < nnue_head; ++i) {
        input[i] = hidden[i] * (1.0f / 127.0f);
    }
    auto logits = net.b4;
    for (int j = 0; j < nnue_head; ++j) {
        for (int i = 0; i < nnue_bins; ++i) {
            logits[i] += net.w4[j * nnue_bins + i] * input[j];
        }
    }
    const float max_logit = *std::max_element(logits.begin(), logits.end());
    float weight = 0.0f;
    float moment = 0.0f;
    for (int i = 0; i < nnue_bins; ++i) {
        const float prob = std::exp(logits[i] - max_logit);
        const float centre = -30.0f + (i + 0.5f) * (45.0f / nnue_bins);
        weight += prob;
        moment += prob * centre;
    }
    return net.baseline[std::min(lines, nnue_cap)] + moment / weight;
}

template<int Inputs>
void dense_scalar(const std::uint8_t* input, const std::int8_t* weights,
                  const std::int32_t* bias, std::uint8_t* output) {
    int sums[nnue_head];
    std::copy_n(bias, nnue_head, sums);
    for (int i = 0; i < Inputs; i += 4) {
        for (int j = 0; j < nnue_head; ++j) {
            const auto* w = weights + i * nnue_head + 4 * j;
            for (int k = 0; k < 4; ++k) {
                sums[j] += input[i + k] * w[k];
            }
        }
    }
    for (int j = 0; j < nnue_head; ++j) {
        output[j] = static_cast<std::uint8_t>(std::clamp((sums[j] + 32) / 64, 0, 127));
    }
}

float forward_scalar(const NnueNetwork& net, const Columns& columns, int lines, int drought, int last) {
    const auto features = nnue_features(columns, net.ceiling, lines);
    int sparse[nnue_hidden]{};
    for (int index = 0; index < features.size; ++index) {
        const auto& row = net.w1[features.indices[index]];
        for (int j = 0; j < nnue_hidden; ++j) {
            sparse[j] += row[j];
        }
    }
    const auto& stage = net.stage_sums[std::min(lines, nnue_cap)];
    const auto& dry = net.drought_sums[nnue_drought_index(drought)];
    const auto& piece = net.last_weights[last + 1];
    std::uint8_t a1[nnue_hidden], a2[nnue_head], a3[nnue_head];
    for (int j = 0; j < nnue_hidden; ++j) {
        const int acc = sparse[j] + net.b1[j] + piece[j] + divide127(stage[j] + dry[j]);
        a1[j] = static_cast<std::uint8_t>((std::clamp(acc, 0, 64) * 127 + 32) / 64);
    }
    dense_scalar<nnue_hidden>(a1, net.w2.data(), net.b2.data(), a2);
    dense_scalar<nnue_head>(a2, net.w3.data(), net.b3.data(), a3);
    return value_readout(net, a3, lines);
}

#ifdef FALLGORITHM_NNUE_VNNI
NNUE_TARGET inline void store_activation(std::uint8_t* out, __m512i sums) {
    const auto rounded = _mm512_srai_epi32(_mm512_add_epi32(sums, _mm512_set1_epi32(32)), 6);
    const auto clipped = _mm512_max_epi32(_mm512_setzero_si512(),
                         _mm512_min_epi32(_mm512_set1_epi32(127), rounded));
    _mm_storeu_si128(reinterpret_cast<__m128i*>(out), _mm512_cvtusepi32_epi8(clipped));
}

template<int Inputs>
NNUE_TARGET void dense_vnni(const std::uint8_t* input, const std::int8_t* weights,
                            const std::int32_t* bias, std::uint8_t* output) {
    auto a = _mm512_loadu_si512(bias);
    auto b = _mm512_loadu_si512(bias + 16);
    auto c = _mm512_loadu_si512(bias + 32);
    auto d = _mm512_loadu_si512(bias + 48);
    for (int i = 0; i < Inputs; i += 4, weights += 256) {
        int group;
        std::memcpy(&group, input + i, sizeof(group));
        const auto x = _mm512_set1_epi32(group);
        a = _mm512_dpbusd_epi32(a, x, _mm512_loadu_si512(weights));
        b = _mm512_dpbusd_epi32(b, x, _mm512_loadu_si512(weights + 64));
        c = _mm512_dpbusd_epi32(c, x, _mm512_loadu_si512(weights + 128));
        d = _mm512_dpbusd_epi32(d, x, _mm512_loadu_si512(weights + 192));
    }
    store_activation(output, a);
    store_activation(output + 16, b);
    store_activation(output + 32, c);
    store_activation(output + 48, d);
}

NNUE_TARGET float forward_vnni(const NnueNetwork& net, const Columns& columns,
                               int lines, int drought, int last) {
    const auto features = nnue_features(columns, net.ceiling, lines);
    __m512i sparse[nnue_hidden / 32]{};
    for (int index = 0; index < features.size; ++index) {
        const auto& row = net.w1[features.indices[index]];
#pragma GCC unroll 16
        for (int j = 0; j < nnue_hidden / 32; ++j) {
            // At most 249 terms of magnitude 127 fit in each int16 lane.
            sparse[j] = _mm512_add_epi16(sparse[j], _mm512_loadu_si512(row.data() + 32 * j));
        }
    }
    alignas(64) std::int16_t accum[nnue_hidden];
    for (int j = 0; j < nnue_hidden / 32; ++j) {
        _mm512_store_si512(accum + 32 * j, sparse[j]);
    }
    const auto& stage = net.stage_sums[std::min(lines, nnue_cap)];
    const auto& dry = net.drought_sums[nnue_drought_index(drought)];
    const auto& piece = net.last_weights[last + 1];
    std::uint8_t a1[nnue_hidden], a2[nnue_head], a3[nnue_head];
    for (int j = 0; j < nnue_hidden; j += 16) {
        const auto s = _mm512_cvtepi16_epi32(_mm256_load_si256(reinterpret_cast<const __m256i*>(accum + j)));
        const auto p = _mm512_cvtepi16_epi32(_mm256_loadu_si256(reinterpret_cast<const __m256i*>(piece.data() + j)));
        const auto raw = _mm512_add_epi32(_mm512_loadu_si512(stage.data() + j),
                                         _mm512_loadu_si512(dry.data() + j));
        // The quotient's closest possible distance to a tie is 1/254, so
        // float32 rounding is exact here with the bounded context sums.
        const auto context = _mm512_cvt_roundps_epi32(
            _mm512_mul_ps(_mm512_cvtepi32_ps(raw), _mm512_set1_ps(1.0f / 127.0f)),
            _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC);
        const auto z = _mm512_add_epi32(_mm512_add_epi32(s, p),
                         _mm512_add_epi32(context, _mm512_loadu_si512(net.b1.data() + j)));
        const auto clamped = _mm512_max_epi32(_mm512_setzero_si512(),
                                              _mm512_min_epi32(_mm512_set1_epi32(64), z));
        store_activation(a1 + j, _mm512_sub_epi32(_mm512_slli_epi32(clamped, 7), clamped));
    }
    dense_vnni<nnue_hidden>(a1, net.w2.data(), net.b2.data(), a2);
    dense_vnni<nnue_head>(a2, net.w3.data(), net.b3.data(), a3);
    return value_readout(net, a3, lines);
}
#endif

}  // namespace

bool NnueNetwork::load(const unsigned char* data, std::size_t size) {
    // The format is little endian, with fixed NNUE-V1 dimensions.
    std::span<const unsigned char> bytes(data, size);
    std::array<std::uint32_t, 1> magic;
    std::array<std::array<std::int8_t, nnue_hidden>, nnue_sparse + nnue_context> first;
    if (std::endian::native != std::endian::little ||
        !read_array(bytes, magic) || magic[0] != nnue_magic ||
        !read_array(bytes, ceiling) || !read_array(bytes, stage) ||
        !read_array(bytes, baseline) || !read_array(bytes, first) ||
        !read_array(bytes, b1) || !read_array(bytes, w2) || !read_array(bytes, b2) ||
        !read_array(bytes, w3) || !read_array(bytes, b3) || !read_array(bytes, w4) ||
        !read_array(bytes, b4) || !bytes.empty() || !valid_bias(b1) ||
        !valid_bias(b2) || !valid_bias(b3) || !finite(baseline) || !finite(w4) || !finite(b4)) {
        return false;
    }

    w1.resize(nnue_sparse);
    for (int i = 0; i < nnue_sparse; ++i) {
        for (int j = 0; j < nnue_hidden; ++j) {
            // -128 is outside the weight grid and invalidates the SIMD bound.
            if (first[i][j] == -128) {
                return false;
            }
            w1[i][j] = first[i][j];
        }
    }
    stage_sums.resize(stage.size());
    for (std::size_t line = 0; line < stage.size(); ++line) {
        for (int j = 0; j < nnue_hidden; ++j) {
            int sum = 0;
            for (int k = 0; k < 13; ++k) {
                sum += stage[line][k] * first[nnue_sparse + k][j];
            }
            stage_sums[line][j] = sum;
        }
    }
    drought_sums.resize(65);
    for (int dry = 0; dry <= 64; ++dry) {
        for (int j = 0; j < nnue_hidden; ++j) {
            drought_sums[dry][j] = nnue_drought_byte(dry) * first[nnue_sparse + 13][j]
                + (dry >= 12 ? 127 : 0) * first[nnue_sparse + 14][j];
        }
    }
    last_weights[0].fill(0);
    for (int p = 0; p < piece_types; ++p) {
        std::copy(first[nnue_sparse + 15 + p].begin(), first[nnue_sparse + 15 + p].end(),
                  last_weights[p + 1].begin());
    }
    return true;
}

bool nnue_has_vnni() {
#ifdef FALLGORITHM_NNUE_VNNI
    return __builtin_cpu_supports("avx512f") && __builtin_cpu_supports("avx512bw")
        && __builtin_cpu_supports("avx512vnni");
#else
    return false;
#endif
}

NnueForward nnue_forward(bool force_scalar) {
#ifdef FALLGORITHM_NNUE_VNNI
    if (!force_scalar && nnue_has_vnni()) {
        return forward_vnni;
    }
#else
    (void)force_scalar;
#endif
    return forward_scalar;
}

}  // namespace fallgorithm
