// Experiment 020's search with the value network (net.hpp): no hand-built score.
//
// Adjust decision (preview known): every placement of the current piece, then every
// placement of the preview after it; a pair is worth both clears' points plus the
// network's value of the board both leave, and the current piece's placement of the best
// pair is chosen. Commit decision (preview not known): each placement's points plus the
// value of the board it leaves; the network was trained on boards read before the next
// piece was known, so it averages over that piece itself. A placement whose preview has
// nowhere to go is worth -inf; the first of equal totals wins.
//
// The prefilter (off unless set): the hand search (search.hpp's Searcher with 015's
// numbers, extra ply and NES odds) ranks the current piece's placements first, and only
// its best ``prefilter`` are valued by the network. This keeps the network to boards
// like those it was trained on: chosen from all of them, it finds the boards where its
// guess is most wrong (towers 015's agent never builds). Only the current piece is
// prefiltered; at the adjust the preview's placements are all valued. The adjust
// ranking is the hand search's one-ply path value, so a prefilter of 2 holds its
// choice (made within its beam of 2) but a prefilter of 1 is not 015's agent.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

#include "board.hpp"
#include "net.hpp"
#include "reach.hpp"
#include "search.hpp"
#include "value.hpp"

namespace fallgorithm {

constexpr double net_tetris_points = 1200.0 * 19;  // experiment020.TETRIS_18
constexpr int frontier_stride = width + 3;  // visible columns, lines, drought, last
constexpr int frontier_v18_end = 230;
using FrontierValues = int (*)(const std::int32_t*, int, double*);

// The value network's value of a settled board, in points (0 once the lines reach the
// cap): ``drought`` counts ``last``, the piece that left the board.
inline double net_value(const ValueNetwork& net, int line_cap, const Columns& columns,
                        int lines, int drought, int last, int start_level) {
    if (lines >= line_cap) {
        return 0.0;
    }
    const auto f = board_feature_values(columns);
    const int level = level_for_lines(lines, start_level);
    const int band = level <= start_level ? 0 : level < 29 ? 1
                     : level < double_gravity_level ? 2 : 3;
    return net_tetris_points *
           net_forward(net, columns, f.data(), band, line_cap - lines, drought, last);
}

class NetSearcher {
    // A native-backed score and the shallow board value it is corrected against.
    struct FrontierLeaf {
        Columns columns;
        int lines, drought, last;
        double prior, score;
        double backup;  // the native one-unknown-piece backup, without the clear reward
    };
    struct FrontierGroup {
        std::size_t end;
        double odds;
    };
    struct Frontier {
        std::vector<FrontierLeaf> leaves;
        std::vector<FrontierGroup> groups;
    };

public:
    NetSearcher(const ValueNetwork* net, int line_cap) : net_(net), line_cap_(line_cap) {}
    NetSearcher(const ValueNetwork* net, int line_cap, const Params& params, int prefilter)
        : net_(net), line_cap_(line_cap), hand_(params), prefilter_(prefilter) {
        hand_.set_extra_ply(true);
        hand_.set_nes_odds(true);
    }

    // The network's value, in points (0 once the lines reach the cap). Experiment 029:
    // the late network while the decision being searched is late (see set_late_net);
    // Experiment 030: the middle network while it is in the middle band (set_mid_net).
    // Experiment 038: while the decision being searched is in the lead bonus's window
    // (set_lead_bonus), every value also gets beta x column 0's lead, in Tetrises at level 18.
    double value(const Columns& columns, int lines, int drought, int last, int start_level) const {
        const double v = net_value(use_late_ ? *late_net_ : use_mid_ ? *mid_net_ : *net_,
                                   line_cap_, columns, lines, drought, last, start_level);
        return use_lead_ ? v + lead_beta_ * net_tetris_points * column0_lead(columns) : v;
    }

