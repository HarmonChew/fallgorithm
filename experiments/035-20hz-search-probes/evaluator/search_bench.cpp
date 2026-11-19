// Batched-evaluator study for 035's search with v36's setting (see ../batched-evaluator.md).
//
// Drives one stored game frame by frame with its stored inputs (no search on most decisions),
// and on sampled decisions runs NetSearcher::search exactly as fn_deep3_game's agent does
// (v36: commit_level 18, adjust 8 x 8 to level 28, deep2 k 4 from 18, deep3 [29, 1000, 2,
// 2, 2]; early / mid (230) / late (320) networks). For each sampled decision it measures:
//
//   * the plain search's wall time, and a sampled (SIGPROF, 1 kHz CPU time) profile of it,
//     attributed afterwards to source files by addr2line (perf is not allowed here);
//   * the time inside the network forward, timed exactly (rdtsc around net_forward, which
//     this program interposes: net.cpp is compiled with -Dnet_forward=net_forward_impl);
//   * every network input of the decision, recorded; the same values from libtorch
//     (float32, dense, the exported weights) in batches of B, single-threaded, timed;
//   * parity: the search re-run with the torch values of each B returned in call order
//     (a call whose input differs from the recorded one, i.e. a changed tree, gets a torch
//     batch-1 value and is counted), and its choice compared with the plain search's;
//   * that the plain search's choice reproduces the stored inputs.
//
// The library sources are not modified: this file includes ../../../native/c_api.cpp.
// Optional --device cuda (needs a card; not run on this machine) moves the torch side.
#include "../../../native/c_api.cpp"

#include <dlfcn.h>
#include <signal.h>
#include <sys/time.h>
#include <ucontext.h>
#include <x86intrin.h>

#include <torch/torch.h>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <string>

namespace fallgorithm {
double net_forward_impl(const ValueNetwork& net, const Columns& columns, const double* features,
                        int band, int lines_left, int drought, int last);
}

using namespace fallgorithm;

namespace {

// ------------------------------------------------------------------ the net_forward hook

enum class Hook { pass, time, record, replay };
Hook hook = Hook::pass;
std::uint64_t hook_cycles = 0, hook_calls = 0;

struct Rec {
    const ValueNetwork* net;
    Columns columns;
    float features[18];
    std::int8_t band, last;
    std::int16_t lines_left, drought;
    float value;  // the C++ value
};
std::vector<Rec> recorded;
std::vector<float> replay_values;
std::size_t replay_at = 0, replay_diverged = 0;

float torch_one(const Rec& rec);  // below

Rec make_rec(const ValueNetwork& net, const Columns& columns, const double* features, int band,
             int lines_left, int drought, int last) {
    Rec rec;
    rec.net = &net;
    rec.columns = columns;
    for (int k = 0; k < 18; ++k) {
        rec.features[k] = static_cast<float>(features[k]);
    }
    rec.band = static_cast<std::int8_t>(band);
    rec.last = static_cast<std::int8_t>(last);
    rec.lines_left = static_cast<std::int16_t>(lines_left);
    rec.drought = static_cast<std::int16_t>(drought);
    rec.value = 0.0f;
    return rec;
}

bool same_input(const Rec& a, const Rec& b) {
    return a.net == b.net && a.columns == b.columns && a.band == b.band && a.last == b.last &&
           a.lines_left == b.lines_left && a.drought == b.drought;
}

}  // namespace

namespace fallgorithm {
double net_forward(const ValueNetwork& net, const Columns& columns, const double* features,
                   int band, int lines_left, int drought, int last) {
    switch (hook) {
        case Hook::pass:
            return net_forward_impl(net, columns, features, band, lines_left, drought, last);
        case Hook::time: {
            const std::uint64_t t0 = __rdtsc();
            const double v = net_forward_impl(net, columns, features, band, lines_left, drought, last);
            hook_cycles += __rdtsc() - t0;
            hook_calls += 1;
            return v;
        }
        case Hook::record: {
            Rec rec = make_rec(net, columns, features, band, lines_left, drought, last);
            const double v = net_forward_impl(net, columns, features, band, lines_left, drought, last);
            rec.value = static_cast<float>(v);
            recorded.push_back(rec);
            return v;
        }
        case Hook::replay: {
            const Rec rec = make_rec(net, columns, features, band, lines_left, drought, last);
            const std::size_t at = replay_at++;
            if (replay_diverged == 0 && at < recorded.size() && same_input(rec, recorded[at])) {
                return replay_values[at];
            }
            replay_diverged += 1;
            return torch_one(rec);
        }
    }
    return 0.0;
}
}  // namespace fallgorithm

