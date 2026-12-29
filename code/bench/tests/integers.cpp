// Integer and frame primitives used by codecs. Test boundary conditions and endianness independently.
#include "../coding.hpp"
#include <random>
#include <iostream>
using namespace logs;
void check(u64 x) {
    Buffer v;
    putnum(v,x);const size_t w=v.size();
    require(width(x)==w,"length disagreement");
    // A base-128 reference expressed by successive Euclidean division.
    u64 y=x;
    for(size_t j=0;j<w;++j){
        const u8 rem=y%128;
        y/=128;
        require((v[j]&127)==rem&&bool(v[j]&128)==(y!=0),"base-128 bit order");
    }
    require(y==0,"integer residual");
    put32(v,u32(x));put64(v,x);
    for(size_t j=0;j<8;++j)require(v[w+4+j]==u8(x>>(8*j)),"fixed-width order");
    Reader reader{v};
    require(reader.num()==x,"integer round trip");
    require(reader.get32()==u32(x),"32-bit round trip");
    require(reader.get64()==x,"64-bit round trip");
    reader.end();
}
int main(){
    for(unsigned j=0;j<64;++j){
        const u64 a=u64(1)<<j;
        check(a-1);check(a);check(a+1);
    }
    check(~u64(0));check(~u64(0)-1);
    std::mt19937_64 rng(49371);
    for(size_t j=0;j<100000;++j)check(rng());
    for(auto f : {Buffer{128},Buffer{128,0},Buffer{255,255,255,255,255,255,255,255,255,2}}){
        bool stop=false;
        try{Reader r{f};(void)r.num();}catch(const std::runtime_error&){stop=true;}
        require(stop,"invalid integer accepted");
    }
    std::cout<<"PASS 100194 integer values and three incomplete/noncanonical cases\n";
}
