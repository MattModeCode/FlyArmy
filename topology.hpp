#pragma once
#include "coding.hpp"

namespace fly {
// The null is a homogeneous Bernoulli matrix, read as geometric gaps.
// Split a gap into runs of B zeros and a remainder. This visits only
// O(m) chunks at the observed density, never an n-by-n array.
struct Null {
    U32 n, B=1;
    vector<U32> cdf{0};
    Null(U32 n, U32 m) : n(n) {
        U64 p=std::max<U64>(1,(Stack::F*m)/(U64(n)*n));
        while (B<65536 && 2*B*p<=Stack::F) B*=2;
        U64 survival=Stack::F;
        for (U32 i=0;i<B;++i) {
            survival=survival*(Stack::F-p)/Stack::F;
            cdf.push_back(Stack::F-survival);
        }
    }
    U64 index(const Edge& e) const { return U64(e.u)*n+e.v; }
    Bytes encode(const vector<Edge>& edges) const {
        Stack s;
        U32 stop=cdf.back();
        for (size_t j=edges.size(); j-->0;) {
            U64 gap=index(edges[j])-(j ? index(edges[j-1])+1 : 0);
            U32 r=gap%B;
            s.push(cdf[r],cdf[r+1]-cdf[r],stop);
            s.push(0,stop,Stack::F);
            for (U64 k=gap/B; k; --k) s.push(stop,Stack::F-stop,Stack::F);
        }
        return s.bytes();
    }
    void decode(const Bytes& bytes, vector<Edge>& edges) const {
        Stack s(bytes);
        U32 stop=cdf.back();
        U64 next=0;
        for (auto& e:edges) {
            while (s.slot(Stack::F)>=stop) {
                s.pop(stop,Stack::F-stop,Stack::F);
                next+=B;
                check(next<U64(n)*n, "gap exceeds graph");
            }
            s.pop(0,stop,Stack::F);
            U32 r=std::upper_bound(cdf.begin(),cdf.end(),s.slot(stop))-cdf.begin()-1;
            s.pop(cdf[r],cdf[r+1]-cdf[r],stop);
            next+=r;
            check(next<U64(n)*n,"edge outside graph");
            e.u=next/n; e.v=next%n; ++next;
        }
        s.finish();
    }
};

using Row = vector<U32>;
using Table = vector<Row>;
inline U32 size_of(const Row& v) { return *std::max_element(v.begin(),v.end())+1; }

// Each source group has an urn of target groups; each target group has
// an urn of its vertices. Only occupied cells need slots in the first urn.
struct Model {
    Groups h;
    Row out, in, rank;
    Table blocks, counts, vertices;
    vector<Urn> across, within;