    // Experiment 038: min(height of column 0, 16) minus the mean height of columns 1-9.
    static double column0_lead(const Columns& columns) {
        const auto heights = column_heights(columns);
        int rest = 0;
        for (int index = 1; index < width; ++index) {
            rest += heights[index];
        }
        return std::min(heights[0], 16) - rest / static_cast<double>(width - 1);
    }

    // Experiment 038's search change (off unless set): for a decision whose position has
    // ``from_lines`` lines or more and fewer than ``to_lines``, every leaf value the search
    // computes (value) gets ``beta`` x column0_lead of the board, in Tetrises at level 18.
    // A beta of 0 is off: the search is then the one without it, exactly.
    void set_lead_bonus(int from_lines, int to_lines, double beta) {
        lead_from_lines_ = from_lines;
        lead_to_lines_ = to_lines;
        lead_beta_ = beta;
    }

    // Experiment 029: every value within the search of a decision whose position has at
    // least ``from_lines`` lines comes from ``late`` (which must outlive the searcher), so
    // one network judges all the boards a decision compares; null is off.
    void set_late_net(const ValueNetwork* late, int from_lines) {
        late_net_ = late;
        late_from_lines_ = from_lines;
    }

    // Experiment 030: as set_late_net for the decisions with ``from_lines`` lines or more
    // that are not late (the late network wins from its own line count on); null is off.
    void set_mid_net(const ValueNetwork* mid, int from_lines) {
        mid_net_ = mid;
        mid_from_lines_ = from_lines;
    }

    void set_frontier(FrontierValues evaluate) { frontier_values_ = evaluate; }
    // Experiment 057: apply ``weight`` * (frontier value - shallow value) only where the
    // leaf's backup is positive and the difference is at most ``limit`` points; elsewhere
    // keep the native backed-up score. Off (056b's full correction) until set.
    void set_frontier_guard(double limit, double weight) {
        frontier_guarded_ = true;
        frontier_limit_ = limit;
        frontier_weight_ = weight;
    }

    bool search(const Position& position, Choice& choice) {
        use_late_ = late_net_ != nullptr && position.lines >= late_from_lines_;
        use_mid_ = !use_late_ && mid_net_ != nullptr && position.lines >= mid_from_lines_;
        use_lead_ = lead_beta_ != 0.0 && position.lines >= lead_from_lines_ &&
                    position.lines < lead_to_lines_;
        if (prefilter_ > 0) {
            return search_prefiltered(position, choice);
        }
        choice = Choice{};
        const int level = position.level;
        root_.run(position.columns, position.piece, position.flight, gravity_period(level),
                  gravity_rows(level, position.double_killscreen), position.interval);
        if (root_.placements.empty()) {
            return true;
        }
        const int start = position.start_level;
        if (position.next_piece >= 0 && adjust_k_ > 0 && level <= adjust_max_level_) {
            int pick = 0;
            if (deep_adjust(position, pick)) {
                return finish(pick, choice);
            }
        }
        const bool deep_commit = position.next_piece < 0 && level >= commit_level_;
        int best = 0;
        double best_total = minus_infinity;
        for (int order = 0; order < static_cast<int>(root_.placements.size()); ++order) {
            const Reach& placement = root_.placements[order];
            const Settled settled = settle(position.columns, position.piece,
                                           placement.orientation, placement.x, placement.y);
            const int lines = position.lines + settled.cleared;
            double total = clear_reward(settled.cleared, lines, start);
            if (deep_commit) {
                // Experiment 026: the backup (expectimax over the next piece) instead of V.
                // Same drought and last as the value call below: backup's drought counts
                // ``last``, and the agent's drought already counts the current piece. backup
                // runs ply_, not root_, so root_.placements stays intact.
                total += backup(settled.columns, lines, position.drought, position.piece, start,
                                position.double_killscreen, position.interval);
            } else if (position.next_piece < 0) {
                // The agent's drought already counts the current piece.
                total += value(settled.columns, lines, position.drought, position.piece, start);
            } else {
                total += best_preview(settled.columns, lines, position);
            }
            if (total > best_total) {
                best = order;
                best_total = total;
            }
            if (deep_commit && deep2_k_ > 0 && level >= deep2_level_) {
                roots_.emplace_back(total, order);
            }
        }
        if (!roots_.empty()) {
            best = deep2_commit(position);
            roots_.clear();
        }
        return finish(best, choice);
    }

