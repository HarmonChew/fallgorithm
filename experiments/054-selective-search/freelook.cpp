
// Appended to a scratch copy of native/c_api.cpp by build.sh.
#include <time.h>

namespace {

constexpr int spawn_width = 23;
constexpr int root_width = 10;

std::uint64_t thread_ns() {
    timespec now{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &now) != 0) {
        throw std::runtime_error("CLOCK_THREAD_CPUTIME_ID unavailable");
    }
    return std::uint64_t{1000000000} * now.tv_sec + now.tv_nsec;
}

struct SearchCost {
    std::uint64_t calls = value_calls_054b;
    std::uint64_t ns = thread_ns();

    void record(std::uint64_t* out, int stage) const {
        out[2 * stage] = value_calls_054b - calls;
        out[2 * stage + 1] = thread_ns() - ns;
    }
};

struct Ply4Child {
    Columns columns;
    int lines;
    double points, rank;
};

class FourthPly {
public:
    FourthPly(NetSearcher& searcher, const Position& position, int cap)
        : searcher_(searcher), start_(position.start_level), interval_(position.interval),
          cap_(cap), dks_(position.double_killscreen) {}

    double backup4(const Columns& columns, int lines, int drought, int last, int k) {
        if (lines >= cap_) {
            return 0.0;
        }
        const int level = level_for_lines(lines, start_);
        double total = 0.0;
        for (int piece = 0; piece < piece_types; ++piece) {
            reach_.run(columns, piece, Flight{}, gravity_period(level), gravity_rows(level, dks_),
                       interval_, false);
            const int after_drought = next_drought(drought, piece);
            children_.clear();
            for (const Reach& placement : reach_.placements) {
                const Settled child = settle(columns, piece, placement.orientation,
                                             placement.x, placement.y);
                const int after = lines + child.cleared;
                const double points = clear_reward(child.cleared, after, start_);
                children_.push_back({child.columns, after, points, points +
                    searcher_.value(child.columns, after, after_drought, piece, start_)});
            }
            if (children_.empty()) {
                continue;
            }
            std::stable_sort(children_.begin(), children_.end(),
                             [](const auto& a, const auto& b) { return a.rank > b.rank; });
            double best = minus_infinity;
            const int kept = std::min(k, static_cast<int>(children_.size()));
            for (int i = 0; i < kept; ++i) {
                const auto& child = children_[i];
                best = std::max(best, child.points +
                    searcher_.backup3(child.columns, child.lines, after_drought, piece,
                                      start_, dks_, interval_, 2, 2));
            }
            total += nes_odds(last, piece) * best;
        }
        return total;
    }

private:
    NetSearcher& searcher_;
    int start_, interval_, cap_;
    bool dks_;
    ReachSearch reach_;
    std::vector<Ply4Child> children_;
};

struct ScoredRoot {
    int order;
    Settled board;
    int lines;
    double points, first;
    double second = NAN, standing = NAN, wide = NAN, fourth = NAN, control = NAN, skip = NAN;
};

}  // namespace

