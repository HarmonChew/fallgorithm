// 053 free look (predeclared.md, 2943ce8). Appended to a scratch copy of native/c_api.cpp
// (see freelook.py's build step); the tracked native code is not changed. The scratch copy's
// netsearch.hpp also gets a value() call counter (g_value_calls_053).
//
// fn_rc053 replays one stored game input for input on blocks::Game, mirroring
// BasicAgent::act's frame count, waits and drought, and at every piece that spawns with fewer
// than ``scope_lines`` lines writes one JSON line to ``out_path``: the frame-18 poses, what each
// can still reach, U(z) under the adjust-faithful chooser F and the cheap chooser C, the
// stored game's own pose z_cur, the fidelity checks, and the one-piece-deeper evaluation D.

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <limits>
#include <cstdio>
#include <map>
#include <tuple>

namespace {

// ReachSearch::run's frame loop, stopped after ``stop`` frames: the live states then (with the
// shared y, gravity counter and first delay) and every placement that locked before.
class FrameReach {
public:
    struct State {
        int shift, rotate;
        std::uint64_t poses;
    };
    struct Lock {
        int orientation, x, y, frame;
    };
    std::vector<State> live;
    std::vector<Lock> locks;
    int y = 0, counter = 0, delay = 0;

    void run(const Columns& columns, int piece, const Flight& flight, int period, int rows,
             int interval, int stop) {
        piece_ = piece;
        count_ = orientation_counts[piece];
        locks.clear();
        fit_known_.fill(false);
        build_slices(columns);
        locked_.fill(0);
        y = flight.y;
        counter = flight.gravity_counter;
        delay = flight.first_delay;
        current_.clear();
        current_.push_back({flight.shift_wait, flight.rotate_wait,
                            std::uint64_t{1} << (stride * flight.orientation + flight.x + 1)});
        for (int frame = 0; frame < stop; ++frame) {
            if (current_.empty()) {
                break;
            }
            std::uint64_t here = fit(y);
            after_.clear();
            for (const State& state : current_) {
                const int idle_shift = state.shift ? state.shift - 1 : 0;
                const int idle_rotate = state.rotate ? state.rotate - 1 : 0;
                std::uint64_t moved[3] = {state.poses, 0, 0};
                int shifts[3] = {idle_shift, interval - 1, interval - 1};
                int moves = 1;
                if (state.shift == 0) {
                    moved[1] = (state.poses >> 1) & here;
                    moved[2] = (state.poses << 1) & here;
                    moves = 3;
                }
                for (int index = 0; index < moves; ++index) {
                    const std::uint64_t shifted = moved[index];
                    if (!shifted) {
                        continue;
                    }
                    add(shifts[index], idle_rotate, shifted);
                    if (state.rotate == 0 && count_ > 1) {
                        add(shifts[index], interval - 1, turn(shifted, 1) & here);
                        if (count_ == 4) {
                            add(shifts[index], interval - 1, turn(shifted, -1) & here);
                        }
                    }
                }
            }
            counter += 1;
            if (delay > 0) {
                delay -= 1;
            } else if (counter >= period) {
                counter = 0;
                for (int step = 0; step < rows; ++step) {
                    const std::uint64_t below = fit(y + 1);
                    here = fit(y);
                    std::size_t kept = 0;
                    for (std::size_t index = 0; index < after_.size(); ++index) {
                        State state = after_[index];
                        std::uint64_t stopped = state.poses & ~below;
                        if (stopped) {
                            stopped &= here;
                            while (stopped) {
                                const int bit = std::countr_zero(stopped);
                                stopped &= stopped - 1;
                                lock(bit, y, frame);
                            }
                            state.poses &= below;
                        }
                        if (state.poses) {
                            after_[kept++] = state;
                        }
                    }
                    after_.resize(kept);
                    y += 1;
                }
            }
            current_.swap(after_);
        }
        live = current_;
    }

private:
    std::uint64_t turn(std::uint64_t poses, int step) const {
        const int span = stride * count_;
        const std::uint64_t full = (std::uint64_t{1} << span) - 1;
        if (step == 1) {
            return ((poses << stride) | (poses >> (span - stride))) & full;
        }
        return ((poses >> stride) | (poses << (span - stride))) & full;
    }
    void add(int shift, int rotate, std::uint64_t poses) {
        if (!poses) {
            return;
        }
        for (State& state : after_) {
            if (state.shift == shift && state.rotate == rotate) {
                state.poses |= poses;
                return;
            }
        }
        after_.push_back({shift, rotate, poses});
    }
    void lock(int bit, int y_, int frame) {
        const std::uint64_t mark = std::uint64_t{1} << bit;
        if (locked_[y_] & mark) {
            return;
        }
        locked_[y_] |= mark;
        locks.push_back({bit / stride, bit % stride - 1, y_, frame});
    }
    void build_slices(const Columns& columns) {
        slices_.fill(-1);
        for (int row = 0; row < grid_rows; ++row) {
            slices_[row] = walls;
        }
        for (int column = 0; column < width; ++column) {
            std::uint32_t bits = columns[column];
            while (bits) {
                const int row = std::countr_zero(bits);
                bits &= bits - 1;
                slices_[row] |= std::int64_t{1} << (column + 4);
            }
        }
    }
    std::uint64_t fit(int y_) {
        if (!fit_known_[y_]) {
            std::uint64_t mask = 0;
            for (int orientation = 0; orientation < count_; ++orientation) {
                std::int64_t blocked = 0;
                for (const Cell& cell : shapes[piece_][orientation]) {
                    const int row = y_ + cell.dy + hidden_rows;
                    blocked |= (row < slice_rows ? slices_[row] : -1) >> (cell.dx + 3);
                }
                mask |= static_cast<std::uint64_t>(~blocked & pose_mask) << (stride * orientation);
            }
            fits_[y_] = mask;
            fit_known_[y_] = true;
        }
        return fits_[y_];
    }
    int piece_ = 0, count_ = 1;
    std::array<std::int64_t, slice_rows> slices_{};
    std::array<std::uint64_t, slice_rows> fits_{};
    std::array<bool, slice_rows> fit_known_{};
    std::array<std::uint64_t, slice_rows> locked_{};
    std::vector<State> current_, after_;
};

struct Spawn {
    Columns columns{};
    int piece = 0, next = 0, level = 0, lines = 0, drought_before = 0;
    Flight flight{};
    bool adjusted = false;
    Flight at18{};
    std::vector<int> taps;  // frames with a press
    std::uint64_t index = 0;
};

constexpr double neg_inf = -std::numeric_limits<double>::infinity();

struct PairRow {
    double total, first, second;
    Columns columns;
    int lines;
};

class Analysis {
public:
    Analysis(NetSearcher& s, int start, bool dks, int interval, int reaction, int adjust_k,
             int deep2_k)
        : s_(s), start_(start), dks_(dks), interval_(interval), reaction_(reaction),
          k_(adjust_k), k2_(deep2_k) {}

