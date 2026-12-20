// Export female-only sufficient statistics. No male data or paths in this step.
#include "archive.hpp"
#include <iostream>
#include <unordered_map>

namespace fly {
using Matrix = std::unordered_map<U64,U32>;
using GroupSet = std::array<Groups,4>;  // broad control, type, side, dominant region

struct Layer {
    U64 pairs=0, synapses=0;
    std::map<U32,U32> weights;
    std::array<Matrix,4> blocks;

    void add(U32 u, U32 v, U32 w, const GroupSet& groups) {
        if (!w) return;
        ++pairs; synapses+=w; ++weights[w];
        for (size_t j=0; j<groups.size(); ++j)
            ++blocks[j][(U64(groups[j].src[u])<<32) | groups[j].dst[v]];
    }
    void write(std::ostream& f) const {
        check(pairs>0,"empty female region");
        f<<pairs<<'\t'<<synapses<<'\t'<<weights.size()<<'\n';
        for (auto [w,k]:weights) f<<w<<'\t'<<k<<'\n';
        for (auto& matrix:blocks) {
            f<<matrix.size()<<'\n';
            vector<std::pair<U64,U32>> sorted(matrix.begin(),matrix.end());
            std::sort(sorted.begin(),sorted.end());
            for (auto [k,c]:sorted) f<<(k>>32)<<'\t'<<U32(k)<<'\t'<<c<<'\n';
        }
    }
};

// Reuse the transmitted degree and membership frames of the original files.
// Never derive dominant regions or endpoint propensities from the target.
void fit(const string& dir) {
    auto g=read_graph(dir+"/nodes.tsv",dir+"/rows.tsv");
    U32 n=g.nodes.size(), m=g.edges.size();
    GroupSet sets;
    Row dout(n),din(n),fine(n),coarse(n);
    for (auto& e:g.edges) { ++dout[e.u]; ++din[e.v]; }
    for (U32 level=2; level<=4; ++level) {
        Bytes bytes=load(dir+"/archives/m"+std::to_string(level)+".fly");
        Reader r{bytes};
        check(r.get()==magic && r.get()==n && r.get()==m && r.get(1)==level && r.get(1)==16,
              "incompatible female archive");
        auto ids=r.frame(), degrees=r.frame(), labels=r.frame();
        Reader id{ids}, deg{degrees}, lab{labels};
        U64 root=0;
        for (U32 i=0;i<n;++i) {
            root+=i?id.gamma():id.get(8);
            check(root==g.nodes[i].id,"misaligned archive IDs");
        }
        check(get_vector(deg,n)==dout && get_vector(deg,n)==din,"misaligned degrees");
        auto& h=sets[level-1];
        h.src=get_vector(lab,n);
        h.dst=level==4?get_vector(lab,n):h.src;
        id.finish(); deg.finish(); lab.finish();
    }
    std::ifstream link(dir+"/female-tags.tsv"), lookup(dir+"/panel.tsv");
    for (U32 i=0;i<n;++i) {
        U64 id;
        check((link>>id>>fine[i]>>coarse[i]) && id==g.nodes[i].id && fine[i] && coarse[i],
              "invalid female projection keys");
    }
    sets[0]={coarse,coarse};
    Row index(128), family(128);
    U32 old, layer, part, count=3;
    while (lookup>>old>>layer>>part) {
        check(old<128 && !index[old] && layer==count && (part==1 || part==2),"bad ROI mapping");
        index[old]=layer; family[old]=part; ++count;
    }
    check(lookup.eof() && count>3,"missing ROI mapping");
    vector<Layer> layers(count);
    size_t k=0;
    for (auto& e:g.edges) {
        U32 w[3]={};
        while (k<g.regions.size() && g.regions[k].u==e.u && g.regions[k].v==e.v) {
            auto& r=g.regions[k++];
            if (!index[r.r] || r.u==r.v) continue;
            layers[index[r.r]].add(r.u,r.v,r.w,sets);
            w[family[r.r]]+=r.w;
            w[0]+=r.w;
        }
        for (int j=0;j<3;++j) layers[j].add(e.u,e.v,w[j],sets);
    }
    std::ofstream f(dir+"/frozen.tsv"), stats(dir+"/female-counts.tsv");
    f<<n<<'\t'<<m<<'\t'<<count<<'\n';
    for (U32 i=0;i<n;++i) {
        f<<fine[i]<<'\t'<<coarse[i]<<'\t'<<dout[i]<<'\t'<<din[i];
        for (int j=1;j<4;++j) f<<'\t'<<sets[j].src[i]<<'\t'<<sets[j].dst[i];
        f<<'\n';
    }
    for (auto& l:layers) {
        l.write(f);
        stats<<l.pairs<<'\t'<<l.synapses<<'\n';
    }
    check(f.flush() && stats.flush(),"failed writing frozen model");
}
} // namespace fly

int main(int argc,char** argv) try {
    fly::check(argc==2,"usage: transfer_fit work");
    fly::fit(argv[1]);
    return 0;
} catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
