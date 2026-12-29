// Round trip through each compression library that the codec links, using the codec's own wrappers.
#include "coding.hpp"
#include <iostream>
using namespace logs;
int main(){
    Buffer in;for(unsigned i=0;i<100000;i++)in.push_back(u8("exposed test "[i%13]+(i%977==0)));
    View v(in);const size_t n=in.size();
    auto z=zpack(v,3),x=xpack(v,6),g=gzpack(v,6),l=lpack(v);
    for(auto s:{z.size(),x.size(),g.size(),l.size()})require(s>16&&s<n/4,"the library does not compress");
    require(zunpack(z,n)==in&&xunpack(x,n)==in&&gzunpack(g,n)==in&&lunpack(l,n)==in,"library round trip");
    std::cout<<"PASS Zstandard "<<ZSTD_versionString()<<", liblzma "<<lzma_version_string()<<", zlib "<<zlibVersion()<<", LZ4 "<<LZ4F_getVersion()<<"\n";
}
