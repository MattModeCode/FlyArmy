// ./transfer_score frozen.tsv male-tags.tsv male-rows.tsv > transfer_raw.csv
#include "graph.hpp"
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <unordered_map>

namespace {
using namespace fly;
using Key = uint32_t;
using Rates = std::array<double,6>;
constexpr const char* names[] = {"uniform","coarse","degree","type","side","region"};
using Mass = std::unordered_map<Key,double>;
using Profile = vector<std::pair<Key,double>>;

// Models 1..5 all have the same bilinear form before mixing. Coarse
// uses unit endpoint mass and degree has a single block containing all pairs.
struct Donor {
    uint64_t size = 0;
    std::array<uint64_t,2> population{};
    std::array<Profile,6> out, in;
};
using Registry = std::unordered_map<Key,Donor>;
struct Cell { Donor *coarse, *fine; };
struct Totals {
    uint64_t nodes = 0;
    Mass out, in;
};

void normalize(Profile& p, uint64_t n, const Mass& denominator) {
    std::sort(p.begin(),p.end());
    size_t used = 0;
    for (auto [group,value] : p) {
        if (used && p[used-1].first == group) p[used-1].second += value;
        else p[used++] = {group,value};
    }
    p.resize(used);
    for (auto& [group,value] : p) value /= n * denominator.at(group);
}

uint64_t dyads(uint64_t n) { return n ? n*(n-1) : 0; }

struct Cohort {
    Registry coarse, fine;
    std::array<uint64_t,2> nodes{};
    std::array<std::array<Totals,6>,2> totals;

    void read(std::istream& frozen, std::istream& tags, uint64_t n, uint64_t m,
              vector<Cell>& cells) {
        std::array<Mass,6> out, in;
        for (uint64_t i=0; i<n; ++i) {
            Key k,c;
            uint64_t d,e;
            check(bool(frozen >> k >> c >> d >> e) && k && c && d<=n && e<=n,
                  "invalid female node");
            for (int j=1; j<6; ++j) {
                Key a=0,b=0;
                if (j==1) a=b=c;
                if (j>=3) check(bool(frozen >> a >> b),"invalid group");
                auto& donor = j==1 ? coarse[c] : fine[k];
                if (j<=2) ++donor.size;
                double x=j==1 ? 1 : d+1, y=j==1 ? 1 : e+1;
                donor.out[j].emplace_back(a,x);
                donor.in[j].emplace_back(b,y);
                out[j][a]+=x;
                in[j][b]+=y;
            }
        }
        check(out[2][0]==m+n && in[2][0]==m+n,"inconsistent full degrees");
        while (tags >> std::ws && !tags.eof()) {
            Key k,c;
            check(bool(tags >> k >> c) && (!k || fine.count(k)) && (!c || coarse.count(c)),
                  "invalid male tags");
            cells.push_back({c ? &coarse.at(c) : nullptr,k ? &fine.at(k) : nullptr});
            for (int s=0; s<=int(k!=0); ++s) {
                ++nodes[s];
                if (c) ++coarse.at(c).population[s];
                if (k) ++fine.at(k).population[s];
            }
        }
        check(tags.eof() && !cells.empty(),"invalid male tag file");
        for (int j=1; j<6; ++j) {
            for (auto& entry : j==1 ? coarse : fine) {
                auto& x = entry.second;
                normalize(x.out[j],x.size,out[j]);
                normalize(x.in[j],x.size,in[j]);
                for (int s=0; s<2; ++s) {
                    auto& t=totals[s][j];
                    auto p=x.population[s];
                    t.nodes+=p;
                    for (auto [a,v] : x.out[j]) t.out[a]+=p*v;
                    for (auto [b,v] : x.in[j]) t.in[b]+=p*v;
                }
            }
        }
    }
};

// Sorted sparse rows keep all layers resident while streaming male pairs.
struct Matrix {
    using Block = std::pair<Key,uint64_t>;
    std::unordered_map<Key,vector<Block>> rows;

    void read(std::istream& f, uint64_t m, const Totals& t) {
        uint64_t count;
        check(bool(f >> count) && count<=m,"invalid block count");
        while (count--) {
            Key a,b;
            uint64_t v;
            check(bool(f >> a >> b >> v) && v && v<=m && t.out.count(a) && t.in.count(b),
                  "invalid block");
            rows[a].emplace_back(b,v);
            m-=v;
        }
        check(!m,"inconsistent block sum");
        for (auto& item : rows) {
            auto& row=item.second;
            std::sort(row.begin(),row.end());
            for (size_t i=1; i<row.size(); ++i)
                check(row[i-1].first!=row[i].first,"duplicate block");
        }
    }

    double rate(const Profile& out, const Profile& in) const {
        double sum=0;
        for (auto [a,x] : out) {
            auto r=rows.find(a);
            if (r==rows.end()) continue;
            const auto& row=r->second;
            for (auto [b,y] : in) {
                auto it=std::lower_bound(row.begin(),row.end(),Block{b,0});
                if (it!=row.end() && it->first==b) sum+=x*y*it->second;
            }
        }
        return sum;
    }

    double off_diagonal(const Totals& t, const Registry& donors, int j, int scope) const {
        long double sum=0;
        for (const auto& [a,row] : rows)
            for (auto [b,v] : row) sum+=v*t.out.at(a)*t.in.at(b);
        // Only identical cells are excluded. Different cells with the same
        // donor key still contribute directed pairs.
        for (const auto& entry : donors) {
            const auto& x=entry.second;
            if (x.population[scope])
                sum-=x.population[scope]*rate(x.out[j],x.in[j]);
        }
        return std::max(0.0,double(sum));
    }
};

struct Score {
    uint64_t pairs=0, synapses=0;
    double weight=0, prior=0;
    Rates intensity{}, correction{};
};

struct Layer {
    uint64_t m=0;
    double uniform=0;
    std::unordered_map<uint64_t,uint64_t> hist;
    std::array<Matrix,6> blocks;
    std::array<Score,2> scores;