    Model(Groups labels, Row d_out, Row d_in) :
        h(std::move(labels)), out(std::move(d_out)), in(std::move(d_in)),
        rank(out.size()), blocks(size_of(h.src)), counts(blocks.size()), vertices(size_of(h.dst)) {
        for (U32 i=0; i<h.dst.size(); ++i) {
            auto& v=vertices[h.dst[i]];
            rank[i]=v.size();
            v.push_back(i);
        }
    }
    U32 block_index(U32 a, U32 b) const {
        auto& row=blocks[a];
        auto it=std::lower_bound(row.begin(),row.end(),b);
        check(it!=row.end() && *it==b, "missing block");
        return it-row.begin();
    }
    void initialise(bool full) {
        for (size_t a=0; a<blocks.size(); ++a) {
            across.emplace_back(blocks[a].size());
            if (full) for (size_t j=0; j<counts[a].size(); ++j) across.back().add(j,counts[a][j]);
        }
        for (auto& row:vertices) {
            within.emplace_back(row.size());
            if (full) for (size_t j=0; j<row.size(); ++j) within.back().add(j,in[row[j]]);
        }
    }
    // Sorted sparse table. Elias gamma codes cover row sizes, column
    // differences, and positive counts. The one-block table is implicit.
    size_t fit(const vector<Edge>& edges, Writer& w, bool grouped) {
        size_t occupied=0;
        if (!grouped) {
            blocks[0]={0}; counts[0]={U32(edges.size())};
            initialise(false);
            return 1;
        }
        Table by_source(blocks.size());
        for (auto& e:edges) by_source[h.src[e.u]].push_back(h.dst[e.v]);
        for (size_t a=0; a<by_source.size(); ++a) {
            Row& b=by_source[a];
            std::sort(b.begin(),b.end());
            for (auto t:b) {
                if (blocks[a].empty() || blocks[a].back()!=t) {
                    blocks[a].push_back(t);
                    counts[a].push_back(0);
                }
                ++counts[a].back();
            }
            occupied+=blocks[a].size();
            w.gamma(1+blocks[a].size());
            U32 next=0;
            for (size_t k=0;k<blocks[a].size();++k) {
                w.gamma(blocks[a][k]+1-next);
                w.gamma(counts[a][k]);
                next=blocks[a][k]+1;
            }
        }
        initialise(false);
        return occupied;
    }
    void read(Reader& r, U32 m, bool grouped) {
        if (!grouped) { blocks[0]={0}; counts[0]={m}; }
        else {
            U32 remaining=m;
            for (size_t a=0; a<blocks.size(); ++a) {
                U32 k=r.bounded(vertices.size()+1)-1, next=0;
                while (k--) {
                    next+=r.bounded(vertices.size()-next);
                    blocks[a].push_back(next-1);
                    U32 c=r.bounded(remaining);
                    counts[a].push_back(c); remaining-=c;
                }
            }
            check(!remaining, "incomplete block table");
        }
        r.finish();
        initialise(true);
    }
    Bytes encode(const vector<Edge>& edges) {
        Stack s;
        Row v;
        size_t end=edges.size();
        // The encoder runs the generative process backwards. Borrow a
        // permutation per source, then put stubs back in the two urns.
        for (size_t u=out.size(); u-->0;) {
            U32 a=h.src[u];
            v.resize(out[u]);
            end-=v.size();
            for (size_t j=0; j<v.size(); ++j) v[j]=edges[end+j].v;
            for (U32 k=v.size(); k>1; --k) {
                U32 j=s.slot(k);
                s.pop(j,1,k,true);
                std::swap(v[k-1],v[j]);
            }
            for (auto it=v.rbegin(); it!=v.rend(); ++it) {
                U32 b=h.dst[*it];
                within[b].give(s,rank[*it]);
                across[a].give(s,block_index(a,b));
            }
        }
        return s.bytes();
    }
    void decode(const Bytes& bytes, vector<Edge>& edges) {
        Stack s(bytes);
        Row position(out.size()), perm, sorted, choices;
        size_t idx=0;
        for (U32 u=0; u<out.size(); ++u) {
            U32 a=h.src[u];
            perm.resize(out[u]);
            for (auto& v:perm) {
                U32 b=blocks[a][across[a].take(s)];
                v=vertices[b][within[b].take(s)];
            }
            sorted=perm;
            std::sort(sorted.begin(),sorted.end());
            for (U32 i=0; i<sorted.size(); ++i) {
                check(!i || sorted[i]!=sorted[i-1], "duplicate within row");
                edges.at(idx++)={u,sorted[i],0};
                position[sorted[i]]=i;
            }
            // Reconstruct the Fisher-Yates choices on the canonical list
            // and return them in reverse order to recover the incoming stack.
            choices.resize(perm.size()+1);
            for (U32 k=perm.size(); k>1; --k) {
                U32 j=position[perm[k-1]];
                choices[k]=j;
                sorted[j]=sorted[k-1];
                position[sorted[j]]=j;
            }
            for (U32 k=2; k<=perm.size(); ++k) s.push(choices[k],1,k);
        }
        check(idx==edges.size(), "wrong number of pairs");
        s.finish();
    }
};
} // namespace fly
