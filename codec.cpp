#include "topology.hpp"
#include <iostream>
#include <cmath>
#include <iomanip>
#include <sstream>

namespace fly {
using std::string;
const U32 magic=0x31594c46; // FLY1
enum Frame { IDS, DEGREES, LABELS, BLOCKS, HIST, TOPOLOGY, WEIGHTS, END };

Bytes load(const string& file) {
    std::ifstream f(file,std::ios::binary|std::ios::ate);
    auto len=f.tellg();
    check(len>=0 && len<(1ll<<31), "invalid file size");
    Bytes data(len);
    f.seekg(0);
    f.read(reinterpret_cast<char*>(data.data()),len);
    check(bool(f),"read failed");
    return data;
}

// Check the achieved topology cost against the ideal count-only
// negative log probability of this graph under the two-stage urn model.
double ideal(const Model& model) {
    double cost=0;
    for (const Row& row:model.counts) {
        cost+=std::lgamma(1.0+std::accumulate(row.begin(),row.end(),U64(0)));
        for (auto c:row) cost-=std::lgamma(1.0+c);
    }
    for (const Row& row:model.vertices) {
        U64 sum=0;
        for (auto v:row) sum+=model.in[v];
        cost+=std::lgamma(1.0+sum);
    }
    for (auto d:model.in) cost-=std::lgamma(1.0+d);
    for (auto d:model.out) cost-=std::lgamma(1.0+d);
    return cost/std::log(2.);
}

void encode(const Graph& g, const string& names, const string& dir) {
    U32 n=g.nodes.size(), m=g.edges.size();
    std::array<Writer,END> frames;
    frames[IDS].put(g.nodes[0].id,8);
    for (size_t j=1; j<n; ++j) frames[IDS].gamma(g.nodes[j].id-g.nodes[j-1].id);
    Row out(n), in(n), weights;
    weights.reserve(m);
    for (auto& e:g.edges) {
        ++out[e.u]; ++in[e.v]; weights.push_back(e.w);
    }
    Histogram h(weights);
    h.write(frames[HIST]);
    frames[WEIGHTS].data=h.encode(weights);

    // Optional supplement: two dictionary lines, then region/last flag
    // and transmitter bytes. Omit the last weight of each pair by subtraction.
    Writer extra;
    extra.data=load(names);
    for (size_t j=0; j<g.regions.size(); ++j) {
        auto& r=g.regions[j];
        bool last=j+1==g.regions.size() || r.u!=g.regions[j+1].u || r.v!=g.regions[j+1].v;
        extra.put(r.r+128*last,1); extra.put(r.nt,1);
        if (!last) extra.put(r.w,2);
    }
    extra.save(dir+"/extra.bin");

    std::cout<<"file,level,cutoff,source_groups,target_groups,occupied_blocks,header_bits,id_bits,"
                "degree_bits,label_bits,block_bits,histogram_bits,topology_bits,weight_bits,"
                "rule_bits,residual_bits,total_bits,ideal_topology_bits\n";
    vector<unsigned char> all(m,1);
    for (auto [level,cutoff]:variants) {
        for (int f:{DEGREES,LABELS,BLOCKS}) frames[f]=Writer{};
        auto labels=groups(g,all,level,cutoff);
        U32 a=size_of(labels.src), b=size_of(labels.dst);
        size_t occupied=1;
        double target=0;
        if (!level) {
            double p=double(m)/(U64(n)*n);
            if (p<1) target=-double(m)*std::log2(p)-(U64(n)*n-m)*std::log2(1-p);
            frames[TOPOLOGY].data=Null(n,m).encode(g.edges);
        }
        else {
            put_vector(frames[DEGREES],out); put_vector(frames[DEGREES],in);
            if (level>=2) put_vector(frames[LABELS],labels.src);
            if (level>=4) put_vector(frames[LABELS],labels.dst);
            Model model(std::move(labels),out,in);
            occupied=model.fit(g.edges,frames[BLOCKS],level>=2);
            target=ideal(model);
            frames[TOPOLOGY].data=model.encode(g.edges);
        }
        Writer file;
        file.put(magic); file.put(n); file.put(m); file.put(level,1); file.put(cutoff,1);
        size_t header=8*(file.data.size()+4*END);
        size_t rules=header;
        string filename="m"+std::to_string(level)+(cutoff==1?"-fine":cutoff==0?"-region":"")+".fly";
        std::cout<<filename<<','<<level<<','<<cutoff<<','<<a<<','<<b<<','<<occupied<<','<<header;
        for (int f=0; f<END; ++f) {
            size_t bits=8*frames[f].data.size();
            file.frame(frames[f].data);
            if (f>=DEGREES && f<=HIST) rules+=bits;
            std::cout<<','<<bits;
        }
        file.save(dir+"/"+filename);
        auto total=8*file.data.size();
        std::cout<<','<<rules<<','<<total-rules<<','<<total<<','<<std::fixed<<std::setprecision(3)<<target<<std::endl;
    }
}

vector<string> dictionary(std::ifstream& f) {
    string line,v;
    check(bool(std::getline(f,line)), "invalid supplement");
    std::istringstream s(line);
    vector<string> dict;
    while (std::getline(s,v,'\t')) dict.push_back(v);
    return dict;
}

void decode(char** argv, bool regional) {
    Bytes bytes=load(argv[2]);
    Reader r{bytes};
    check(r.get()==magic,"bad file signature");
    U32 n=r.get(), m=r.get(), level=r.get(1), cutoff=r.get(1);
    check(n && n<(1u<<24) && m && m<(1u<<30) && m<=U64(n)*n && level<=4 &&
          (cutoff==16 || cutoff==1 || cutoff==0),"bad header");
    std::array<Bytes,END> f;
    for (auto& b:f) b=r.frame();
    r.finish();
    Reader ids{f[IDS]}, deg{f[DEGREES]}, lab{f[LABELS]}, tab{f[BLOCKS]}, hist{f[HIST]};
    vector<U64> root(n);
    root[0]=ids.get(8);
    for (U32 j=1; j<n; ++j) {
        root[j]=root[j-1]+ids.gamma();
        check(root[j]>root[j-1],"ID overflow");
    }
    ids.finish();
    vector<Edge> edges(m);
    if (!level) Null(n,m).decode(f[TOPOLOGY],edges);
    else {
        Row out=get_vector(deg,n), in=get_vector(deg,n);
        check(std::accumulate(out.begin(),out.end(),U64(0))==m &&
              std::accumulate(in.begin(),in.end(),U64(0))==m,"wrong degree total");
        Groups groups{Row(n),Row(n)};
        if (level>=2) groups.src=get_vector(lab,n);
        groups.dst=level>=4?get_vector(lab,n):groups.src;
        Model model(std::move(groups),std::move(out),std::move(in));
        model.read(tab,m,level>=2);
        model.decode(f[TOPOLOGY],edges);
    }
    deg.finish(); lab.finish(); tab.finish();
    Histogram h(hist,m,65535);
    hist.finish();
    auto weights=h.decode(f[WEIGHTS]);

    std::ofstream nodes(argv[3]), pairs(argv[4]), rows;
    for (auto id:root) nodes<<id<<'\n';
    std::ifstream extra;
    vector<string> regions, nt;
    if (regional) {
        extra.open(argv[5],std::ios::binary);
        rows.open(argv[6]);
        regions=dictionary(extra); nt=dictionary(extra);
    }
    for (U32 j=0; j<m; ++j) {
        U64 pre=root[edges[j].u], post=root[edges[j].v];
        U32 w=weights[j];
        check(w>0,"zero weight");
        pairs<<pre<<'\t'<<post<<'\t'<<w<<'\n';
        if (!regional) continue;
        while (w) {
            int tag=extra.get(), transmitter=extra.get();
            bool last=tag&128;
            U32 count=w;
            if (!last) {
                U32 low=extra.get(), high=extra.get();
                count=low+(high<<8);
                check(count && count<w,"bad regional count");
            }
            check(bool(extra),"truncated supplement");
            rows<<pre<<'\t'<<post<<'\t'<<regions.at(tag&127)<<'\t'<<count<<'\t'<<nt.at(transmitter)<<'\n';
            w-=count;
        }
    }
    if (regional) check(rows.flush() && extra.peek()==EOF,"invalid regional output or surplus data");
    check(nodes.flush() && pairs.flush(),"cannot write output");
}
} // namespace fly

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    if (argc==6 && std::string(argv[1])=="encode")
        fly::encode(fly::read_graph(argv[2],argv[3]),argv[4],argv[5]);
    else if ((argc==5 || argc==7) && std::string(argv[1])=="decode")
        fly::decode(argv,argc==7);
    else throw std::runtime_error("usage: codec encode nodes.tsv rows.tsv names.tsv directory\n"
                                  "       codec decode input.fly ids.tsv pairs.tsv [extra.bin rows.tsv]");
    return 0;
} catch (const std::exception& error) {
    std::cerr<<"codec: "<<error.what()<<'\n';
    return 1;
}