    void read(std::istream& f, uint64_t n, const Cohort& cohort) {
        uint64_t syn,count;
        check(bool(f >> m >> syn >> count) && count<=m,"invalid layer header");
        uniform=double(m)/n/n;
        uint64_t left=m;
        while (count--) {
            uint64_t w,v;
            check(bool(f >> w >> v) && w && v && v<=left && w<=syn/v &&
                  hist.emplace(w,v).second,"invalid histogram");
            left-=v;
            syn-=w*v;
        }
        check(!left && !syn,"inconsistent histogram");
        for (int j=1; j<6; ++j) {
            if (j==2) blocks[j].rows[0].emplace_back(0,m);
            else blocks[j].read(f,m,cohort.totals[0][j]);
        }
        for (int s=0; s<2; ++s) {
            auto& z=scores[s].intensity;
            auto possible=dyads(cohort.nodes[s]);
            z[0]=uniform*possible;
            for (int j=1; j<6; ++j) {
                const auto& t=cohort.totals[s][j];
                double raw=blocks[j].off_diagonal(t,j==1 ? cohort.coarse : cohort.fine,j,s);
                double fallback=uniform*(possible-dyads(t.nodes));
                if (j==2) z[j]=raw+fallback;
                else z[j]=.05*z[j==1 ? 0 : 2]+.95*(raw+fallback);
            }
        }
    }

    void observe(Cell u, Cell v, uint64_t w) {
        Rates cost{};
        for (int j=0; j<6; ++j) {
            const auto* a=j==1 ? u.coarse : u.fine;
            const auto* b=j==1 ? v.coarse : v.fine;
            double lambda=uniform;
            if (j && a && b) {
                double raw=blocks[j].rate(a->out[j],b->in[j]);
                lambda=j==2 ? raw : .05*cost[j==1 ? 0 : 2]+.95*raw;
            }
            cost[j]=lambda;
        }
        // Replace the absent price already included in the intensity.
        for (double& x : cost) x=-x-std::log(-std::expm1(-x));
        auto it=hist.find(w);
        double freq=it==hist.end() ? 0 : it->second;
        double prior=std::log2(w*(w+1.0)); // report the unfitted weight prior as a diagnostic
        double weight=std::log2((m+1.0)/(freq+1.0/(w*(w+1.0))));
        for (int s=0; s<=int(u.fine && v.fine); ++s) {
            auto& z=scores[s];
            ++z.pairs;
            z.synapses+=w;
            z.weight+=weight; z.prior+=prior;
            for (int j=0; j<6; ++j) z.correction[j]+=cost[j];
        }
    }
};

void score(std::istream& rows, const vector<Cell>& cells, vector<Layer>& layers) {
    Key u=0,v=0,last=0;
    std::array<uint64_t,3> weights{};
    auto flush=[&] {
        for (int j=0; j<3; ++j)
            if (weights[j]) layers[j].observe(cells[u],cells[v],weights[j]);
        weights={};
    };
    while (rows >> std::ws && !rows.eof()) {
        Key a,b,r,f;
        uint64_t w;
        check(bool(rows >> a >> b >> r >> f >> w) && a<cells.size() && b<cells.size() &&
              a!=b && r>=3 && r<layers.size() && (f==1 || f==2) && w,"invalid male row");
        check(std::tie(u,v,last)<std::tie(a,b,r),"duplicate or unordered male row");
        if (u!=a || v!=b) flush();
        u=a; v=b; last=r;
        check(w<=UINT64_MAX-weights[0],"pair weight overflow");
        weights[0]+=w;
        weights[f]+=w;
        layers[r].observe(cells[u],cells[v],w);
    }
    check(rows.eof(),"male row read failed");
    flush();
}
} // namespace

int main(int argc, char** argv) try {
    check(argc==4,"usage: transfer_score frozen.tsv male-tags.tsv male-rows.tsv");
    std::ifstream frozen(argv[1]),tags(argv[2]),rows(argv[3]);
    check(frozen && tags && rows,"cannot open input");
    uint64_t n,m,L;
    check(bool(frozen >> n >> m >> L) && n && L>=3,"invalid frozen header");
    Cohort cohort;
    vector<Cell> cells;
    cohort.read(frozen,tags,n,m,cells);
    vector<Layer> layers(L);
    for (auto& layer : layers) layer.read(frozen,n,cohort);
    check((frozen >> std::ws).eof(),"trailing frozen data");
    score(rows,cells,layers);
    std::cout << std::setprecision(17)
              << "layer,scope,model,nodes,dyads,pairs,synapses,intensity,topology_bits,weight_bits,total_bits,prior_weight_bits\n";
    for (size_t i=0; i<L; ++i) for (int s=0; s<2; ++s) {
        const auto& z=layers[i].scores[s];
        auto size=cohort.nodes[s];
        for (int j=0; j<6; ++j) {
            double topology=(z.intensity[j]+z.correction[j])/std::log(2.0);
            check(std::isfinite(topology+z.weight) && topology>=0,"invalid transfer loss");
            std::cout << i << ',' << (s ? "matched" : "all") << ',' << names[j] << ','
                      << size << ',' << dyads(size) << ',' << z.pairs << ',' << z.synapses
                      << ',' << z.intensity[j] << ',' << topology << ',' << z.weight << ','
                      << topology+z.weight << ',' << z.prior << '\n';
        }
    }
    check(bool(std::cout.flush()),"error writing scores");
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
