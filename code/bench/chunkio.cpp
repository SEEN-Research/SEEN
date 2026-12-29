// Each output file is a complete, independently decodable frame. No external dictionary.
#include "coding.hpp"
#ifndef VARIANT
#define VARIANT "variants/reference.hpp"
#endif
#include VARIANT
#include <atomic>
#include <cerrno>
#include <chrono>
#include <filesystem>
#include <fcntl.h>
#include <iostream>
#include <mutex>
#include <sys/mman.h>
#include <sys/stat.h>
#include <thread>
#include <unistd.h>
#include <sys/resource.h>

namespace fs=std::filesystem;
using namespace logs;
namespace {
constexpr size_t header=29;
constexpr size_t encoded_limit=limit+limit/2;
constexpr u32 signature=0x31434c49; // ILC1
constexpr u32 chunk_max=10000000;
struct Mapped {
    const u8 *b=nullptr;size_t n=0;
    Mapped(const fs::path& p) {
        int fd=::open(p.c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        require(fd!=-1,"cannot open file");
        struct stat s{};
        if(fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_size<0){
            close(fd);throw std::runtime_error("invalid input file");
        }
        n=size_t(s.st_size);
        if(n){
            auto a=mmap(nullptr,n,PROT_READ,MAP_PRIVATE,fd,0);
            if(a==MAP_FAILED){close(fd);throw std::runtime_error("mapping failed");}
            b=static_cast<const u8*>(a);
        }
        close(fd);
    }
    Mapped(const Mapped&)=delete;
    ~Mapped(){if(n)munmap(const_cast<u8*>(b),n);}
    View bytes()const{return {b,n};}
};
void write_file(const fs::path& p,View a,View b={}){
    int fd=open(p.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
    require(fd!=-1,"cannot create output");
    for(auto bytes:{a,b}){
        while(!bytes.empty()){
            ssize_t n=write(fd,bytes.data(),bytes.size());
            if(n<0&&errno==EINTR)continue;
            if(n<=0){close(fd);throw std::runtime_error("write failed");}
            bytes=bytes.subspan(size_t(n));
        }
    }
    require(close(fd)==0,"close failed");
}
std::string slot(size_t i,bool encoded) {return "chunk_"+std::to_string(i)+(encoded?".ilc":".log");}
struct Meta {u8 method;u32 index,parts;u64 size,encoded;};
Buffer pack_meta(const Meta& v) {
    Buffer h;h.reserve(header);put32(h,signature);h.push_back(v.method);
    put32(h,v.index);put32(h,v.parts);put64(h,v.size);put64(h,v.encoded);
    require(h.size()==header,"header size");return h;
}
Meta unpack_meta(View v) {
    Reader r{v};require(r.get32()==signature,"input magic");Meta x{r.get(),r.get32(),r.get32(),r.get64(),r.get64()};
    require(x.parts>0&&x.parts<=chunk_max&&x.index<x.parts&&x.size<=limit&&x.encoded==r.left()&&x.encoded<=encoded_limit,"frame size");
    return x;
}
Buffer restore(View v,const Meta& m) {
    auto b=v.subspan(header);
    Buffer out=m.method<16?expand_general(m.method,b,m.size):inverse(m.method,b,m.size);
    require(out.size()==m.size,"inverse length");return out;
}
template<class Fn> void execute(u32 workers,size_t k,Fn f){
    std::vector<std::jthread> ids;std::mutex lock;std::atomic<size_t> next=0;
    std::exception_ptr error;
    auto job=[&](){
        try{for(size_t i;(i=next.fetch_add(1))<k;)f(i);}
        catch(...){std::lock_guard<std::mutex> guard(lock);if(!error)error=std::current_exception();next=k;}
    };
    for(size_t j=1;j<std::min<size_t>(k,workers);++j)ids.emplace_back(job);
    job();ids.clear();if(error)std::rethrow_exception(error);
}
// Drop only our clean, fully covered mapping pages. Page cache is not flushed.
void drop_pages(View v){
    static const size_t page=size_t(sysconf(_SC_PAGESIZE));
    if(v.size()<=2*page)return;
    auto a=reinterpret_cast<uintptr_t>(v.data());
    auto begin=(a+page-1)/page*page,end=(a+v.size())/page*page;
    if(end>begin)require(madvise(reinterpret_cast<void*>(begin),end-begin,MADV_DONTNEED)==0,"mapping release");
}
std::vector<size_t> boundaries(View v,u32 step){
    size_t begin=0;
    std::vector<size_t> cut{0};size_t cursor=0;u32 lines=0;
    while(cursor<v.size()){
        auto ptr=static_cast<const u8*>(memchr(v.data()+cursor,'\n',v.size()-cursor));
        if(!ptr)break;
        cursor=ptr-v.data()+1;
        if(cursor-begin>=(16u<<20)){drop_pages(v.subspan(begin,cursor-begin));begin=cursor;}
        if(++lines==step){cut.push_back(cursor);lines=0;}
    }
    if(!v.size()||cut.back()!=v.size())cut.push_back(v.size());
    require(cut.size()<=chunk_max+1,"too many chunks");
    for(size_t i=1;i<cut.size();i++)require(cut[i]-cut[i-1]<=limit,"chunk too large");
    return cut;
}
void encode(Key id,u32 workers,u32 step,const fs::path& input,const fs::path& output){
    Mapped file(input);
    auto cut=boundaries(file.bytes(),step);
    const u32 count=static_cast<u32>(cut.size()-1);
    require(fs::create_directory(output),"archive exists");
    std::vector<Meta> meta(count);
    execute(workers,count,[&](size_t i){
        auto v=file.bytes().subspan(cut[i],cut[i+1]-cut[i]);
        auto block=general(id,v);
        if(!block)block=variant(id,v);
        require(bool(block),"unknown method");
        require(block->payload.size()<=encoded_limit,"encoded size");
        auto& m=meta[i];
        m={block->type,u32(i),count,v.size(),block->payload.size()};
        Buffer h=pack_meta(m);
        write_file(output/slot(i,true),h,block->payload);
        drop_pages(v);
    });
    for(auto m:meta)std::cout<<m.index<<","<<m.size<<","<<m.encoded+header<<","<<int(m.method)<<"\n";
}
void decode(u32 workers,const fs::path& input,const fs::path& output){
    Mapped first(input/slot(0,true));auto m0=unpack_meta(first.bytes());
    require(!m0.index,"first frame");
    size_t n=0;
    for(auto const& it:fs::directory_iterator(input)) {require(it.is_regular_file(),"non-file frame");++n;}
    require(m0.parts==n,"frame count");
    require(fs::create_directory(output),"restore directory exists");
    std::vector<Meta> meta(n);
    execute(workers,n,[&](size_t i){
        Mapped block(input/slot(i,true));auto b=block.bytes();
        auto m=meta[i]=unpack_meta(b);
        require(m.index==i&&m.parts==n,"frame order");
        auto raw=restore(b,m);write_file(output/slot(i,false),raw);
    });
    for(auto m:meta)std::cout<<m.index<<","<<m.size<<","<<m.encoded+header<<","<<int(m.method)<<"\n";
}
u32 positive(const char* p,u32 max){
    auto q=p+strlen(p);u32 v=0;
    auto [it,ec]=std::from_chars(p,q,v);require(it==q&&ec==std::errc()&&v>0&&v<=max,"bad integer argument");return v;
}
}
int main(int argc,char** argv){
    using namespace std::chrono;
    try{
        auto t=steady_clock::now();
        if(argc==7&&Key(argv[1])=="enc")encode(argv[2],positive(argv[3],64),positive(argv[4],1000000000),argv[5],argv[6]);
        else if(argc==5&&Key(argv[1])=="dec")decode(positive(argv[2],64),argv[3],argv[4]);
        else if(argc==4&&Key(argv[1])=="one"){
            Mapped v(argv[2]);auto m=unpack_meta(v.bytes());Buffer out=restore(v.bytes(),m);write_file(argv[3],out);
        }else if(argc==2&&Key(argv[1])=="versions"){
            std::cout<<"zstd="<<ZSTD_versionString()<<" xz="<<lzma_version_string()<<" zlib="<<zlibVersion()<<" lz4frame="<<LZ4F_getVersion()<<" header="<<header<<"\n";return 0;
        }else throw std::runtime_error("enc codec workers lines input archive | dec workers archive out | one file out | versions");
        std::cout.flush();require(std::cout.good(),"chunk summary");
        struct rusage r{};require(!getrusage(RUSAGE_SELF,&r),"resource counter");
        std::cerr<<"elapsed_ns="<<duration_cast<nanoseconds>(steady_clock::now()-t).count()<<" rss_kib="<<r.ru_maxrss<<"\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"stopped: "<<e.what()<<"\n";return 2;}
}