    // Experiment 027's search change: from level ``deep2_level`` on (only where the 026
    // commit change is on too), the commit decision's best ``deep2_k`` placements by
    // points + backup are rescored by points + ``backup2``, two unknown pieces deep. A
    // ``deep2_k`` of 0 is off: the search is then 026's.
    void set_deep2(int deep2_level, int deep2_k) {
        deep2_level_ = deep2_level;
        deep2_k_ = deep2_k;
    }

    // Two unknown pieces deep: the average, over the next piece by the NES odds after
    // ``last`` (as backup), of the best of its ``deep2_k_`` placements of the highest
    // points + V, each valued by its points + ``backup`` of the board it leaves; a piece
    // with nowhere to go adds 0. 0 once the lines reach the cap. Uses ply2_ (backup uses
    // ply_). ``k`` above 0 is used in place of ``deep2_k_`` (Experiment 035's backup3).
    double backup2(const Columns& columns, int lines, int drought, int last, int start_level,
                   bool double_killscreen, int interval, int k = 0,
                   Frontier* frontier = nullptr) {
        if (lines >= line_cap_) {
            return 0.0;
        }
        const int keep = k > 0 ? k : deep2_k_;
        const int level = level_for_lines(lines, start_level);
        double total = 0.0;
        for (int piece = 0; piece < piece_types; ++piece) {
            const double odds = last < 0 ? 1.0 / piece_types : nes_odds(last, piece);
            ply2_.run(columns, piece, Flight{}, gravity_period(level),
                      gravity_rows(level, double_killscreen), interval, false);
            const int after_drought = next_drought(drought, piece);
            children_.clear();
            for (const Reach& placement : ply2_.placements) {
                const Settled settled = settle(columns, piece, placement.orientation,
                                               placement.x, placement.y);
                const int after = lines + settled.cleared;
                const double points = clear_reward(settled.cleared, after, start_level);
                children_.push_back({points + value(settled.columns, after, after_drought,
                                                    piece, start_level),
                                     points, settled.columns, after});
            }
            if (children_.empty()) {
                continue;
            }
            std::stable_sort(children_.begin(), children_.end(),
                             [](const Deep2Child& a, const Deep2Child& b) {
                                 return a.first > b.first;
                             });
            const std::size_t kept = std::min(children_.size(),
                                              static_cast<std::size_t>(keep));
            double best = minus_infinity;
            for (std::size_t i = 0; i < kept; ++i) {
                const Deep2Child& child = children_[i];
                const double native_backup =
                    backup(child.columns, child.lines, after_drought, piece,
                           start_level, double_killscreen, interval);
                const double score = child.points + native_backup;
                if (frontier) {
                    add_frontier(*frontier, child.columns, child.lines, after_drought, piece,
                                 start_level, score, native_backup);
                }
                best = std::max(best, score);
            }
            if (frontier) {
                frontier->groups.push_back({frontier->leaves.size(), odds});
            }
            total += odds * best;
        }
        return total;
    }

    // Experiment 035's search change (off unless set): at the levels ``from_level`` to
    // ``to_level`` (only where the 027 change is on too), the commit decision's best
    // ``roots`` placements by points + backup2 are rescored by points + ``backup3``, three
    // unknown pieces deep, and the move is chosen among those only. ``roots`` 0 is off: the
    // search is then 027's.
    void set_deep3(int from_level, int to_level, int roots, int k, int k2) {
        deep3_level_ = from_level;
        deep3_to_level_ = to_level;
        deep3_roots_ = roots;
        deep3_k_ = k;
        deep3_k2_ = k2;
    }

