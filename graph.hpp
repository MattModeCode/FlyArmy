#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <map>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace fly {
using std::uint32_t;
using std::uint64_t;
using std::vector;
inline void check(bool ok, const char* msg) {
    if (!ok) throw std::runtime_error(msg);
}
struct Node { uint64_t id; uint32_t type, cls, side; };
struct Edge { uint32_t u, v, w; };
struct Record { uint32_t u, v, r, w, nt; };
struct Graph {
    vector<Node> nodes;
    vector<Edge> edges;
    vector<Record> regions;
};
struct Groups { vector<uint32_t> src, dst; };

inline Graph read_graph(const std::string& node_path, const std::string& row_path) {
    Graph g;
    std::ifstream nodes(node_path), rows(row_path);
    check(nodes && rows, "cannot open input");
    Node n{};
    while (nodes >> std::ws && !nodes.eof()) {
        check(bool(nodes >> n.id >> n.type >> n.cls >> n.side), "invalid node row");
        check(g.nodes.empty() || g.nodes.back().id < n.id, "unordered node IDs");
        g.nodes.push_back(n);
    }
    check(!g.nodes.empty() && g.nodes.size() < (1u << 24), "invalid node count");
    Record x{};
    while (rows >> std::ws && !rows.eof()) {
        check(bool(rows >> x.u >> x.v >> x.r >> x.w >> x.nt), "invalid regional row");
        check(x.u < g.nodes.size() && x.v < g.nodes.size() && x.w && x.w <= 65535
              && x.r < 128 && x.nt < 256, "row out of range");
        if (!g.regions.empty()) {
            auto& last = g.regions.back();
            check(std::tie(last.u,last.v,last.r) < std::tie(x.u,x.v,x.r), "duplicate or unordered row");
        }
        if (g.edges.empty() || x.u != g.edges.back().u || x.v != g.edges.back().v)
            g.edges.push_back({x.u,x.v,0});
        g.edges.back().w += x.w;
        check(g.edges.back().w <= 65535, "weight too large");
        g.regions.push_back(x);
    }
    check(!g.edges.empty() && g.edges.size() < (1u << 30), "invalid pair count");
    return g;
}

// Cutoff 0 is a control that omits all curated neuron labels.
struct Variant { int level; uint32_t cutoff; };
inline constexpr Variant variants[] = {
    {0,16},{1,16},{2,16},{3,16},{4,16},{2,1},{3,1},{4,1},{4,0}
};

// Separate partitions for output and input roles. Each partition is sent
// explicitly as integer membership; the decoder needs no external labels.
inline Groups groups(const Graph& g, const vector<unsigned char>& train, int level, unsigned cutoff) {
    size_t n = g.nodes.size();
    Groups h{vector<uint32_t>(n),vector<uint32_t>(n)};
    if (level < 2) return h;
    std::map<uint32_t,unsigned> counts;
    for (auto& v : g.nodes) ++counts[v.type];
    vector<uint32_t> out(n), in(n);
    if (level >= 4) {
        check(train.size() == g.edges.size(), "bad training mask");
        size_t k = 1;
        for (auto& x : g.regions) k = std::max(k, size_t(x.r)+1);
        vector<uint32_t> o(n*k), i(n*k);
        size_t j = 0;
        for (auto& x : g.regions) {
            if (g.edges[j].u != x.u || g.edges[j].v != x.v) ++j;
            if (train[j]) {
                o[x.u*k+x.r] += x.w;
                i[x.v*k+x.r] += x.w;
            }
        }
        auto dominant = [k](const uint32_t* a) {
            auto p = std::max_element(a,a+k); // smallest region index wins ties
            return *p ? uint32_t(p-a+1) : 0u;
        };
        for (size_t v=0; v<n; ++v) {
            out[v] = dominant(o.data()+v*k);
            in[v] = dominant(i.data()+v*k);
        }
    }
    using Key = std::array<uint32_t,4>;
    std::map<Key,uint32_t> source, target;
    for (size_t v=0; v<n; ++v) {
        auto a = g.nodes[v];
        if (!cutoff) a.type=a.cls=a.side=0;
        bool common = a.type && counts[a.type] >= cutoff;
        uint32_t t = common ? a.type : 0, c = common ? 0 : a.cls;
        uint32_t s = level >= 3 ? a.side : 0;
        h.src[v] = source.emplace(Key{t,c,s,out[v]},source.size()).first->second;
        h.dst[v] = target.emplace(Key{t,c,s,in[v]},target.size()).first->second;
    }
    return h;
}
} // namespace fly