    // One decision; ``observed`` is the next spawn's visible board (null if the game ended).
    void run(const Spawn& sp, const Columns* observed, std::FILE* out, int game_seed) {
        sp_ = &sp;
        const int level = sp.level;
        const int period = gravity_period(level), rows = gravity_rows(level, dks_);
        auto t0 = std::chrono::steady_clock::now();
        std::uint64_t calls0 = g_value_calls_053;
        int reach_runs = 0;
        // every placement from the spawn
        all_.run(sp.columns, sp.piece, sp.flight, period, rows, interval_, false);
        reach_runs++;
        const int n = static_cast<int>(all_.placements.size());
        index_.clear();
        for (int a = 0; a < n; ++a) {
            const Reach& r = all_.placements[a];
            index_[std::make_tuple(r.orientation, r.x, r.y)] = a;
        }
        // poses at the reaction frame
        fr_.run(sp.columns, sp.piece, sp.flight, period, rows, interval_, reaction_);
        reach_runs++;
        struct Pose {
            bool lock;
            int o, x, y, shift, rotate;
            std::vector<int> reach;  // indices into all_, in reach order
        };
        std::vector<Pose> poses;
        bool unmapped = false;
        for (const auto& l : fr_.locks) {
            auto it = index_.find(std::make_tuple(l.orientation, l.x, l.y));
            if (it == index_.end()) {
                unmapped = true;
                continue;
            }
            poses.push_back({true, l.orientation, l.x, l.y, 0, 0, {it->second}});
        }
        for (const auto& st : fr_.live) {
            std::uint64_t bits = st.poses;
            while (bits) {
                const int bit = std::countr_zero(bits);
                bits &= bits - 1;
                Pose z{false, bit / stride, bit % stride - 1, fr_.y, st.shift, st.rotate, {}};
                const Flight f{z.o, z.x, fr_.y, fr_.counter, fr_.delay, z.shift, z.rotate};
                ply_.run(sp.columns, sp.piece, f, period, rows, interval_, false);
                reach_runs++;
                for (const Reach& r : ply_.placements) {
                    auto it = index_.find(std::make_tuple(r.orientation, r.x, r.y));
                    if (it == index_.end()) {
                        unmapped = true;
                        continue;
                    }
                    z.reach.push_back(it->second);
                }
                poses.push_back(std::move(z));
            }
        }
        // the stored game's pose
        int cur = -1;
        if (sp.adjusted) {
            const Flight& f = sp.at18;
            for (std::size_t i = 0; i < poses.size(); ++i) {
                const Pose& z = poses[i];
                if (!z.lock && z.o == f.orientation && z.x == f.x && z.y == f.y &&
                    fr_.counter == f.gravity_counter && fr_.delay == f.first_delay &&
                    z.shift == f.shift_wait && z.rotate == f.rotate_wait) {
                    cur = static_cast<int>(i);
                    break;
                }
            }
        } else if (observed) {
            for (std::size_t i = 0; i < poses.size(); ++i) {
                if (poses[i].lock && same_board(poses[i].reach[0], *observed)) {
                    cur = static_cast<int>(i);
                    break;
                }
            }
        }
        // P1 and pairs for every (a, p)
        settled_.assign(n, Settled{});
        for (int a = 0; a < n; ++a) {
            const Reach& r = all_.placements[a];
            settled_[a] = settle(sp.columns, sp.piece, r.orientation, r.x, r.y);
        }
        pairs_.assign(static_cast<std::size_t>(n) * piece_types, {});
        P1_.assign(static_cast<std::size_t>(n) * piece_types, neg_inf);
        R_.assign(static_cast<std::size_t>(n) * piece_types, std::nan(""));
        D_.assign(static_cast<std::size_t>(n) * piece_types, std::nan(""));
        for (int a = 0; a < n; ++a) {
            for (int p = 0; p < piece_types; ++p) {
                make_pairs(a, p);
                reach_runs++;
            }
        }
        const std::uint64_t calls_p1 = g_value_calls_053 - calls0;
        auto t1 = std::chrono::steady_clock::now();
        // U, U1 for every pose
        std::vector<double> U(poses.size()), U1(poses.size());
        for (std::size_t i = 0; i < poses.size(); ++i) {
            double u = 0.0, u1 = 0.0;
            for (int p = 0; p < piece_types; ++p) {
                const double odds = nes_odds(sp.piece, p);
                int pick = -1;
                u += odds * adjust_value(poses[i].reach, poses[i].lock, p, pick);
                u1 += odds * cheap_value(poses[i].reach, poses[i].lock, p);
            }
            U[i] = u;
            U1[i] = u1;
        }
        const std::uint64_t calls_f = g_value_calls_053 - calls0;  // P1 + every R F needs
        auto t2 = std::chrono::steady_clock::now();
        int zf = -1, zc = -1;
        for (std::size_t i = 0; i < poses.size(); ++i) {
            if (zf < 0 || U[i] > U[zf]) zf = static_cast<int>(i);
            if (zc < 0 || U1[i] > U1[zc]) zc = static_cast<int>(i);
        }
        // fidelity check 2: the modelled adjust from z_cur for the actual preview
        int pick_actual = -1;
        int check = -1;  // -1 not checkable, 0 mismatch, 1 match
        if (cur >= 0 && observed && sp.adjusted) {
            adjust_value(poses[cur].reach, false, sp.next, pick_actual);
            check = pick_actual >= 0 && same_board(pick_actual, *observed) ? 1 : 0;
        }
        // D for the chosen poses' differing picks
        const std::uint64_t calls_d0 = g_value_calls_053;
        double dD_F = 0.0, dD_C = 0.0;
        int differ_F = 0, differ_C = 0;
        if (cur >= 0 && poses.size() > 0) {
            for (int p = 0; p < piece_types; ++p) {
                const double odds = nes_odds(sp.piece, p);
                int pc = -1, pf = -1, pcc = -1;
                adjust_value(poses[cur].reach, poses[cur].lock, p, pc);
                adjust_value(poses[zf].reach, poses[zf].lock, p, pf);
                adjust_value(poses[zc].reach, poses[zc].lock, p, pcc);
                if (pf != pc) {
                    dD_F += odds * (deep_value(pf, p) - deep_value(pc, p));
                    differ_F++;
                }
                if (pcc != pc) {
                    dD_C += odds * (deep_value(pcc, p) - deep_value(pc, p));
                    differ_C++;
                }
            }
        }
        const std::uint64_t calls_d = g_value_calls_053 - calls_d0;
        auto t3 = std::chrono::steady_clock::now();
        auto secs = [](auto a, auto b) { return std::chrono::duration<double>(b - a).count(); };
        // tap facts
        int pre = 0, last = -1, post = 0;
        for (int f : sp.taps) {
            if (f < reaction_) { pre++; last = f; } else { post++; }
        }
        const auto h = column_heights(sp.columns);
        int maxh = 0;
        for (int v : h) maxh = std::max(maxh, v);
        auto pose_json = [&](int i) {
            char buf[160];
            if (i < 0) return std::string("null");
            const Pose& z = poses[i];
            std::snprintf(buf, sizeof buf,
                          "{\"lock\":%d,\"o\":%d,\"x\":%d,\"y\":%d,\"shift\":%d,\"rotate\":%d,\"reach\":%zu}",
                          z.lock ? 1 : 0, z.o, z.x, z.y, z.shift, z.rotate, z.reach.size());
            return std::string(buf);
        };
        std::fprintf(out,
                     "{\"seed\":%d,\"piece_index\":%llu,\"lines\":%d,\"level\":%d,\"max_height\":%d,"
                     "\"piece\":%d,\"next\":%d,\"drought_before\":%d,\"adjusted\":%d,"
                     "\"placements\":%d,\"poses\":%zu,\"locks18\":%zu,\"unmapped\":%d,"
                     "\"cur_found\":%d,\"check\":%d,"
                     "\"U_cur\":%.6f,\"U_F\":%.6f,\"U_C\":%.6f,\"U1_cur\":%.6f,\"U1_C\":%.6f,"
                     "\"dD_F\":%.6f,\"dD_C\":%.6f,\"differ_F\":%d,\"differ_C\":%d,"
                     "\"cur_is_F\":%d,\"cur_is_C\":%d,\"ties_F\":%d,"
                     "\"cur\":%s,\"zF\":%s,\"zC\":%s,"
                     "\"taps_pre\":%d,\"last_tap\":%d,\"taps_post\":%d,"
                     "\"calls_p1\":%llu,\"calls_f\":%llu,\"calls_d\":%llu,\"reach_runs\":%d,"
                     "\"sec_p1\":%.6f,\"sec_f\":%.6f,\"sec_d\":%.6f}\n",
                     game_seed, static_cast<unsigned long long>(sp.index), sp.lines, sp.level,
                     maxh, sp.piece, sp.next, sp.drought_before, sp.adjusted ? 1 : 0, n,
                     poses.size(), fr_.locks.size(), unmapped ? 1 : 0, cur >= 0 ? 1 : 0, check,
                     cur >= 0 ? U[cur] : std::nan(""), zf >= 0 ? U[zf] : std::nan(""),
                     zc >= 0 ? U[zc] : std::nan(""), cur >= 0 ? U1[cur] : std::nan(""),
                     zc >= 0 ? U1[zc] : std::nan(""), dD_F, dD_C, differ_F, differ_C,
                     cur == zf ? 1 : 0, cur == zc ? 1 : 0,
                     (cur >= 0 && zf >= 0 && cur != zf && U[cur] == U[zf]) ? 1 : 0,
                     pose_json(cur).c_str(), pose_json(zf).c_str(), pose_json(zc).c_str(), pre,
                     last, post, static_cast<unsigned long long>(calls_p1),
                     static_cast<unsigned long long>(calls_f),
                     static_cast<unsigned long long>(calls_d), reach_runs, secs(t0, t1),
                     secs(t0, t2), secs(t2, t3));
    }

private:
    bool same_board(int a, const Columns& observed) const {
        const Reach& r = all_.placements[a];
        const Settled s = settle(sp_->columns, sp_->piece, r.orientation, r.x, r.y);
        for (int c = 0; c < width; ++c) {
            if ((s.columns[c] & visible_mask) != (observed[c] & visible_mask)) return false;
        }
        return true;
    }

