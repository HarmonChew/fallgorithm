// Experiment 058: the record agents with the clock running.
//
// The benchmark stops the game while the agent searches; only the information it may use
// is limited (no preview until the reaction frame). Here the game keeps running: each
// search costs the frames its measured CPU time takes at NES speed, on one core, and the
// agent searches one problem at a time.
//
// The agent is block-stack-arena's LiveAgent (wasm/ai.cpp, itself native/agent.hpp's
// BasicAgent without exploration, playing NetSearcher with the record searches). With
// --clock paused it is that agent unchanged, which must replay the stored record games.
// With --clock running:
//
// * Commit (preview unknown): may start once the previous piece's plan is final, so it
//   normally runs while the previous piece is still falling. If it is ready by the spawn,
//   it applies at the spawn as in the benchmark. If not, the piece gets no input until it
//   is ready, and the plan is then made from the piece where it is by then.
// * Adjust (preview known): starts at the reaction frame (or when the commit lands, if
//   later), and its plan applies once ready; the commit plan keeps playing meanwhile.
// * If the piece locks while a search is still running, that search is dropped.
//
// A plan that is ready at frame R is searched from the state at R (the agent is taken to
// know how long its own search will take); the frames charged are those of the same search
// run at its start, which costs about the same. --reaction 0 keeps the two decisions but
// lets the adjust use the preview from the spawn: the reaction is then the thinking time.
//
// Usage: realtime NETDIR NETSET SEED INTERVAL REACTION DEPTH CLOCK SLOW
//   NETSET v36|d3v18, CLOCK paused|running, SLOW a factor on measured time (1 = native),
//   or four per level band joined by commas.
// Prints one JSON object.

#include <blocks/game.hpp>

#include "netsearch.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

using namespace fallgorithm;