FN_API int fn_054b_replay(const char* ruleset, const char* mode, int start, int height, int seed,
                          int interval, int reaction, const std::uint8_t* inputs, int count,
                          std::int32_t* spawns, std::uint64_t* final) {
    try {
        blocks::Config config;
        if (!make_config(ruleset, mode, start, height, seed, config)) {
            return -1;
        }
        blocks::Game game(config);
        const bool dks = config.ruleset == blocks::RulesetId::ClassicNtscDoubleKillscreen;
        ReachSearch reach;
        long long previous_piece = -1;
        int frame = 0, drought = 0, drought_before = 0, n = 0;
        std::int32_t* spawn = nullptr;
        final[4] = game.state_hash();
        for (int i = 0; i < count; ++i) {
            const auto& s = game.state();
            if (game.terminal()) {
                return -2;
            }
            if (s.phase == blocks::Phase::Active) {
                if (static_cast<long long>(s.piece_count) != previous_piece) {
                    previous_piece = s.piece_count;
                    frame = 0;
                    drought_before = drought;
                    drought = s.current == blocks::Piece::I ? 0 : drought_before + 1;
                    const Columns columns = visible_columns(s);
                    const int piece = static_cast<int>(s.current);
                    const Flight flight{s.orientation, s.x, s.y, s.gravity_counter,
                                        s.first_delay_remaining, 0, 0};
                    reach.run(columns, piece, flight, gravity_period(s.level),
                              gravity_rows(s.level, dks), interval, false);
                    spawn = spawns + n++ * spawn_width;
                    std::copy(columns.begin(), columns.end(), spawn);
                    const int fields[] = {piece, flight.orientation, flight.x, flight.y,
                                          flight.gravity_counter, flight.first_delay, drought,
                                          s.level, s.lines, static_cast<int>(s.piece_count),
                                          i, 0, static_cast<int>(reach.placements.size())};
                    std::copy(std::begin(fields), std::end(fields), spawn + width);
                } else if (frame == reaction) {
                    drought = s.current == blocks::Piece::I || s.next == blocks::Piece::I
                        ? 0 : drought_before + 1;
                }
                if (frame < reaction) {
                    ++spawn[21];
                }
                ++frame;
            }
            game.tick(inputs[i]);
        }
        final[0] = game.state().score;
        final[1] = game.state().lines;
        final[2] = game.state_hash();
        final[3] = game.state().frame;
        return n;
    } catch (const std::exception&) {
        return -1;
    }
}