    int adjust_drought(int p) const {
        return (sp_->piece == I || p == I) ? 0 : sp_->drought_before + 1;
    }
    int pair_drought(int p) const {
        const int d = adjust_drought(p);
        return p == I ? 0 : d == 0 ? 1 : d + 1;
    }

    // deep_adjust's pairs of placement a with preview p, sorted by total (stable).
    void make_pairs(int a, int p) {
        const Settled& settled = settled_[a];
        const int lines = sp_->lines + settled.cleared;
        const double first = clear_reward(settled.cleared, lines, start_);
        const int level = level_for_lines(lines, start_);
        ply_.run(settled.columns, p, Flight{}, gravity_period(level), gravity_rows(level, dks_),
                 interval_, false);
        const int drought = pair_drought(p);
        auto& rows = pairs_[a * piece_types + p];
        rows.clear();
        for (const Reach& second : ply_.placements) {
            const Settled both = settle(settled.columns, p, second.orientation, second.x, second.y);
            const int after = lines + both.cleared;
            PairRow row;
            row.first = first;
            row.second = clear_reward(both.cleared, after, start_);
            row.total = first + (row.second + s_.value(both.columns, after, drought, p, start_));
            row.columns = both.columns;
            row.lines = after;
            rows.push_back(row);
        }
        std::stable_sort(rows.begin(), rows.end(),
                         [](const PairRow& x, const PairRow& y) { return x.total > y.total; });
        if (!rows.empty()) P1_[a * piece_types + p] = rows[0].total;
    }