    // Three unknown pieces deep: the average, over the next piece by the NES odds after
    // ``last`` (as backup), of the best of its ``k`` placements of the highest points + V,
    // each valued by its points + ``backup2`` with ``k2`` of the board it leaves; a piece
    // with nowhere to go adds 0. 0 once the lines reach the cap. Uses ply3_ and children3_
    // (backup2 uses ply2_ and children_, backup ply_).
    double backup3(const Columns& columns, int lines, int drought, int last, int start_level,
                   bool double_killscreen, int interval, int k, int k2) {
        if (lines >= line_cap_) {
            return 0.0;
        }
        const int level = level_for_lines(lines, start_level);
        double total = 0.0;
        for (int piece = 0; piece < piece_types; ++piece) {
            const double odds = last < 0 ? 1.0 / piece_types : nes_odds(last, piece);
            ply3_.run(columns, piece, Flight{}, gravity_period(level),
                      gravity_rows(level, double_killscreen), interval, false);
            const int after_drought = next_drought(drought, piece);
            children3_.clear();
            for (const Reach& placement : ply3_.placements) {
                const Settled settled = settle(columns, piece, placement.orientation,
                                               placement.x, placement.y);
                const int after = lines + settled.cleared;
                const double points = clear_reward(settled.cleared, after, start_level);
                children3_.push_back({points + value(settled.columns, after, after_drought,
                                                     piece, start_level),
                                      points, settled.columns, after});
            }
            if (children3_.empty()) {
                continue;
            }
            std::stable_sort(children3_.begin(), children3_.end(),
                             [](const Deep2Child& a, const Deep2Child& b) {
                                 return a.first > b.first;
                             });
            const std::size_t kept = std::min(children3_.size(), static_cast<std::size_t>(k));
            double best = minus_infinity;
            for (std::size_t i = 0; i < kept; ++i) {
                const Deep2Child& child = children3_[i];
                best = std::max(best, child.points +
                                backup2(child.columns, child.lines, after_drought, piece,
                                        start_level, double_killscreen, interval, k2));
            }
            total += odds * best;
        }
        return total;
    }

    // Experiment 026's search changes (search only, not the prefiltered path). From
    // ``commit_level`` on the commit decision values a board by ``backup``; at levels up to
    // ``adjust_max_level`` the adjust decision rescores by
    // ``backup`` (the best ``adjust_k`` current placements, each through its best ``adjust_k``
    // preview placements). ``adjust_k`` 0 and a huge ``commit_level`` are off:
    // the search is then 020's.
    void set_deep(int commit_level, int adjust_k, int adjust_max_level) {
        commit_level_ = commit_level;
        adjust_k_ = adjust_k;
        adjust_max_level_ = adjust_max_level;
    }

    // Experiment 013's exploration (agent.hpp): a random root placement instead.
    bool random_choice(std::uint64_t pick, Choice& choice) {
        if (prefilter_ > 0) {
            return hand_.random_choice(pick, choice);
        }
        choice = Choice{};
        if (root_.placements.empty()) {
            return true;
        }
        const Reach& placement = root_.placements[pick % root_.placements.size()];
        choice.found = true;
        choice.orientation = placement.orientation;
        choice.x = placement.x;
        choice.y = placement.y;
        return root_.masks(placement, choice.masks);
    }

    static constexpr double tetris_points = net_tetris_points;

