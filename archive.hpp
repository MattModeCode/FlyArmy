#pragma once
#include "topology.hpp"

namespace fly {
using std::string;
const U32 magic=0x31594c46; // FLY1
enum Frame { IDS, DEGREES, LABELS, BLOCKS, HIST, TOPOLOGY, WEIGHTS, END };

inline Bytes load(const string& file) {
    std::ifstream f(file,std::ios::binary|std::ios::ate);
    auto len=f.tellg();
    check(len>=0 && len<(1ll<<31), "invalid file size");
    Bytes data(len);
    f.seekg(0);
    f.read(reinterpret_cast<char*>(data.data()),len);
    check(bool(f),"read failed");
    return data;
}

} // namespace fly
