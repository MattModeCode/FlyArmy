// ./predict nodes.tsv rows.tsv > heldout.csv
#include "graph.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <unordered_map>
#include <vector>

namespace {
constexpr unsigned folds = 5;
constexpr double rho = 0.95;

// First SplitMix64 output with initial state equal to the unsigned root ID
// (no extra seed), arithmetic modulo 2^64. Both directions share one fold.
unsigned colour(uint64_t id) {
    uint64_t z = id + 0x9e3779b97f4a7c15ULL;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return (z ^ (z >> 31)) % folds;
}

using Counts = std::array<uint64_t, folds>;

// Unnormalised endpoint mass by colour. The mask includes diagonal dyads.
double masked_product(const Counts& a, const Counts& b, unsigned f) {
    double sum = 0;
    for (unsigned c = 0; c < folds; ++c)
        sum += double(a[c]) * b[(f + folds - c) % folds];
    return sum;
}

struct Mass {
    Counts by_colour{};
    uint64_t total = 0;
    void add(unsigned c, uint64_t degree) {
        by_colour[c] += degree;
        total += degree;
    }
};

uint64_t key(uint32_t a, uint32_t b) {
    return (uint64_t(a) << 32) | b;
}

void score_fold(const fly::Graph& g, const std::vector<unsigned>& colours,
                const Counts& sizes, unsigned f) {
    const size_t n = g.nodes.size();
    std::vector<unsigned char> train(g.edges.size());
    std::vector<uint64_t> out(n, 1), in(n, 1);
    std::unordered_map<uint32_t, uint64_t> weights;
    uint64_t m = 0;
    for (size_t k = 0; k < g.edges.size(); ++k) {
        const auto& e = g.edges[k];
        if (!e.w) throw std::runtime_error("expected positive pair weights");
        train[k] = (colours[e.u] + colours[e.v]) % folds != f;
        if (train[k]) {
            ++m;
            ++out[e.u];
            ++in[e.v];
            ++weights[e.w];
        }
    }
    if (!m) throw std::runtime_error("fold has no training pairs");

    // Conditional on an edge, add one pseudocount spread over all w >= 1
    // according to h(w) = 1/w - 1/(w+1). Share this code across levels.
    double weight_bits = 0;
    for (size_t k = 0; k < g.edges.size(); ++k) {
        if (train[k]) continue;
        const auto w = g.edges[k].w;
        const auto it = weights.find(w);
        const double count = it == weights.end() ? 0 : it->second;
        weight_bits += std::log2((m + 1.0) / (count + 1.0 / (w * (w + 1.0))));
    }

    Mass sources, targets;
    for (size_t i = 0; i < n; ++i) {
        sources.add(colours[i], out[i]);
        targets.add(colours[i], in[i]);
    }
    const auto test_dyads = uint64_t(masked_product(sizes, sizes, f));
    const double scale = m / 0.8;
    const double uniform = scale / n / n;
    const double degree = scale / (m + n) / (m + n);

    for (auto [level,cutoff] : fly::variants) {
        const bool grouped = level >= 2;
        const double background = degree * (grouped ? 1 - rho : 1);
        double intensity = level == 0 ? uniform * test_dyads :
            background * masked_product(sources.by_colour, targets.by_colour, f);

        fly::Groups groups;
        std::unordered_map<uint64_t, double> excess;
        if (grouped) {
            groups = fly::groups(g, train, level, cutoff);
            std::vector<Mass> a(1 + *std::max_element(groups.src.begin(), groups.src.end()));
            std::vector<Mass> b(1 + *std::max_element(groups.dst.begin(), groups.dst.end()));
            for (size_t i = 0; i < n; ++i) {
                a[groups.src[i]].add(colours[i], out[i]);
                b[groups.dst[i]].add(colours[i], in[i]);
            }
            for (size_t k = 0; k < g.edges.size(); ++k) {
                if (!train[k]) continue;
                const auto& e = g.edges[k];
                ++excess[key(groups.src[e.u], groups.dst[e.v])];
            }
            // Group totals A, B are (m+n) times smoothed group masses s, t.
            // Add scale * rho * (m_ab/m) * out_i/A * in_j/B only for
            // observed training blocks. Store the coefficient for positives.
            for (auto& entry : excess) {
                const auto& src = a[entry.first >> 32];
                const auto& dst = b[uint32_t(entry.first)];
                entry.second *= scale * rho / m / src.total / dst.total;
                intensity += entry.second * masked_product(src.by_colour, dst.by_colour, f);
            }
        }

        // Initially charge lambda nats for absence on every masked dyad.
        // Replace this by -log(1-exp(-lambda)) on each observed positive.
        double nats = intensity;
        for (size_t k = 0; k < g.edges.size(); ++k) {
            if (train[k]) continue;
            const auto& e = g.edges[k];
            double coeff = background;
            if (grouped) {
                const auto it = excess.find(key(groups.src[e.u], groups.dst[e.v]));
                if (it != excess.end()) coeff += it->second;
            }
            const double lambda = level == 0 ? uniform : coeff * out[e.u] * in[e.v];
            nats -= lambda + std::log(-std::expm1(-lambda));
        }
        const double bits = nats / std::log(2.0);
        const double total = bits + weight_bits;
        if (!std::isfinite(total) || bits < 0 || weight_bits < 0)
            throw std::runtime_error("invalid predictive loss");
        std::cout << level << ',' << cutoff << ',' << f << ',' << m << ',' << g.edges.size() - m
                  << ',' << test_dyads << ',' << intensity << ',' << bits << ','
                  << weight_bits << ',' << total << '\n';
    }
}
} // namespace

int main(int argc, char** argv) try {
    if (argc != 3) throw std::runtime_error("usage: predict nodes.tsv rows.tsv");
    const auto g = fly::read_graph(argv[1], argv[2]);
    Counts sizes{};
    std::vector<unsigned> colours;
    for (const auto& node : g.nodes) {
        colours.push_back(colour(node.id));
        ++sizes[colours.back()];
    }
    std::cout << std::setprecision(17)
              << "level,cutoff,fold,train_pairs,test_pairs,test_dyads,expected_intensity,"
                 "topology_bits,weight_bits,total_bits\n";
    for (unsigned f = 0; f < folds; ++f) score_fold(g, colours, sizes, f);
    return std::cout.flush() ? 0 : 1;
} catch (const std::exception& e) {
    std::cerr << "predict: " << e.what() << '\n';
    return 1;
}