FN_API int fn_054b_evaluate(const std::uint8_t* net, int size, int cap, int start, int dks,
                            int interval, int reaction, int deep2_k, const int* deep3,
                            const std::int32_t* row, const std::uint8_t* prefix,
                            double* scores, int* picks, std::uint64_t* cost) {
    try {
        ValueNetwork network;
        if (!network.load(net, static_cast<std::size_t>(size))) {
            return -1;
        }
        const Position pos{load_columns(reinterpret_cast<const std::uint32_t*>(row)), row[10], -1,
                           Flight{row[11], row[12], row[13], row[14], row[15], 0, 0},
                           row[16], row[17], row[18], start, dks != 0, interval};
        NetSearcher searcher(&network, cap);
        searcher.set_deep(start, 0, 0);
        searcher.set_deep2(start, deep2_k);
        searcher.set_deep3(deep3[0], deep3[1], deep3[2], deep3[3], deep3[4]);
        const bool deep = pos.level >= deep3[0] && pos.level <= deep3[1] && deep3[2] > 0;

        // Full native path on this spawn, plus prefix parity against the stored replay.
        Choice native;
        {
            SearchCost measure;
            if (!searcher.search(pos, native) || !native.found) {
                return -2;
            }
            measure.record(cost, 6);
        }
        for (int i = 0; i < row[21]; ++i) {
            const int mask = i < static_cast<int>(native.masks.size()) ? native.masks[i] : 0;
            if (i >= reaction || mask != prefix[i]) {
                return -3;
            }
        }

        ReachSearch reach;
        std::vector<ScoredRoot> roots;
        const auto first = [&](const auto& r) {
            return r.points + searcher.backup(r.board.columns, r.lines, pos.drought, pos.piece,
                                             start, pos.double_killscreen, interval);
        };
        const auto second = [&](const auto& r) {
            return r.points + searcher.backup2(r.board.columns, r.lines, pos.drought, pos.piece,
                                              start, pos.double_killscreen, interval);
        };
        const auto third = [&](const auto& r, int k, int k2) {
            return r.points + searcher.backup3(r.board.columns, r.lines, pos.drought, pos.piece,
                                              start, pos.double_killscreen, interval, k, k2);
        };
        FourthPly fourth(searcher, pos, cap);
        const auto fourth_score = [&](const auto& r, int k) {
            return r.points + fourth.backup4(r.board.columns, r.lines, pos.drought, pos.piece, k);
        };

        {
            SearchCost measure;
            reach.run(pos.columns, pos.piece, pos.flight, gravity_period(pos.level),
                      gravity_rows(pos.level, pos.double_killscreen), interval);
            if (reach.placements.size() != static_cast<std::size_t>(row[22])) {
                return -4;
            }
            for (const Reach& p : reach.placements) {
                const Settled b = settle(pos.columns, pos.piece, p.orientation, p.x, p.y);
                const int lines = pos.lines + b.cleared;
                ScoredRoot r{static_cast<int>(roots.size()), b, lines,
                             clear_reward(b.cleared, lines, start), 0.0};
                r.first = first(r);
                roots.push_back(r);
            }
            std::stable_sort(roots.begin(), roots.end(),
                             [](const auto& a, const auto& b) { return a.first > b.first; });
            measure.record(cost, 0);
        }

        const int kept = std::min(deep2_k, static_cast<int>(roots.size()));
        const auto by_second = [&](int a, int b) { return roots[a].second > roots[b].second; };
        std::vector<int> ranking(roots.size());
        std::iota(ranking.begin(), ranking.end(), 0);
        {
            SearchCost measure;
            for (int i = 0; i < kept; ++i) {
                roots[i].second = second(roots[i]);
            }
            std::stable_sort(ranking.begin(), ranking.begin() + kept, by_second);
            measure.record(cost, 1);
        }

        int base = ranking.front();
        int standing_calls = 0;
        {
            SearchCost measure;
            if (deep && kept > 1) {
                standing_calls = std::min(kept, deep3[2]);
                double best = minus_infinity;
                for (int i = 0; i < standing_calls; ++i) {
                    auto& r = roots[ranking[i]];
                    r.standing = third(r, deep3[3], deep3[4]);
                    if (r.standing > best) {
                        best = r.standing;
                        base = ranking[i];
                    }
                }
            }
            measure.record(cost, 2);
        }
        const Reach& standing = reach.placements[roots[base].order];
        if (native.orientation != standing.orientation || native.x != standing.x ||
            native.y != standing.y || cost[12] != cost[0] + cost[2] + cost[4]) {
            return -5;
        }

        {
            SearchCost measure;
            for (int i = kept; i < static_cast<int>(roots.size()); ++i) {
                roots[i].second = second(roots[i]);
            }
            // Sort from first-ply rank to preserve the original tie order.
            std::iota(ranking.begin(), ranking.end(), 0);
            std::stable_sort(ranking.begin(), ranking.end(), by_second);
            measure.record(cost, 3);
        }
        const int shallow = ranking.front();
        int wide = shallow, deeper = shallow;
        const auto rerank = [&](int n, double ScoredRoot::*score, const auto& evaluate) {
            int winner = shallow;
            double best = minus_infinity;
            for (int i = 0; i < n; ++i) {
                auto& r = roots[ranking[i]];
                r.*score = evaluate(r);
                if (r.*score > best) {
                    best = r.*score;
                    winner = ranking[i];
                }
            }
            return winner;
        };
        const int candidates = static_cast<int>(roots.size());
        const int wide_calls = candidates > 1 ? std::min(6, candidates) : 0;
        const int fourth_calls = candidates > 1 ? 2 : 0;
        {
            SearchCost measure;
            wide = rerank(wide_calls, &ScoredRoot::wide, [&](const auto& r) { return third(r, 4, 3); });
            measure.record(cost, 4);
        }
        {
            SearchCost measure;
            deeper = rerank(fourth_calls, &ScoredRoot::fourth,
                            [&](const auto& r) { return fourth_score(r, 2); });
            measure.record(cost, 5);
        }
        if (standing_calls > 0) {
            auto& r = roots[shallow];
            r.skip = std::isfinite(r.standing) ? r.standing : third(r, deep3[3], deep3[4]);
        }
        for (int pick : {base, shallow, wide, deeper}) {
            auto& r = roots[pick];
            if (!std::isfinite(r.control)) {
                r.control = fourth_score(r, 3);
            }
        }
        const int picks_and_calls[] = {base, shallow, wide, deeper,
                                       standing_calls, wide_calls, fourth_calls};
        std::copy(std::begin(picks_and_calls), std::end(picks_and_calls), picks);
        for (const auto& r : roots) {
            const Reach& p = reach.placements[r.order];
            const double fields[] = {static_cast<double>(p.orientation),
                                     static_cast<double>(p.x), static_cast<double>(p.y),
                                     r.first, r.second, r.standing, r.wide, r.fourth,
                                     r.control, r.skip};
            scores = std::copy(std::begin(fields), std::end(fields), scores);
        }
        return candidates;
    } catch (const std::exception&) {
        return -1;
    }
}