    double R(int a, int p) {
        double& v = R_[a * piece_types + p];
        if (std::isnan(v)) {
            const auto& rows = pairs_[a * piece_types + p];
            const std::size_t end = std::min(rows.size(), static_cast<std::size_t>(k_));
            double best = neg_inf;
            for (std::size_t i = 0; i < end; ++i) {
                const PairRow& pr = rows[i];
                best = std::max(best, pr.first + (pr.second +
                                s_.backup(pr.columns, pr.lines, pair_drought(p), p, start_, dks_,
                                          interval_)));
            }
            v = rows.empty() ? clear_reward(settled_[a].cleared, sp_->lines + settled_[a].cleared,
                                            start_)
                             : best;
        }
        return v;
    }

    double deep_value(int a, int p) {
        double& v = D_[a * piece_types + p];
        if (std::isnan(v)) {
            const auto& rows = pairs_[a * piece_types + p];
            const std::size_t end = std::min(rows.size(), static_cast<std::size_t>(k_));
            double best = neg_inf;
            for (std::size_t i = 0; i < end; ++i) {
                const PairRow& pr = rows[i];
                best = std::max(best, pr.first + (pr.second +
                                s_.backup2(pr.columns, pr.lines, pair_drought(p), p, start_, dks_,
                                           interval_, k2_)));
            }
            v = rows.empty() ? clear_reward(settled_[a].cleared, sp_->lines + settled_[a].cleared,
                                            start_)
                             : best;
        }
        return v;
    }