namespace {

constexpr double fps = 60.0988;
constexpr int line_cap = 430;
constexpr int frame_cap = 150'000;

double cpu_ms() {
    timespec t{};
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

Columns visible_columns(const blocks::State& state) {
    Columns columns{};
    for (int row = 0; row < height; ++row) {
        for (int column = 0; column < width; ++column) {
            if (state.board[row * width + column]) {
                columns[column] |= 1u << (row + hidden_rows);
            }
        }
    }
    return columns;
}

int band(int level) { return level < 19 ? 0 : level < 29 ? 1 : level < 39 ? 2 : 3; }

struct Stats {
    // per band (18, 19-28, 29-38, 39+)
    double ms[4] = {}, ms_max[4] = {};
    long long searches[4] = {}, pieces[4] = {}, late_commits[4] = {}, idle_frames[4] = {};
    long long adjusts[4] = {}, adjusts_dropped[4] = {}, reaction_frames[4] = {};
    std::vector<double> all_ms;
};

class Agent {
public:
    Agent(const NetSearcher& searcher, int interval, int reaction, bool running,
          const double* slow, Stats& stats)
        : searcher_(searcher), interval_(interval), reaction_(reaction), running_(running),
          stats_(stats) {
        std::copy(slow, slow + 4, slow_);
    }

    bool act(const blocks::Game& game, long long now, std::uint8_t& mask) {
        const blocks::State& state = game.state();
        mask = 0;
        if (state.phase != blocks::Phase::Active || game.terminal()) {
            if (pending_ != none) {  // the piece locked first: the search is dropped
                if (pending_ == adjust) stats_.adjusts_dropped[band_] += 1;
                pending_ = none;
                busy_until_ = now;
            }
            return true;
        }
        const bool current_is_i = state.current == blocks::Piece::I;
        const bool preview_is_i = state.next == blocks::Piece::I;
        if (static_cast<long long>(state.piece_count) != piece_count_) {
            piece_count_ = state.piece_count;
            frame_ = 0;
            shift_wait_ = rotate_wait_ = 0;
            have_target_ = false;
            masks_.clear();
            base_ = 0;
            drought_before_ = drought_;
            spawn_ = now;
            band_ = band(state.level);
            stats_.pieces[band_] += 1;
            adjusted_ = false;
            if (!running_) {
                if (reaction_ == 0) {
                    drought_ = current_is_i || preview_is_i ? 0 : drought_before_ + 1;
                    if (!decide(game, true, true)) return false;
                } else {
                    drought_ = current_is_i ? 0 : drought_before_ + 1;
                    if (!decide(game, false, true)) return false;
                }
            } else {
                drought_ = current_is_i ? 0 : drought_before_ + 1;
                double ms = 0;
                if (!timed(game, false, ms)) return false;
                const long long ready = std::max(busy_until_, 0LL) + frames(ms);
                if (ready <= now) {  // searched while the last piece fell
                    apply_choice();
                    busy_until_ = ready;
                } else {
                    stats_.late_commits[band_] += 1;
                    pending_ = commit;
                    ready_ = ready;
                }
            }
        }
        if (running_) {
            if (pending_ != none && now >= ready_) {
                const bool preview = pending_ == adjust;
                if (preview) {
                    drought_ = current_is_i || preview_is_i ? 0 : drought_before_ + 1;
                    stats_.adjusts[band_] += 1;
                    stats_.reaction_frames[band_] += now - spawn_;
                    adjusted_ = true;
                }
                if (!decide(game, preview, false)) return false;
                pending_ = none;
                busy_until_ = now;
            }
            if (pending_ == none && !adjusted_ && frame_ >= reaction_) {
                // the preview is seen and the commit has landed: start the adjust
                const int saved = drought_;
                drought_ = current_is_i || preview_is_i ? 0 : drought_before_ + 1;
                double ms = 0;
                if (!timed(game, true, ms)) return false;
                drought_ = saved;
                pending_ = adjust;
                ready_ = now + frames(ms);
                adjusted_ = true;  // started; counted when applied
                if (ready_ <= now) {  // cannot happen: frames() >= 1
                    pending_ = none;
                }
            }
            if (pending_ == commit) stats_.idle_frames[band_] += 1;
        } else if (reaction_ > 0 && frame_ == reaction_) {
            drought_ = current_is_i || preview_is_i ? 0 : drought_before_ + 1;
            stats_.adjusts[band_] += 1;
            stats_.reaction_frames[band_] += reaction_;
            if (!decide(game, true, true)) return false;
        }
        const int index = frame_ - base_;
        mask = index >= 0 && index < static_cast<int>(masks_.size()) ? masks_[index] : 0;
        shift_wait_ = mask & (press_left | press_right) ? interval_ - 1 : std::max(0, shift_wait_ - 1);
        rotate_wait_ = mask & (press_cw | press_ccw) ? interval_ - 1 : std::max(0, rotate_wait_ - 1);
        frame_ += 1;
        return true;
    }

    int switches = 0;

private:
    enum Pending { none, commit, adjust };

    long long frames(double ms) const {
        return std::max(1LL, static_cast<long long>(std::ceil(ms * slow_[band_] * fps / 1000.0)));
    }

    Position position(const blocks::Game& game, bool preview_known) const {
        const blocks::State& state = game.state();
        return Position{visible_columns(state),
                        static_cast<int>(state.current),
                        preview_known ? static_cast<int>(state.next) : -1,
                        Flight{state.orientation, state.x, state.y, state.gravity_counter,
                               state.first_delay_remaining, shift_wait_, rotate_wait_},
                        drought_,
                        state.level,
                        state.lines,
                        game.config().start_level,
                        game.config().ruleset == blocks::RulesetId::ClassicNtscDoubleKillscreen,
                        interval_};
    }

    // Searches and records the CPU time; the result is kept in choice_ but not applied.
    bool timed(const blocks::Game& game, bool preview_known, double& ms) {
        const double start = cpu_ms();
        const bool ok = searcher_.search(position(game, preview_known), choice_);
        ms = cpu_ms() - start;
        stats_.ms[band_] += ms;
        stats_.ms_max[band_] = std::max(stats_.ms_max[band_], ms);
        stats_.searches[band_] += 1;
        stats_.all_ms.push_back(ms);
        return ok;
    }

    bool decide(const blocks::Game& game, bool preview_known, bool time_it) {
        if (time_it) {
            double ms = 0;
            if (!timed(game, preview_known, ms)) return false;
        } else if (!searcher_.search(position(game, preview_known), choice_)) {
            return false;
        }
        apply_choice();
        return true;
    }

    void apply_choice() {
        if (have_target_ && (!choice_.found || choice_.orientation != target_orientation_ ||
                             choice_.x != target_x_)) {
            switches += 1;
        }
        have_target_ = choice_.found;
        target_orientation_ = choice_.orientation;
        target_x_ = choice_.x;
        masks_ = choice_.found ? choice_.masks : std::vector<std::uint8_t>{};
        base_ = frame_;
    }

    NetSearcher searcher_;
    Choice choice_;
    int interval_, reaction_;
    bool running_;
    double slow_[4];  // per band (18, 19-28, 29-38, 39+)
    Stats& stats_;
    long long piece_count_ = -1;
    int frame_ = 0, base_ = 0, shift_wait_ = 0, rotate_wait_ = 0;
    int drought_ = 0, drought_before_ = 0;
    bool have_target_ = false, adjusted_ = false;
    int target_orientation_ = 0, target_x_ = 0;
    std::vector<std::uint8_t> masks_;
    Pending pending_ = none;
    long long ready_ = 0, busy_until_ = 0, spawn_ = 0;
    int band_ = 0;
};

bool load(ValueNetwork& net, const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(in)),
                                     std::istreambuf_iterator<char>());
    return !bytes.empty() && net.load(bytes.data(), bytes.size());
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 9) {
        std::fprintf(stderr, "usage: realtime NETDIR NETSET SEED INTERVAL REACTION DEPTH CLOCK SLOW\n");
        return 2;
    }
    const std::string dir = argv[1], netset = argv[2], clock = argv[7];
    const int seed = std::atoi(argv[3]), interval = std::atoi(argv[4]),
              reaction = std::atoi(argv[5]), depth = std::atoi(argv[6]);
    // SLOW: one factor, or four (per band 18, 19-28, 29-38, 39+) joined by commas
    // (Experiment 059).
    double slow[4];
    {
        const std::string text = argv[8];
        int count = std::sscanf(text.c_str(), "%lf,%lf,%lf,%lf", &slow[0], &slow[1], &slow[2], &slow[3]);
        if (count == 1) slow[1] = slow[2] = slow[3] = slow[0];
        else if (count != 4) {
            std::fprintf(stderr, "SLOW must be one number or four joined by commas\n");
            return 2;
        }
    }
    const bool v36 = netset == "v36";
    ValueNetwork early, mid, late;
    if (!load(early, dir + (v36 ? "/v36-early.bin" : "/d3v18-early.bin")) ||
        !load(mid, dir + (v36 ? "/v36-mid.bin" : "/d3v18-mid.bin")) ||
        !load(late, dir + "/late.bin")) {
        std::fprintf(stderr, "could not load the networks from %s\n", dir.c_str());
        return 1;
    }
    // wasm/ai.cpp's make_searcher at the record depth.
    NetSearcher searcher(&early, line_cap);
    if (depth >= 2) {
        searcher.set_deep(18, 8, 28);
        searcher.set_deep2(18, 4);
    }
    if (depth >= 3) searcher.set_deep3(29, 1000, 2, 2, 2);
    searcher.set_late_net(&late, 320);
    searcher.set_mid_net(&mid, 230);

    blocks::Config config;
    config.ruleset = blocks::RulesetId::ClassicNtscDoubleKillscreen;
    config.mode = blocks::Mode::Endless;
    config.start_level = 18;
    config.seed = static_cast<std::uint16_t>(seed);
    blocks::Game game(config);
    Stats stats;
    Agent agent(searcher, interval, reaction, clock == "running", slow, stats);
    long long frames = 0;
    std::uint64_t hash = 1469598103934665603ULL;
    const char* reason = "game_over";
    const double started = cpu_ms();
    while (true) {
        const blocks::State& state = game.state();
        if (game.terminal()) break;
        if (state.lines >= line_cap) { reason = "line_cap_reached"; break; }
        if (frames >= frame_cap) { reason = "frame_limit"; break; }
        std::uint8_t mask = 0;
        if (!agent.act(game, frames, mask)) {
            std::fprintf(stderr, "search failed\n");
            return 1;
        }
        game.tick(mask);
        hash = (hash ^ mask) * 1099511628211ULL;
        frames += 1;
    }
    const blocks::State& state = game.state();
    std::vector<double> sorted = stats.all_ms;
    std::sort(sorted.begin(), sorted.end());
    auto pct = [&](double p) {
        return sorted.empty() ? 0.0 : sorted[std::min(sorted.size() - 1, static_cast<std::size_t>(p * sorted.size()))];
    };
    std::printf("{\"seed\": %d, \"netset\": \"%s\", \"interval\": %d, \"reaction\": %d, \"depth\": %d, "
                "\"clock\": \"%s\", \"slow\": \"%s\", \"score\": %llu, \"lines\": %d, \"level\": %d, "
                "\"reason\": \"%s\", \"frames\": %lld, \"inputs_fnv\": \"%016llx\", \"switches\": %d, "
                "\"cpu_seconds\": %.1f, \"ms_p50\": %.1f, \"ms_p90\": %.1f, \"ms_p99\": %.1f, \"bands\": {",
                seed, netset.c_str(), interval, reaction, depth, clock.c_str(), argv[8],
                static_cast<unsigned long long>(state.score), state.lines, state.level, reason,
                frames, static_cast<unsigned long long>(hash), agent.switches,
                (cpu_ms() - started) / 1e3, pct(0.5), pct(0.9), pct(0.99));
    const char* names[4] = {"18", "19-28", "29-38", "39+"};
    for (int b = 0; b < 4; ++b) {
        std::printf("%s\"%s\": {\"pieces\": %lld, \"searches\": %lld, \"ms_mean\": %.2f, \"ms_max\": %.1f, "
                    "\"late_commits\": %lld, \"idle_frames\": %lld, \"adjusts\": %lld, "
                    "\"adjusts_dropped\": %lld, \"reaction_frames_mean\": %.2f}",
                    b ? ", " : "", names[b], stats.pieces[b], stats.searches[b],
                    stats.searches[b] ? stats.ms[b] / stats.searches[b] : 0.0, stats.ms_max[b],
                    stats.late_commits[b], stats.idle_frames[b], stats.adjusts[b],
                    stats.adjusts_dropped[b],
                    stats.adjusts[b] ? static_cast<double>(stats.reaction_frames[b]) / stats.adjusts[b] : 0.0);
    }
    std::printf("}}\n");
    return 0;
}