namespace {

// ------------------------------------------------------------------ SIGPROF sampler

constexpr std::size_t max_samples = 4'000'000;
std::vector<std::uintptr_t> samples;
volatile sig_atomic_t sampling = 0;
volatile std::size_t sample_count = 0;

void on_prof(int, siginfo_t*, void* context) {
    if (!sampling || sample_count >= max_samples) {
        return;
    }
    const auto* uc = static_cast<const ucontext_t*>(context);
    samples[sample_count] = static_cast<std::uintptr_t>(uc->uc_mcontext.gregs[REG_RIP]);
    sample_count = sample_count + 1;
}

void start_sampler() {
    samples.assign(max_samples, 0);
    struct sigaction action {};
    action.sa_sigaction = on_prof;
    action.sa_flags = SA_SIGINFO | SA_RESTART;
    sigemptyset(&action.sa_mask);
    sigaction(SIGPROF, &action, nullptr);
    itimerval timer{};
    timer.it_interval.tv_usec = 1000;
    timer.it_value.tv_usec = 1000;
    setitimer(ITIMER_PROF, &timer, nullptr);
}

void stop_sampler() {
    itimerval timer{};
    setitimer(ITIMER_PROF, &timer, nullptr);
}

// ------------------------------------------------------------------ torch side

torch::Device device = torch::kCPU;

struct TorchNet {
    torch::Tensor w1, b1, w2t, b2, w3, b3;  // [231, h], [h], [h, h2], [h2], [h2, 1], [1]
};
std::map<const ValueNetwork*, TorchNet> torch_nets;

torch::Tensor from(const std::vector<float>& v, std::vector<std::int64_t> shape) {
    return torch::from_blob(const_cast<float*>(v.data()), shape, torch::kFloat32).clone().to(device);
}

void add_torch(const ValueNetwork& net) {
    TorchNet t;
    t.w1 = from(net.w1, {net_inputs, net.hidden});
    t.b1 = from(net.b1, {net.hidden});
    t.w2t = from(net.w2t, {net.hidden, net.hidden2});
    t.b2 = from(net.b2, {net.hidden2});
    t.w3 = from(net.w3, {net.hidden2, 1});
    std::vector<float> b3{net.b3};
    t.b3 = from(b3, {1});
    torch_nets[&net] = t;
}

// net_forward's 231 inputs for one record (net.cpp: a filled visible cell at bit ``row``
// of column ``column`` (after the hidden rows) is input row * width + column).
void fill_row(const Rec& rec, float* x) {
    std::memset(x, 0, sizeof(float) * net_inputs);
    for (int column = 0; column < width; ++column) {
        std::uint32_t visible = rec.columns[column] >> hidden_rows;
        while (visible) {
            const int row = std::countr_zero(visible);
            visible &= visible - 1;
            x[row * width + column] = 1.0f;
        }
    }
    int at = net_cells;
    for (int k = 0; k < 18; ++k) {
        x[at + k] = rec.features[k];
    }
    at += 18;
    x[at + rec.band] = 1.0f;
    at += 4;
    x[at] = static_cast<float>(rec.lines_left) / 100.0f;
    x[at + 1] = static_cast<float>(rec.drought);
    if (rec.last >= 0) {
        x[at + 2 + rec.last] = 1.0f;
    }
}

torch::Tensor forward(const TorchNet& t, const torch::Tensor& x) {
    torch::NoGradGuard no_grad;
    auto h = torch::addmm(t.b1, x, t.w1).relu_();
    auto h2 = torch::addmm(t.b2, h, t.w2t).relu_();
    return torch::addmm(t.b3, h2, t.w3);
}

float torch_one(const Rec& rec) {
    std::vector<float> x(net_inputs);
    fill_row(rec, x.data());
    auto in = torch::from_blob(x.data(), {1, net_inputs}, torch::kFloat32).to(device);
    return forward(torch_nets.at(rec.net), in).to(torch::kCPU).item<float>();
}

double seconds_since(std::chrono::steady_clock::time_point t0) {
    return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
}

// All recorded values through torch in batches of ``batch``: the values, the time spent
// building inputs and the time in the forward (including the copy to and from the device).
struct TorchRun {
    std::vector<float> values;
    double build_s = 0.0, forward_s = 0.0;
};
TorchRun torch_all(std::size_t batch) {
    TorchRun run;
    run.values.resize(recorded.size());
    std::vector<float> x;
    auto pinned = torch::Tensor();
    for (std::size_t a = 0; a < recorded.size(); a += batch) {
        const std::size_t n = std::min(batch, recorded.size() - a);
        auto t0 = std::chrono::steady_clock::now();
        x.resize(n * net_inputs);
        for (std::size_t i = 0; i < n; ++i) {
            fill_row(recorded[a + i], &x[i * net_inputs]);
        }
        run.build_s += seconds_since(t0);
        t0 = std::chrono::steady_clock::now();
        auto in = torch::from_blob(x.data(), {static_cast<std::int64_t>(n), net_inputs},
                                   torch::kFloat32).to(device);
        auto out = forward(torch_nets.at(recorded[a].net), in).to(torch::kCPU).contiguous();
        const float* o = out.data_ptr<float>();
        std::memcpy(&run.values[a], o, n * sizeof(float));
        run.forward_s += seconds_since(t0);
    }
    return run;
}

// ------------------------------------------------------------------ the driven game

std::vector<std::uint8_t> read_file(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return std::vector<std::uint8_t>(std::istreambuf_iterator<char>(in), {});
}

struct Controller {
    const std::vector<std::uint8_t>* stored = nullptr;
    const std::vector<std::uint8_t>* played = nullptr;  // play_game's inputs so far
    NetSearcher* searcher = nullptr;
    int stride = 25, offset = 0, reaction = 18;
    long decision = 0, piece = -1;
    std::vector<std::size_t> batches;
    bool parity = true;
    std::FILE* out = nullptr;
    int seed = 0;
    double ns_per_cycle = 0.0;
};

std::string choice_string(const Choice& c) {
    std::ostringstream s;
    s << "[" << c.found << "," << c.orientation << "," << c.x << "," << c.y << "]";
    return s.str();
}

bool same_choice(const Choice& a, const Choice& b) {
    return a.found == b.found && (!a.found || (a.orientation == b.orientation && a.x == b.x &&
                                               a.y == b.y));
}

void measure(Controller& ctl, const Position& position, std::size_t frame) {
    NetSearcher& s = *ctl.searcher;
    const bool adjust = position.next_piece >= 0;
    // 1. record (warms the caches; the reference choice)
    hook = Hook::record;
    recorded.clear();
    Choice reference;
    s.search(position, reference);
    // the reference reproduces the stored inputs (a commit's masks only until the adjust)
    std::size_t compare = reference.found ? reference.masks.size() : 0;
    if (!adjust) {
        compare = std::min<std::size_t>(compare, static_cast<std::size_t>(ctl.reaction));
    }
    bool stored_match = reference.found;
    for (std::size_t i = 0; i < compare && frame + i < ctl.stored->size(); ++i) {
        stored_match = stored_match && reference.masks[i] == (*ctl.stored)[frame + i];
    }
    // 2. the plain search, timed and sampled (best of two)
    hook = Hook::pass;
    double plain_s = 1e30;
    const std::size_t samples_before = sample_count;
    for (int rep = 0; rep < 2; ++rep) {
        Choice c;
        sampling = rep == 1;
        const auto t0 = std::chrono::steady_clock::now();
        s.search(position, c);
        plain_s = std::min(plain_s, seconds_since(t0));
        sampling = 0;
    }
    const std::size_t samples_taken = sample_count - samples_before;
    // 3. the forward timed exactly
    hook = Hook::time;
    hook_cycles = hook_calls = 0;
    std::uint64_t search_cycles = __rdtsc();
    {
        Choice c;
        s.search(position, c);
    }
    search_cycles = __rdtsc() - search_cycles;
    const double net_s = hook_cycles * ctl.ns_per_cycle * 1e-9;
    const double timed_search_s = search_cycles * ctl.ns_per_cycle * 1e-9;
    // the C++ forward alone over the recorded inputs (no search around it)
    double cpp_alone_s = 0.0;
    {
        volatile double sink = 0.0;
        const auto t0 = std::chrono::steady_clock::now();
        for (const Rec& rec : recorded) {
            double f[18];
            for (int k = 0; k < 18; ++k) {
                f[k] = rec.features[k];
            }
            sink = sink + net_forward_impl(*rec.net, rec.columns, f, rec.band, rec.lines_left,
                                           rec.drought, rec.last);
        }
        cpp_alone_s = seconds_since(t0);
    }
    hook = Hook::pass;
    std::fprintf(ctl.out,
                 "{\"seed\":%d,\"decision\":%ld,\"piece\":%ld,\"frame\":%zu,\"kind\":\"%s\","
                 "\"level\":%d,\"lines\":%d,\"evals\":%zu,\"plain_s\":%.6f,\"timed_search_s\":%.6f,"
                 "\"net_s\":%.6f,\"cpp_alone_s\":%.6f,\"samples\":%zu,\"choice\":%s,"
                 "\"stored_match\":%s,\"torch\":[",
                 ctl.seed, ctl.decision, ctl.piece, frame, adjust ? "adjust" : "commit",
                 position.level, position.lines, recorded.size(), plain_s, timed_search_s, net_s,
                 cpp_alone_s, samples_taken, choice_string(reference).c_str(),
                 stored_match ? "true" : "false");
    // 4. torch in batches; 5. parity
    std::vector<float> first_values;
    for (std::size_t b = 0; b < ctl.batches.size(); ++b) {
        const std::size_t batch = ctl.batches[b];
        TorchRun best;
        best.build_s = best.forward_s = 1e30;
        for (int rep = 0; rep < (batch == 1 ? 1 : 2); ++rep) {
            TorchRun run = torch_all(batch);
            if (run.build_s + run.forward_s < best.build_s + best.forward_s) {
                best = std::move(run);
            }
        }
        double max_diff = 0.0;
        for (std::size_t i = 0; i < recorded.size(); ++i) {
            max_diff = std::max(max_diff, std::abs(double(best.values[i]) - recorded[i].value));
        }
        bool same_as_first = true;
        if (b == 0) {
            first_values = best.values;
        } else {
            same_as_first = best.values == first_values;
        }
        std::string parity = "null";
        if (ctl.parity) {
            hook = Hook::replay;
            replay_values = best.values;
            replay_at = replay_diverged = 0;
            Choice c;
            s.search(position, c);
            hook = Hook::pass;
            std::ostringstream p;
            p << "{\"same_choice\":" << (same_choice(c, reference) ? "true" : "false")
              << ",\"diverged_calls\":" << replay_diverged << ",\"calls\":" << replay_at
              << ",\"choice\":" << choice_string(c) << "}";
            parity = p.str();
        }
        std::fprintf(ctl.out,
                     "%s{\"batch\":%zu,\"build_s\":%.6f,\"forward_s\":%.6f,\"max_abs_diff\":%.9g,"
                     "\"bitwise_same_as_first_batch\":%s,\"parity\":%s}",
                     b ? "," : "", batch, best.build_s, best.forward_s, max_diff,
                     same_as_first ? "true" : "false", parity.c_str());
    }
    std::fprintf(ctl.out, "]}\n");
    std::fflush(ctl.out);
}

// fn_deep3_game's agent's searcher on sampled decisions; the stored masks otherwise (and
// after a measurement too, so the game always follows the stored line).
class DrivenSearcher {
public:
    explicit DrivenSearcher(Controller* ctl) : ctl_(ctl) {}