    // Experiment 023's backup of a settled board (the next piece not yet known): the
    // average, over the next piece by the NES odds after ``last`` (1/7 each for the first
    // board, last -1), of its best placement from the spawn (the commit search's reach)
    // by clear points plus the network's value of what it leaves; a piece with nowhere
    // to go adds 0 (the game is over). 0 once the lines reach the cap. With ``children``
    // (7 entries), each piece's best board, its lines, drought and the piece that left it
    // (lines -1 if that piece has no placement).
    struct Child {
        Columns columns{};
        int lines = -1, drought = 0, last = -1;
    };
    double backup(const Columns& columns, int lines, int drought, int last, int start_level,
                  bool double_killscreen, int interval, Child* children = nullptr) {
        if (lines >= line_cap_) {
            if (children) {
                for (int piece = 0; piece < piece_types; ++piece) {
                    children[piece] = Child{};
                }
            }
            return 0.0;
        }
        const int level = level_for_lines(lines, start_level);
        double total = 0.0;
        for (int piece = 0; piece < piece_types; ++piece) {
            const double odds = last < 0 ? 1.0 / piece_types : nes_odds(last, piece);
            ply_.run(columns, piece, Flight{}, gravity_period(level),
                     gravity_rows(level, double_killscreen), interval, false);
            const int after_drought = next_drought(drought, piece);
            double best = minus_infinity;
            Child child;
            for (const Reach& placement : ply_.placements) {
                const Settled settled = settle(columns, piece, placement.orientation,
                                               placement.x, placement.y);
                const int after = lines + settled.cleared;
                const double value = clear_reward(settled.cleared, after, start_level) +
                                     this->value(settled.columns, after, after_drought, piece,
                                                 start_level);
                if (value > best) {
                    best = value;
                    child = Child{settled.columns, after, after_drought, piece};
                }
            }
            if (children) {
                children[piece] = child;
            }
            if (best > minus_infinity) {
                total += odds * best;
            }
        }
        return total;
    }

private:
    bool use_frontier(const Position& position) const {
        return frontier_values_ != nullptr && position.lines < frontier_v18_end;
    }

    void add_frontier(Frontier& frontier, const Columns& columns, int lines, int drought,
                      int last, int start, double score, double backup) const {
        const double prior = lines < frontier_v18_end ? value(columns, lines, drought, last, start)
                                                      : 0.0;
        frontier.leaves.push_back({columns, lines, drought, last, prior, score, backup});
    }

    void correct_frontier(Frontier& frontier) const {
        std::vector<std::int32_t> rows;
        rows.reserve(frontier.leaves.size() * frontier_stride);
        for (const auto& leaf : frontier.leaves) {
            if (leaf.lines >= frontier_v18_end) {
                continue;
            }
            for (auto column : leaf.columns) {
                rows.push_back(static_cast<std::int32_t>(column >> hidden_rows));
            }
            rows.insert(rows.end(), {leaf.lines, leaf.drought, leaf.last});
        }
        if (rows.empty()) {
            return;
        }
        std::vector<double> values(rows.size() / frontier_stride);
        if (frontier_values_(rows.data(), static_cast<int>(values.size()), values.data()) != 0) {
            throw std::runtime_error("frontier evaluation failed");
        }
        std::size_t i = 0;
        for (auto& leaf : frontier.leaves) {
            if (leaf.lines < frontier_v18_end) {
                if (!std::isfinite(values[i])) {
                    throw std::runtime_error("nonfinite frontier value");
                }
                const double difference = values[i++] - leaf.prior;
                if (!frontier_guarded_) {
                    leaf.score += difference;
                } else if (leaf.backup > 0.0 && std::abs(difference) <= frontier_limit_) {
                    leaf.score += frontier_weight_ * difference;
                }
            }
        }
    }

    static double frontier_max(const Frontier& frontier, std::size_t& leaf, std::size_t end) {
        double best = minus_infinity;
        for (; leaf < end; ++leaf) {
            best = std::max(best, frontier.leaves[leaf].score);
        }
        return best;
    }

