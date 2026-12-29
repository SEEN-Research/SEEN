#pragma once
// Shared primitive byte codecs. Streams are framed once per independently decodable unit.
#include <algorithm>
#include <array>
#include <bit>
#include <charconv>
#include <cstdint>
#include <cstring>
#include <limits>
#include <optional>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include <zstd.h>
#include <lzma.h>
#include <lz4frame.h>
#include <zlib.h>

namespace logs {
using u8=uint8_t; using u16=uint16_t; using u32=uint32_t; using u64=uint64_t;
using Buffer=std::vector<u8>; using View=std::span<const u8>;
using Key=std::string_view;
constexpr size_t limit=1ull<<30;   // Per independently framed chunk, not a file-size limit.
inline void require(bool valid,const char *what) { if (!valid) throw std::runtime_error(what); }
inline void append(Buffer& b, View v) {
    if (!v.empty()) b.insert(b.end(),v.begin(),v.end());
}
inline void put32(Buffer& out,u32 x) {for(unsigned k=0;k<4;++k) out.push_back(u8(x>>(8*k)));}
inline void put64(Buffer& out,u64 x) {put32(out,u32(x));put32(out,u32(x>>32));}
inline void putnum(Buffer& out,u64 x){
    while(x>=128){out.push_back(u8(x)|128);x>>=7;}
    out.push_back(u8(x));
}
inline size_t width(u64 x){return (std::bit_width(x|1u)+6)/7;}
struct Reader {
    View b;
    size_t pos=0;
    size_t left()const{return b.size()-pos;}
    void end()const{require(!left(),"trailing bytes");}
    View take(size_t n){require(n<=left(),"short input");auto z=b.subspan(pos,n);pos+=n;return z;}
    u8 get(){require(pos<b.size(),"byte exhausted");return b[pos++];}
    u32 get32(){auto v=take(4);u32 x=0;for(unsigned i=0;i<4;++i)x|=u32(v[i])<<(8*i);return x;}
    u64 get64(){u64 x=get32();return x|(u64(get32())<<32);}
    u64 num(){
        u64 v=0;
        for(unsigned s=0;s<=63;s+=7){
            u8 d=get();require(s!=63||d<=1,"oversize integer");v|=u64(d&127)<<s;
            if(!(d&128)) {require(!s||d,"overlong integer");return v;}
        }
        throw std::runtime_error("bad integer");
    }
    size_t count(size_t maximum){u64 v=num();require(v<=maximum,"bad count");return size_t(v);}
};
inline Buffer zpack(View v,int level){
    Buffer out(ZSTD_compressBound(v.size()));
    auto n=ZSTD_compress(out.data(),out.size(),v.data(),v.size(),level);
    require(!ZSTD_isError(n),"zstd encode");out.resize(n);return out;
}
inline Buffer zunpack(View v,size_t expected){
    require(expected<=limit && ZSTD_getFrameContentSize(v.data(),v.size())==expected,"bad frame length");
    require(ZSTD_findFrameCompressedSize(v.data(),v.size())==v.size(),"zstd trailing input");
    Buffer out(expected);
    auto n=ZSTD_decompress(out.data(),out.size(),v.data(),v.size());
    require(!ZSTD_isError(n)&&n==expected,"zstd decode");return out;
}
inline Buffer zexpand(View v,size_t maximum){
    auto n=ZSTD_getFrameContentSize(v.data(),v.size());
    require(n<=maximum,"overlong transform");return zunpack(v,n);
}
inline Buffer xpack(View v,unsigned preset) {
    Buffer out(lzma_stream_buffer_bound(v.size()));size_t p=0;
    auto ret=lzma_easy_buffer_encode(preset,LZMA_CHECK_CRC64,nullptr,v.data(),v.size(),out.data(),&p,out.size());
    require(ret==LZMA_OK,"xz encode");out.resize(p);return out;
}
inline Buffer xunpack(View v,size_t n) {
    u64 maxmem=limit;Buffer out(n+1);size_t i=0,p=0;
    auto res=lzma_stream_buffer_decode(&maxmem,0,nullptr,v.data(),&i,v.size(),out.data(),&p,n+1);
    require(res==LZMA_OK&&p==n&&i==v.size(),"xz decode");out.resize(n);return out;
}
inline Buffer gzpack(View v,int level){
    z_stream z{};
    require(deflateInit2(&z,level,Z_DEFLATED,31,8,Z_DEFAULT_STRATEGY)==Z_OK,"gzip init");
    Buffer out(deflateBound(&z,v.size()));
    z.next_in=const_cast<Bytef*>(v.data());z.avail_in=v.size();z.next_out=out.data();z.avail_out=out.size();
    int status=deflate(&z,Z_FINISH);deflateEnd(&z);
    require(status==Z_STREAM_END&&z.total_in==v.size(),"gzip encode");out.resize(z.total_out);return out;
}
inline Buffer gzunpack(View v,size_t n){
    z_stream z{};Buffer out(n+1);
    require(inflateInit2(&z,31)==Z_OK,"gzip init");
    z.next_in=const_cast<Bytef*>(v.data());z.avail_in=v.size();z.next_out=out.data();z.avail_out=out.size();
    int status=inflate(&z,Z_FINISH);inflateEnd(&z);
    require(status==Z_STREAM_END&&z.total_in==v.size()&&z.total_out==n,"gzip decode");out.resize(n);return out;
}
inline Buffer lpack(View v){
    LZ4F_preferences_t opt{};opt.frameInfo.contentSize=v.size();
    Buffer out(LZ4F_compressFrameBound(v.size(),&opt));
    auto n=LZ4F_compressFrame(out.data(),out.size(),v.data(),v.size(),&opt);
    require(!LZ4F_isError(n),"lz4 encode");out.resize(n);return out;
}
inline Buffer lunpack(View v,size_t n){
    Buffer out(n+1);LZ4F_dctx *ctx=nullptr;
    require(!LZ4F_isError(LZ4F_createDecompressionContext(&ctx,LZ4F_VERSION)),"lz4 init");
    size_t a=0,b=0,s=1;
    while(s&&a<v.size()&&b<out.size()){
        size_t in=v.size()-a,to=out.size()-b;
        s=LZ4F_decompress(ctx,out.data()+b,&to,v.data()+a,&in,nullptr);
        if(LZ4F_isError(s)||(!in&&!to))break;
        a+=in;b+=to;
    }
    LZ4F_freeDecompressionContext(ctx);
    require(a==v.size()&&b==n&&!s,"lz4 decode");out.resize(n);return out;
}
struct Encoded {u8 type;Buffer payload;};
inline std::optional<Encoded> general(Key id,View input){
    if(id=="copy")return Encoded{0,Buffer(input.begin(),input.end())};
    if(id=="zstd1")return Encoded{1,zpack(input,1)};
    if(id=="zstd3")return Encoded{1,zpack(input,3)};
    if(id=="zstd6")return Encoded{1,zpack(input,6)};
    if(id=="zstd9")return Encoded{1,zpack(input,9)};
    if(id=="zstd15")return Encoded{1,zpack(input,15)};
    if(id=="zstd19")return Encoded{1,zpack(input,19)};
    if(id=="xz6")return Encoded{2,xpack(input,6)};
    if(id=="gzip6")return Encoded{3,gzpack(input,6)};
    if(id=="lz4")return Encoded{4,lpack(input)};
    return {};
}
inline Buffer expand_general(u8 id,View v,size_t n) {
    require(n<=limit,"overlong raw data");
    switch(id){
        case 0: require(v.size()==n,"copy length");return {v.begin(),v.end()};
        case 1: return zunpack(v,n);
        case 2: return xunpack(v,n);
        case 3: return gzunpack(v,n);
        case 4: return lunpack(v,n);
        default:throw std::runtime_error("unknown codec");
    }
}
}  // namespace logs