    bool search(const Position& position, Choice& choice) {
        Controller& ctl = *ctl_;
        const std::size_t frame = ctl.played->size();
        if (position.next_piece < 0) {
            ctl.piece += 1;
        }
        if (ctl.piece % ctl.stride == ctl.offset) {
            measure(ctl, position, frame);
        }
        ctl.decision += 1;
        choice = Choice{};
        choice.found = true;
        const std::size_t end = std::min(ctl.stored->size(), frame + 4000);
        choice.masks.assign(ctl.stored->begin() + static_cast<long>(frame),
                            ctl.stored->begin() + static_cast<long>(end));
        return true;
    }
    bool random_choice(std::uint64_t, Choice&) { return false; }

private:
    Controller* ctl_;
};

}  // namespace

int main(int argc, char** argv) {
    std::map<std::string, std::string> args;
    for (int i = 1; i + 1 < argc; i += 2) {
        args[argv[i]] = argv[i + 1];
    }
    for (const char* key : {"--early", "--mid", "--late", "--seed", "--inputs", "--out"}) {
        if (!args.count(key)) {
            std::fprintf(stderr, "missing %s\n", key);
            return 2;
        }
    }
    torch::set_num_threads(args.count("--threads") ? std::stoi(args["--threads"]) : 1);
    if (args.count("--device") && args["--device"] == "cuda") {
        device = torch::Device(torch::kCUDA);
    }
    auto load = [](const std::string& path, ValueNetwork& net) {
        const auto bytes = read_file(path);
        return net.load(bytes.data(), bytes.size());
    };
    ValueNetwork early, mid, late;
    if (!load(args["--early"], early) || !load(args["--mid"], mid) || !load(args["--late"], late)) {
        std::fprintf(stderr, "bad network\n");
        return 2;
    }
    add_torch(early);
    add_torch(mid);
    add_torch(late);
    const auto stored = read_file(args["--inputs"]);

    // v36 (decision.json, 035's search_for_036, 036's LATE_FROM / MID_FROM)
    const int line_cap = 430, interval = 3, reaction = 18;
    NetSearcher net_searcher(&early, line_cap);
    net_searcher.set_deep(18, 8, 28);
    net_searcher.set_deep2(18, 4);
    net_searcher.set_deep3(29, 1000, 2, 2, 2);
    net_searcher.set_late_net(&late, 320);
    net_searcher.set_mid_net(&mid, 230);

    Controller ctl;
    ctl.stored = &stored;
    ctl.searcher = &net_searcher;
    ctl.seed = std::stoi(args["--seed"]);
    ctl.reaction = reaction;
    if (args.count("--stride")) ctl.stride = std::stoi(args["--stride"]);
    if (args.count("--offset")) ctl.offset = std::stoi(args["--offset"]);
    if (args.count("--parity")) ctl.parity = args["--parity"] != "0";
    std::stringstream bs(args.count("--batches") ? args["--batches"] : "1,16,64,256,1024,4096");
    for (std::string item; std::getline(bs, item, ',');) {
        ctl.batches.push_back(std::stoul(item));
    }
    ctl.out = std::fopen(args["--out"].c_str(), "w");
    {  // rdtsc calibration
        const auto t0 = std::chrono::steady_clock::now();
        const std::uint64_t c0 = __rdtsc();
        while (seconds_since(t0) < 0.2) {
        }
        ctl.ns_per_cycle = seconds_since(t0) * 1e9 / double(__rdtsc() - c0);
    }

    blocks::Config config;
    if (!make_config("classic_ntsc_double_killscreen", "endless", 18, 0, ctl.seed, config)) {
        return 2;
    }
    blocks::Game game(config);
    BasicAgent<DrivenSearcher> agent(DrivenSearcher(&ctl), interval, reaction);
    std::vector<std::uint8_t> played;
    ctl.played = &played;
    start_sampler();
    GameResult result;
    // play_game reads its own inputs vector; it is ``played`` (ctl.played points at it)
    const bool ok = play_game(game, agent, line_cap, 150000, played, result);
    stop_sampler();
    const bool replayed = ok && played == stored;
    std::fprintf(stderr, "seed %d: replayed stored inputs %s, score %llu, lines %d, decisions %ld\n",
                 ctl.seed, replayed ? "yes" : "NO", (unsigned long long)result.score,
                 result.lines, ctl.decision);
    std::fprintf(ctl.out, "{\"game\":{\"seed\":%d,\"replayed\":%s,\"score\":%llu,\"lines\":%d,"
                          "\"decisions\":%ld,\"pieces\":%ld,\"ns_per_cycle\":%.6f}}\n",
                 ctl.seed, replayed ? "true" : "false", (unsigned long long)result.score,
                 result.lines, ctl.decision, ctl.piece + 1, ctl.ns_per_cycle);
    std::fclose(ctl.out);

    // samples: address -> count, with the module they fall in
    std::map<std::uintptr_t, std::size_t> counts;
    for (std::size_t i = 0; i < sample_count; ++i) {
        counts[samples[i]] += 1;
    }
    std::ofstream prof(args["--out"] + ".samples");
    for (const auto& [address, count] : counts) {
        Dl_info info{};
        std::uintptr_t offset = address;
        std::string module = "?";
        if (dladdr(reinterpret_cast<void*>(address), &info) && info.dli_fname) {
            module = info.dli_fname;
            offset = address - reinterpret_cast<std::uintptr_t>(info.dli_fbase);
        }
        prof << module << " " << std::hex << "0x" << offset << std::dec << " " << count << "\n";
    }
    return replayed ? 0 : 1;
}