    // The commit decision's best ``deep2_k_`` root placements (roots_: points + backup and
    // the order, in enumeration order) rescored by points + backup2; the first of equal
    // rescored values wins. Experiment 035 (set_deep3): the best ``deep3_roots_`` of those
    // by the rescored value (ties in the rescoring's order) are then rescored by points +
    // backup3 and the first of the highest of those wins; with one rescored root or the
    // level outside deep3's, nothing changes.
    int deep2_commit(const Position& position) {
        const int start = position.start_level;
        std::stable_sort(roots_.begin(), roots_.end(),
                         [](const auto& a, const auto& b) { return a.first > b.first; });
        const std::size_t kept = std::min(roots_.size(), static_cast<std::size_t>(deep2_k_));
        int best = roots_[0].second;
        double best_value = minus_infinity;
        const bool deep3 = deep3_roots_ > 0 && position.level >= deep3_level_ &&
                           position.level <= deep3_to_level_;
        Frontier frontier;
        Frontier* collect = use_frontier(position) && !deep3 ? &frontier : nullptr;
        std::vector<std::pair<double, std::size_t>> frontier_roots;
        rescored_.clear();
        for (std::size_t r = 0; r < kept; ++r) {
            const Reach& placement = root_.placements[roots_[r].second];
            const Settled settled = settle(position.columns, position.piece,
                                           placement.orientation, placement.x, placement.y);
            const int lines = position.lines + settled.cleared;
            const double points = clear_reward(settled.cleared, lines, start);
            const double value_of = points +
                                    backup2(settled.columns, lines, position.drought,
                                            position.piece, start, position.double_killscreen,
                                            position.interval, 0, collect);
            if (collect) {
                frontier_roots.emplace_back(points, frontier.groups.size());
            }
            if (value_of > best_value) {
                best_value = value_of;
                best = roots_[r].second;
            }
            if (deep3) {
                rescored_.emplace_back(value_of, roots_[r].second);
            }
        }
        if (collect) {
            correct_frontier(frontier);
            std::size_t leaf = 0, group = 0;
            best = roots_[0].second;
            best_value = minus_infinity;
            for (std::size_t r = 0; r < kept; ++r) {
                const auto [points, last_group] = frontier_roots[r];
                double expected = 0.0;
                for (; group < last_group; ++group) {
                    const auto [end, odds] = frontier.groups[group];
                    expected += odds * frontier_max(frontier, leaf, end);
                }
                if (points + expected > best_value) {
                    best_value = points + expected;
                    best = roots_[r].second;
                }
            }
            return best;
        }
        if (rescored_.size() < 2) {
            return best;
        }
        std::stable_sort(rescored_.begin(), rescored_.end(),
                         [](const auto& a, const auto& b) { return a.first > b.first; });
        const std::size_t top = std::min(rescored_.size(),
                                         static_cast<std::size_t>(deep3_roots_));
        best = rescored_[0].second;
        best_value = minus_infinity;
        for (std::size_t r = 0; r < top; ++r) {
            const Reach& placement = root_.placements[rescored_[r].second];
            const Settled settled = settle(position.columns, position.piece,
                                           placement.orientation, placement.x, placement.y);
            const int lines = position.lines + settled.cleared;
            const double value_of = clear_reward(settled.cleared, lines, start) +
                                    backup3(settled.columns, lines, position.drought,
                                            position.piece, start, position.double_killscreen,
                                            position.interval, deep3_k_, deep3_k2_);
            if (value_of > best_value) {
                best_value = value_of;
                best = rescored_[r].second;
            }
        }
        return best;
    }

    bool finish(int order, Choice& choice) {
        const Reach& chosen = root_.placements[order];
        choice.found = true;
        choice.orientation = chosen.orientation;
        choice.x = chosen.x;
        choice.y = chosen.y;
        return root_.masks(chosen, choice.masks);
    }

    // One (current, preview) pair left on the board ``columns``.
    struct Pair {
        int order = 0;
        double first = 0.0, second = 0.0;  // the clears' points
        double total = 0.0;                // first + (second + V), as best_preview
        Columns columns{};
        int lines = 0, drought = 0;
    };

