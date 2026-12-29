// Count how many nonempty records retain their original byte address and physical line.
// No field strings, identifiers, or data-derived text are emitted. Compare C whitespace.
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <string_view>
#include <stdexcept>
#include <iostream>
#include <filesystem>
using namespace std;
namespace fs=std::filesystem;
using u64=uint64_t;
bool space(char c) {return c==' '|| (c>='\t'&&c<='\r');}
string_view token(string_view& v){
    size_t i=0;
    while(i<v.size()&&space(v[i]))++i;
    v.remove_prefix(i);size_t j=0;
    while(j<v.size()&&!space(v[j]))++j;
    auto w=v.substr(0,j);v.remove_prefix(j);return w;
}
bool same_tokens(string_view a,string_view b){
    while(true){
        auto x=token(a);auto y=token(b);
        if(x!=y)return false;
        if(x.empty())return true;
    }
}
struct Reader{
    fs::path root;
    int limit,index=0;
    FILE *in=nullptr;char *mem=nullptr;size_t cap=0;
    u64 rows=0,empty=0,bytes=0,start=0;
    bool terminal=true;
    string_view value;
    Reader(fs::path f,int k):root(f),limit(k){}
    Reader(const Reader&)=delete;
    ~Reader(){if(in)fclose(in);free(mem);}
    bool more(){
        while(true){
            if(!in){
                if(index>=(limit?limit:1))return false;
                if(!terminal)throw runtime_error("unterminated nonfinal decoded file");
                fs::path p=limit?root/("decompressed_chunk_"+to_string(index)+".log"):root;
                in=fopen(p.c_str(),"rb");if(!in)throw runtime_error("open failed");++index;
            }
            auto n=getline(&mem,&cap,in);
            if(n<0){if(ferror(in))throw runtime_error("read error");fclose(in);in=nullptr;continue;}
            start=bytes;
            ++rows;bytes+=u64(n);terminal=mem[n-1]=='\n';
            value={mem,size_t(n)};
            for(char c:value)if(!space(c))return true;
            ++empty;
        }
    }
};
int main(int argc,char**argv){
    if(argc!=4)return 2;
    try{
        Reader x(argv[1],0),y(argv[2],stoi(argv[3]));
        u64 pairs=0,terms=0,lines=0,offsets=0,exact=0,bound=0;
        while(true){
            bool a=x.more(),b=y.more();
            if(!a||!b){while(x.more()){}while(y.more()){}break;}
            ++pairs;
            bool eq=x.value==y.value;
            if(eq)++exact;
            if(eq||same_tokens(x.value,y.value)){
                ++terms;
                if(x.rows==y.rows)++lines;
                if(x.start==y.start)++offsets;
                if(x.start==y.start&&eq)++bound;
            }
        }
        cout<<x.rows<<','<<x.empty<<','<<x.bytes<<','<<y.rows<<','<<y.empty<<','<<y.bytes<<','
            <<pairs<<','<<terms<<','<<lines<<','<<offsets<<','<<exact<<','<<bound<<'\n';
    }catch(const std::exception&e){cerr<<e.what()<<'\n';return 1;}
}
