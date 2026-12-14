// C interface for game evaluation and training targets.
#include <cstdint>
#include <exception>
#include <string>
#include <vector>

#include "board.hpp"
#include "reach.hpp"
#include "search.hpp"
#include "agent.hpp"
#include "value.hpp"
#include "net.hpp"
#include "netsearch.hpp"

#if defined(_WIN32)
#define FN_API extern "C" __declspec(dllexport)
#else
#define FN_API extern "C" __attribute__((visibility("default")))
#endif

using namespace fallgorithm;

FN_API int fn_abi_version() { return 100; }


namespace {

// The engine game the Python binding would create (ruleset and mode by name).
bool make_config(const char* ruleset, const char* mode, int start_level, int height, int seed,
                 blocks::Config& config) {
    config.ruleset = blocks::ruleset_from_name(ruleset);
    const std::string mode_name(mode);
    if (mode_name == "endless") {
        config.mode = blocks::Mode::Endless;
    } else if (mode_name == "challenge") {
        config.mode = blocks::Mode::Challenge;
    } else {
        return false;
    }
    config.start_level = start_level;
    config.height = height;
    config.seed = static_cast<std::uint16_t>(seed);
    return true;
}

// Plays one game and writes fn_play_game's ``inputs`` and ``out``. Returns 0, or -3.
template <class AnyAgent>
int run_game(const blocks::Config& config, AnyAgent& agent, int line_cap, int frame_cap,
             std::uint8_t* inputs, std::int64_t* out, std::vector<BoardSample>* samples,
             std::uint64_t& final_score) {
    blocks::Game game(config);
    const std::uint64_t initial_hash = game.state_hash();
    std::vector<std::uint8_t> played;
    played.reserve(static_cast<std::size_t>(frame_cap));
    GameResult result;
    if (!play_game(game, agent, line_cap, frame_cap, played, result, samples)) {
        return -3;
    }
    for (std::size_t index = 0; index < played.size(); ++index) {
        inputs[index] = played[index];
    }
    const std::int64_t values[] = {result.inputs, static_cast<std::int64_t>(result.frames),
                                   result.reason, result.pieces, result.adjusts,
                                   result.switches, static_cast<std::int64_t>(result.score),
                                   result.lines, result.level,
                                   static_cast<std::int64_t>(initial_hash),
                                   static_cast<std::int64_t>(game.state_hash())};
    for (int index = 0; index < 11; ++index) {
        out[index] = values[index];
    }
    final_score = result.score;
    return 0;
}

}  // namespace
constexpr int dump_stride = width + 4 + board_features;

namespace {

// fn_dump_game's rows for ``samples``. Returns 0, or -2 if they do not fit.
int write_rows(const std::vector<BoardSample>& samples, std::int32_t* rows, int row_capacity,
               int* row_count) {
    if (static_cast<long long>(samples.size()) * dump_stride > row_capacity) {
        return -2;
    }
    for (std::size_t index = 0; index < samples.size(); ++index) {
        const BoardSample& sample = samples[index];
        std::int32_t* row = rows + index * dump_stride;
        for (int column = 0; column < width; ++column) {
            row[column] = static_cast<std::int32_t>(sample.columns[column] >> hidden_rows);
        }
        row[width] = sample.lines;
        row[width + 1] = static_cast<std::int32_t>(sample.score);  // ~6M at most by 430 lines
        row[width + 2] = sample.drought;
        row[width + 3] = sample.last;
        const auto f = board_feature_values(sample.columns);
        for (int k = 0; k < board_features; ++k) {
            row[width + 4 + k] = static_cast<std::int32_t>(f[k]);
        }
    }
    *row_count = static_cast<int>(samples.size());
    return 0;
}

}  // namespace