    // The adjust with the best ``adjust_k_`` current placements (by their best pair's
    // points + V) each rescored through its best ``adjust_k_`` preview placements by
    // backup; the current placement of the highest rescored value is played. Every pair is
    // valued as best_preview does (its boards are copied out first: backup reuses ply_).
    // Returns false if no pair exists, leaving the ordinary search to decide.
    bool deep_adjust(const Position& position, int& pick) {
        const int start = position.start_level;
        pairs_.clear();
        for (int order = 0; order < static_cast<int>(root_.placements.size()); ++order) {
            const Reach& placement = root_.placements[order];
            const Settled settled = settle(position.columns, position.piece,
                                           placement.orientation, placement.x, placement.y);
            const int lines = position.lines + settled.cleared;
            const double first = clear_reward(settled.cleared, lines, start);
            const int level = level_for_lines(lines, start);
            ply_.run(settled.columns, position.next_piece, Flight{}, gravity_period(level),
                     gravity_rows(level, position.double_killscreen), position.interval, false);
            // The drought after both pieces, as in best_preview.
            const int drought = position.next_piece == I ? 0
                                : position.drought == 0 ? 1 : position.drought + 1;
            for (const Reach& second : ply_.placements) {
                const Settled both = settle(settled.columns, position.next_piece,
                                            second.orientation, second.x, second.y);
                const int after = lines + both.cleared;
                Pair pair;
                pair.order = order;
                pair.first = first;
                pair.second = clear_reward(both.cleared, after, start);
                pair.total = first + (pair.second +
                             value(both.columns, after, drought, position.next_piece, start));
                pair.columns = both.columns;
                pair.lines = after;
                pair.drought = drought;
                pairs_.push_back(pair);
            }
        }
        if (pairs_.empty()) {
            return false;
        }
        // Pairs of one current placement are contiguous. Sort them by total (ties in
        // enumeration order), then rank the placements by their best pair (ties: first).
        std::vector<std::pair<std::size_t, std::size_t>> ranges;  // [begin, end) per placement
        for (std::size_t i = 0; i < pairs_.size();) {
            std::size_t end = i;
            while (end < pairs_.size() && pairs_[end].order == pairs_[i].order) {
                ++end;
            }
            std::stable_sort(pairs_.begin() + i, pairs_.begin() + end,
                             [](const Pair& a, const Pair& b) { return a.total > b.total; });
            ranges.emplace_back(i, end);
            i = end;
        }
        std::stable_sort(ranges.begin(), ranges.end(), [this](const auto& a, const auto& b) {
            return pairs_[a.first].total > pairs_[b.first].total;
        });
        const std::size_t kept = std::min(ranges.size(), static_cast<std::size_t>(adjust_k_));
        Frontier frontier;
        const bool collect = use_frontier(position);
        double best_value = minus_infinity;
        pick = pairs_[ranges[0].first].order;
        for (std::size_t r = 0; r < kept; ++r) {
            const std::size_t end = std::min(ranges[r].second,
                                             ranges[r].first + static_cast<std::size_t>(adjust_k_));
            double value_of = minus_infinity;
            for (std::size_t i = ranges[r].first; i < end; ++i) {
                const Pair& pair = pairs_[i];
                const double native_backup =
                    backup(pair.columns, pair.lines, pair.drought, position.next_piece,
                           start, position.double_killscreen, position.interval);
                const double score = pair.first + (pair.second + native_backup);
                if (collect) {
                    add_frontier(frontier, pair.columns, pair.lines, pair.drought,
                                 position.next_piece, start, score, native_backup);
                }
                value_of = std::max(value_of, score);
            }
            if (collect) {
                frontier.groups.push_back({frontier.leaves.size(), 1.0});
            }
            if (value_of > best_value) {
                best_value = value_of;
                pick = pairs_[ranges[r].first].order;
            }
        }
        if (collect) {
            correct_frontier(frontier);
            std::size_t leaf = 0;
            best_value = minus_infinity;
            for (std::size_t r = 0; r < kept; ++r) {
                const double score = frontier_max(frontier, leaf, frontier.groups[r].end);
                if (score > best_value) {
                    best_value = score;
                    pick = pairs_[ranges[r].first].order;
                }
            }
        }
        return true;
    }