    // deep_adjust restricted to ``reach`` (a lock: its R). Sets ``pick``.
    double adjust_value(const std::vector<int>& reach, bool lock, int p, int& pick) {
        if (reach.empty()) {
            pick = -1;
            return 0.0;
        }
        if (lock) {
            pick = reach[0];
            return R(reach[0], p);
        }
        ranked_.clear();
        for (int a : reach) {
            if (!pairs_[a * piece_types + p].empty()) ranked_.push_back(a);
        }
        if (ranked_.empty()) {  // the ordinary search: every total -inf, the first placement
            pick = reach[0];
            double best = neg_inf;
            for (int a : reach) {
                best = std::max(best, clear_reward(settled_[a].cleared,
                                                   sp_->lines + settled_[a].cleared, start_));
            }
            return best;
        }
        std::stable_sort(ranked_.begin(), ranked_.end(), [&](int x, int y) {
            return P1_[x * piece_types + p] > P1_[y * piece_types + p];
        });
        const std::size_t kept = std::min(ranked_.size(), static_cast<std::size_t>(k_));
        double best = neg_inf;
        pick = ranked_[0];
        for (std::size_t r = 0; r < kept; ++r) {
            const double v = R(ranked_[r], p);
            if (v > best) {
                best = v;
                pick = ranked_[r];
            }
        }
        return best;
    }