FN_API int fn_dump_stride() { return dump_stride; }
// NetSearcher::backup of ``count`` boards in fn_dump_game's row layout
// (its first 14 numbers are read), in points, into ``out``. With ``children`` (room for
// 7 * count rows), each board's 7 best next boards (one per next piece, in piece order)
// in the same layout: lines -1 for a piece with nowhere to go, the score 0, features
// filled. Returns 0, or -1 for bad arguments.
FN_API int fn_backup_values(const unsigned char* net, int net_size, const std::int32_t* rows,
                            int count, int line_cap, int start_level, int double_killscreen,
                            int interval, double* out, std::int32_t* children) {
    if (!net || net_size < 0 || !rows || count < 0 || !out || start_level < 0 ||
        start_level >= 20 || line_cap < 0 || interval < 1) {
        return -1;
    }
    try {
        ValueNetwork network;
        if (!network.load(net, static_cast<std::size_t>(net_size))) {
            return -1;
        }
        NetSearcher searcher(&network, line_cap);
        NetSearcher::Child found[piece_types];
        for (int index = 0; index < count; ++index) {
            const std::int32_t* row = rows + static_cast<std::size_t>(index) * dump_stride;
            Columns columns{};
            for (int column = 0; column < width; ++column) {
                columns[column] = static_cast<std::uint32_t>(row[column]) << hidden_rows;
            }
            if (row[width] < 0 || row[width + 2] < 0 || row[width + 3] < -1 ||
                row[width + 3] >= piece_types) {
                return -1;
            }
            out[index] = searcher.backup(columns, row[width], row[width + 2], row[width + 3],
                                         start_level, double_killscreen != 0, interval,
                                         children ? found : nullptr);
            if (!children) {
                continue;
            }
            for (int piece = 0; piece < piece_types; ++piece) {
                std::int32_t* child = children +
                    (static_cast<std::size_t>(index) * piece_types + piece) * dump_stride;
                const NetSearcher::Child& c = found[piece];
                for (int column = 0; column < width; ++column) {
                    child[column] = static_cast<std::int32_t>(c.columns[column] >> hidden_rows);
                }
                child[width] = c.lines;
                child[width + 1] = 0;
                child[width + 2] = c.drought;
                child[width + 3] = c.last;
                const auto f = board_feature_values(c.columns);
                for (int k = 0; k < board_features; ++k) {
                    child[width + 4 + k] = static_cast<std::int32_t>(f[k]);
                }
            }
        }
        return 0;
    } catch (const std::exception&) {
        return -1;
    }
}
FN_API int fn_backup2_values(const unsigned char* net, int net_size, int k,
                             const std::int32_t* rows, int count, int line_cap,
                             int start_level, int double_killscreen, int interval,
                             double* out) {
    if (!net || net_size < 0 || k < 1 || !rows || count < 0 || !out || start_level < 0 ||
        start_level >= 20 || line_cap < 0 || interval < 1) {
        return -1;
    }
    try {
        ValueNetwork network;
        if (!network.load(net, static_cast<std::size_t>(net_size))) {
            return -1;
        }
        NetSearcher searcher(&network, line_cap);
        searcher.set_deep2(0, k);
        for (int index = 0; index < count; ++index) {
            const std::int32_t* row = rows + static_cast<std::size_t>(index) * dump_stride;
            Columns columns{};
            for (int column = 0; column < width; ++column) {
                columns[column] = static_cast<std::uint32_t>(row[column]) << hidden_rows;
            }
            if (row[width] < 0 || row[width + 2] < 0 || row[width + 3] < -1 ||
                row[width + 3] >= piece_types) {
                return -1;
            }
            out[index] = searcher.backup2(columns, row[width], row[width + 2], row[width + 3],
                                          start_level, double_killscreen != 0, interval);
        }
        return 0;
    } catch (const std::exception&) {
        return -1;
    }
}
FN_API int fn_deep3_game(const unsigned char* net, int net_size,
                         const unsigned char* late, int late_size, int late_from_lines,
                         const unsigned char* mid, int mid_size, int mid_from_lines,
                         int commit_level, int adjust_k,
                         int adjust_max_level, int deep2_level, int deep2_k,
                         const char* ruleset, const char* mode,
                         int start_level, int height, int seed, int line_cap,
                         int frame_cap, int interval, int reaction, double explore,
                         int explore_from_lines, int explore_to_lines,
                         std::uint64_t explore_seed,
                         std::uint8_t* inputs, int capacity, std::int64_t* out,
                         std::int32_t* rows, int row_capacity, int* row_count,
                         const int* deep3) {
    if (!net || !late || !mid || !deep3 || !inputs || !out || !ruleset || !mode || seed < 0 || seed > 0xffff || line_cap < 0 ||
        frame_cap < 0 || capacity < frame_cap || interval < 1 || reaction < 0 ||
        start_level < 0 || start_level >= 20 || net_size < 0 || commit_level < 0 ||
        adjust_k < 0 || adjust_max_level < 0 || deep2_level < 0 || deep2_k < 0 ||
        (late && late_size < 0) || late_from_lines < 0 ||
        (mid && mid_size < 0) || mid_from_lines < 0 ||
        (rows && !row_count) || row_capacity < 0 || !(explore >= 0.0 && explore <= 1.0) ||
        explore_from_lines < 0 || explore_to_lines < 0 || deep3[0] < 0 || deep3[1] < 0 ||
        deep3[2] < 0 || deep3[3] < 0 || deep3[4] < 0 ||
        (deep3[2] > 0 && (deep3[3] < 1 || deep3[4] < 1))) {
        return -1;
    }
    try {
        blocks::Config config;
        ValueNetwork network, late_network, mid_network;
        if (!make_config(ruleset, mode, start_level, height, seed, config) ||
            !network.load(net, static_cast<std::size_t>(net_size)) ||
            (late && !late_network.load(late, static_cast<std::size_t>(late_size))) ||
            (mid && !mid_network.load(mid, static_cast<std::size_t>(mid_size)))) {
            return -1;
        }
        NetSearcher deep(&network, line_cap);
        deep.set_deep(commit_level, adjust_k, adjust_max_level);
        deep.set_deep2(deep2_level, deep2_k);
        deep.set_deep3(deep3[0], deep3[1], deep3[2], deep3[3], deep3[4]);
        if (late) {
            deep.set_late_net(&late_network, late_from_lines);
        }
        if (mid) {
            deep.set_mid_net(&mid_network, mid_from_lines);
        }
        BasicAgent<NetSearcher> agent(deep, interval, reaction);
        agent.set_explore(explore, 0, explore_seed);
        agent.set_explore_from_lines(explore_from_lines);
        agent.set_explore_to_lines(explore_to_lines);
        std::vector<BoardSample> samples;
        std::uint64_t final_score = 0;
        const int status = run_game(config, agent, line_cap, frame_cap, inputs, out,
                                    rows ? &samples : nullptr, final_score);
        if (status || !rows) {
            return status;
        }
        return write_rows(samples, rows, row_capacity, row_count);
    } catch (const std::exception&) {
        return -1;
    }
}