    // The search over the hand search's best ``prefilter_`` placements, in its order.
    bool search_prefiltered(const Position& position, Choice& choice) {
        if (!hand_.search(position, choice)) {
            return false;
        }
        if (!choice.found) {
            return true;
        }
        if (position.next_piece < 0) {
            hand_.commit_candidates(prefilter_, candidates_);
        } else {
            hand_.candidates(prefilter_, candidates_);
        }
        const int start = position.start_level;
        int best = -1;
        double best_total = minus_infinity;
        for (const Searcher::Candidate& candidate : candidates_) {
            const int lines = position.lines + candidate.cleared;
            double total = clear_reward(candidate.cleared, lines, start);
            if (position.next_piece < 0) {
                total += value(candidate.settled, lines, position.drought, position.piece, start);
            } else {
                total += best_preview(candidate.settled, lines, position);
            }
            if (best < 0 || total > best_total) {
                best = candidate.order;
                best_total = total;
            }
        }
        return best < 0 || hand_.choose(best, choice);
    }

    // The best preview placement on ``columns``: its points plus the value of what it
    // leaves (-inf if it has none).
    double best_preview(const Columns& columns, int lines, const Position& position) {
        const int start = position.start_level;
        const int level = level_for_lines(lines, start);
        ply_.run(columns, position.next_piece, Flight{}, gravity_period(level),
                 gravity_rows(level, position.double_killscreen), position.interval, false);
        // The drought after both pieces. With the preview known the agent's drought is 0
        // when either piece is an I, else it counts the current piece.
        const int drought = position.next_piece == I ? 0
                            : position.drought == 0 ? 1 : position.drought + 1;
        double best = minus_infinity;
        for (const Reach& placement : ply_.placements) {
            const Settled settled = settle(columns, position.next_piece, placement.orientation,
                                           placement.x, placement.y);
            const int after = lines + settled.cleared;
            const double total = clear_reward(settled.cleared, after, start) +
                                 value(settled.columns, after, drought, position.next_piece, start);
            best = std::max(best, total);
        }
        return best;
    }

    const ValueNetwork* net_;
    int line_cap_;
    FrontierValues frontier_values_ = nullptr;
    bool frontier_guarded_ = false;
    double frontier_limit_ = 0.0, frontier_weight_ = 1.0;
    const ValueNetwork* late_net_ = nullptr;  // Experiment 029
    int late_from_lines_ = 1 << 30;
    bool use_late_ = false;
    const ValueNetwork* mid_net_ = nullptr;  // Experiment 030
    int mid_from_lines_ = 1 << 30;
    bool use_mid_ = false;
    int lead_from_lines_ = 0, lead_to_lines_ = 0;
    double lead_beta_ = 0.0;
    bool use_lead_ = false;
    Searcher hand_{};
    int prefilter_ = 0;
    std::vector<Searcher::Candidate> candidates_;
    ReachSearch root_, ply_, ply2_, ply3_;
    int commit_level_ = 1 << 30, adjust_k_ = 0, adjust_max_level_ = 28;
    std::vector<Pair> pairs_;
    // Experiment 027
    struct Deep2Child {
        double first = 0.0;   // points + V, the ranking
        double points = 0.0;  // the clear's points
        Columns columns{};
        int lines = 0;
    };
    int deep2_level_ = 1 << 30, deep2_k_ = 0;
    std::vector<std::pair<double, int>> roots_;
    std::vector<Deep2Child> children_;
    // Experiment 035
    int deep3_level_ = 1 << 30, deep3_to_level_ = 1 << 30, deep3_roots_ = 0;
    int deep3_k_ = 0, deep3_k2_ = 0;
    std::vector<std::pair<double, int>> rescored_;
    std::vector<Deep2Child> children3_;
};

}  // namespace fallgorithm