    // max over ``reach`` of P1 (the roadmap's best_preview Q); a placement with no pair is
    // worth its clear points only when no placement has a pair (the game ends).
    double cheap_value(const std::vector<int>& reach, bool lock, int p) {
        (void)lock;
        if (reach.empty()) return 0.0;
        double best = neg_inf;
        for (int a : reach) best = std::max(best, P1_[a * piece_types + p]);
        if (best != neg_inf) return best;
        for (int a : reach) {
            best = std::max(best, clear_reward(settled_[a].cleared,
                                               sp_->lines + settled_[a].cleared, start_));
        }
        return best;
    }

    NetSearcher& s_;
    int start_;
    bool dks_;
    int interval_, reaction_, k_, k2_;
    const Spawn* sp_ = nullptr;
    ReachSearch all_, ply_;
    FrameReach fr_;
    std::map<std::tuple<int, int, int>, int> index_;
    std::vector<Settled> settled_;
    std::vector<std::vector<PairRow>> pairs_;
    std::vector<double> P1_, R_, D_;
    std::vector<int> ranked_;
};

}  // namespace

FN_API int fn_rc053(const unsigned char* net, int net_size, const char* ruleset,
                    const char* mode, int start_level, int height, int seed, int line_cap,
                    int interval, int reaction, int adjust_k, int deep2_k, int scope_lines,
                    const std::uint8_t* inputs, int n_inputs, const char* out_path) {
    try {
        blocks::Config config;
        ValueNetwork network;
        if (!make_config(ruleset, mode, start_level, height, seed, config) ||
            !network.load(net, static_cast<std::size_t>(net_size))) {
            return -1;
        }
        std::FILE* out = std::fopen(out_path, "w");
        if (!out) return -2;
        NetSearcher searcher(&network, line_cap);
        blocks::Game game(config);
        const bool dks = game.config().ruleset == blocks::RulesetId::ClassicNtscDoubleKillscreen;
        Analysis analysis(searcher, start_level, dks, interval, reaction, adjust_k, deep2_k);
        long long piece_count = -1;
        int frame = 0, shift_wait = 0, rotate_wait = 0, drought = 0;
        Spawn sp;
        bool open = false;
        for (int i = 0; i < n_inputs; ++i) {
            const blocks::State& state = game.state();
            const std::uint8_t mask = inputs[i];
            if (state.phase == blocks::Phase::Active && !game.terminal()) {
                if (static_cast<long long>(state.piece_count) != piece_count) {
                    const Columns now = visible_columns(state);
                    if (open && sp.lines < scope_lines) {
                        analysis.run(sp, &now, out, seed);
                    }
                    piece_count = state.piece_count;
                    frame = 0;
                    shift_wait = rotate_wait = 0;
                    const int before = drought;
                    drought = state.current == blocks::Piece::I ? 0 : before + 1;
                    sp = Spawn{};
                    sp.columns = now;
                    sp.piece = static_cast<int>(state.current);
                    sp.next = static_cast<int>(state.next);
                    sp.level = state.level;
                    sp.lines = state.lines;
                    sp.drought_before = before;
                    sp.flight = Flight{state.orientation, state.x, state.y, state.gravity_counter,
                                       state.first_delay_remaining, 0, 0};
                    sp.index = state.piece_count;
                    open = true;
                } else if (frame == reaction) {
                    sp.adjusted = true;
                    sp.at18 = Flight{state.orientation, state.x, state.y, state.gravity_counter,
                                     state.first_delay_remaining, shift_wait, rotate_wait};
                    // the agent's adjust drought (it is recomputed per preview in Analysis)
                    drought = (state.current == blocks::Piece::I ||
                               state.next == blocks::Piece::I) ? 0 : sp.drought_before + 1;
                }
                if (mask & (press_left | press_right | press_cw | press_ccw)) {
                    sp.taps.push_back(frame);
                }
                shift_wait = mask & (press_left | press_right) ? interval - 1
                                                               : std::max(0, shift_wait - 1);
                rotate_wait = mask & (press_cw | press_ccw) ? interval - 1
                                                            : std::max(0, rotate_wait - 1);
                frame += 1;
            }
            game.tick(mask);
        }
        if (open && sp.lines < scope_lines) {
            const blocks::State& state = game.state();
            if (state.phase == blocks::Phase::Active && !game.terminal() &&
                static_cast<long long>(state.piece_count) != piece_count) {
                const Columns now = visible_columns(state);
                analysis.run(sp, &now, out, seed);
            } else {
                analysis.run(sp, nullptr, out, seed);
            }
        }
        std::fclose(out);
        return 0;
    } catch (const std::exception&) {
        return -1;
    }
}
