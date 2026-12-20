#pragma once
#include "graph.hpp"
#include <numeric>

namespace fly {
using Bytes = vector<unsigned char>;
using U32 = uint32_t;
using U64 = uint64_t;

// All byte frames use little-endian fixed integers. Within gamma-coded
// sections the most significant bit comes first and the last byte is padded.
struct Writer {
    Bytes data;
    unsigned used = 0;
    void bit(bool b) {
        if (!used) data.push_back(0);
        data.back() |= b << (7-used);
        used = (used+1)%8;
    }
    void gamma(U64 x) {
        check(x, "zero gamma argument");
        unsigned k = 63-__builtin_clzll(x);
        for (unsigned i=0; i<k; ++i) bit(false);
        for (int i=int(k); i>=0; --i) bit((x>>i)&1);
    }
    void put(U64 x, int width=4) {
        used=0;
        for (int i=0; i<width; ++i) { data.push_back(x&255); x>>=8; }
        check(!x, "integer does not fit");
    }
    void frame(const Bytes& b) {
        put(b.size());
        data.insert(data.end(),b.begin(),b.end());
    }
    void save(const std::string& name) const {
        std::ofstream f(name,std::ios::binary);
        f.write(reinterpret_cast<const char*>(data.data()),data.size());
        f.close();
        check(bool(f), "failed to write archive");
    }
};

struct Reader {
    const Bytes& data;
    size_t pos = 0;
    unsigned used = 0;
    bool bit() {
        check(pos<data.size(), "truncated bit stream");
        bool b = (data[pos]>>(7-used))&1;
        if (++used==8) { used=0; ++pos; }
        return b;
    }
    U64 gamma() {
        unsigned k=0;
        while (!bit()) check(++k<64, "gamma overflow");
        U64 v=1;
        for (unsigned i=0; i<k; ++i) v=v*2+bit();
        return v;
    }
    U32 bounded(U32 maximum) {
        U64 x=gamma();
        check(x<=maximum, "invalid gamma value");
        return U32(x);
    }
    void align() {
        while (used) check(!bit(), "nonzero padding");
    }
    U64 get(int width=4) {
        align();
        check(pos+width<=data.size(), "truncated integer");
        U64 v=0;
        for (int i=0; i<width; ++i) v |= U64(data[pos++])<<(8*i);
        return v;
    }
    Bytes frame() {
        auto n=get();
        check(n<=data.size()-pos, "truncated frame");
        pos+=n;
        return Bytes(data.begin()+pos-n,data.begin()+pos);
    }
    void finish() { align(); check(pos==data.size(), "excess bytes"); }
};

// rANS with 30-bit cumulative frequencies, a 46-bit lower bound and
// 16-bit renormalisation words. Every division is integer and reversible.
// Uniform pops during Fisher-Yates may draw zero words from an empty stack.
// Their number is stored. The decoder must recreate the original zero stack.
struct Stack {
    static constexpr unsigned P=30;
    static constexpr U64 F=1ull<<P, L=1ull<<46;
    U64 x=L;
    U32 seed=0;
    vector<uint16_t> words;
    Stack() = default;
    explicit Stack(const Bytes& b) {
        Reader r{b};
        x=r.get(8); seed=r.get();
        check(x>=L && x<(L<<16) && !(b.size()%2), "bad stack state");
        words.reserve((b.size()-12)/2);
        while (r.pos<b.size()) words.push_back(r.get(2));
    }
    Bytes bytes() const {
        Writer w;
        w.data.reserve(12+words.size()*2);
        w.put(x,8); w.put(seed);
        for (auto v:words) w.put(v,2);
        return std::move(w.data);
    }
    void finish() const {
        check(x==L && words.size()==seed && std::all_of(words.begin(),words.end(),
              [](uint16_t w){return !w;}), "stack did not return to its seed");
    }
    U32 slot(U32 total) const {
        return ((((x&(F-1))+1)*total)-1)>>P;
    }
    void push(U32 start, U32 count, U32 total) {
        check(count && start+count<=total && total<=F, "invalid frequency");
        U64 a=(F*start)/total, f=(F*(start+count))/total-a;
        while (x >= f*((L>>P)<<16)) { words.push_back(uint16_t(x)); x>>=16; }
        x=((x/f)<<P)+(x%f)+a;
    }
    void pop(U32 start, U32 count, U32 total, bool borrow=false) {
        check(count && start+count<=total && total<=F, "invalid frequency");
        U64 a=(F*start)/total, f=(F*(start+count))/total-a;
        x=f*(x>>P)+(x&(F-1))-a;
        while (x<L) {
            x<<=16;
            if (words.empty()) { check(borrow,"empty stack"); ++seed; }
            else { x|=words.back(); words.pop_back(); }
        }
    }
};

// A static histogram used for weights, degrees and membership vectors.
struct Histogram {
    vector<U32> cum;
    explicit Histogram(const vector<U32>& v) : cum(*std::max_element(v.begin(),v.end())+2) {
        for (auto x:v) ++cum[x+1];
        std::partial_sum(cum.begin(),cum.end(),cum.begin());
    }
    explicit Histogram(Reader& r, U32 n, U32 max_value) {
        U32 k=r.bounded(max_value+1);
        cum.push_back(0);
        while (k--) cum.push_back(cum.back()+r.bounded(n-cum.back()+1)-1);
        check(cum.back()==n, "bad histogram total");
    }
    void write(Writer& w) const {
        w.gamma(cum.size()-1);
        for (size_t j=1; j<cum.size(); ++j) w.gamma(1+cum[j]-cum[j-1]);
    }
    Bytes encode(const vector<U32>& v) const {
        Stack s;
        for (auto it=v.rbegin(); it!=v.rend(); ++it)
            s.push(cum[*it],cum[*it+1]-cum[*it],cum.back());
        return s.bytes();
    }
    vector<U32> decode(const Bytes& data) const {
        Stack s(data);
        vector<U32> v(cum.back());
        for (auto& x:v) {
            U32 q=s.slot(cum.back());
            x=std::upper_bound(cum.begin(),cum.end(),q)-cum.begin()-1;
            s.pop(cum[x],cum[x+1]-cum[x],cum.back());
        }
        s.finish();
        return v;
    }
};
inline void put_vector(Writer& w, const vector<U32>& v) {
    Histogram h(v);
    h.write(w); w.frame(h.encode(v));
}
inline vector<U32> get_vector(Reader& r, U32 n) {
    Histogram h(r,n,n);
    return h.decode(r.frame());
}

// Adaptive discrete distribution on a fixed support (Fenwick tree).
struct Urn {
    vector<U32> tree;
    U32 total=0;
    explicit Urn(size_t n) : tree(n+1) {}
    U32 prefix(U32 i) const {
        U32 a=0;
        for (; i; i-=i&-i) a+=tree[i];
        return a;
    }
    void add(U32 i, int delta) {
        total+=delta;
        for (++i; i<tree.size(); i+=i&-i) tree[i]+=delta;
    }
    void give(Stack& s, U32 i) {
        add(i,1);
        U32 a=prefix(i);
        s.push(a,prefix(i+1)-a,total);
    }
    U32 take(Stack& s) {
        check(total>0, "depleted urn");
        U32 q=s.slot(total), i=0, a=0;
        for (U32 k=1u<<(31-__builtin_clz(U32(tree.size()-1))); k; k>>=1) {
            if (i+k<tree.size() && a+tree[i+k]<=q) { i+=k; a+=tree[i]; }
        }
        s.pop(a,prefix(i+1)-a,total);
        add(i,-1);
        return i;
    }
};
} // namespace fly
