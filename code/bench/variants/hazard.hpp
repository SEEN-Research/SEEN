#pragma once
#include "../coding.hpp"
namespace logs::post {
constexpr u32 total=1u<<14, half=total/2;
struct Encoder {
    u64 lo=0;u32 range=~u32(0);u8 waiting=0;u32 pending=1;
    Buffer output;
    void shift(){
        if(u32(lo)<0xff000000u||(lo>>32)!=0){
            do{output.push_back(u8(waiting+(lo>>32)));waiting=0xff;}while(--pending);
            waiting=u8(u32(lo)>>24);
        }
        ++pending;lo=u32(lo)<<8;
    }
    inline bool step(u32 p,bool value){
        auto limit=(range>>14)*p;
        if(value){lo+=limit;range-=limit;}else range=limit;
        while(range<(1u<<24)){range<<=8;shift();}
        return value;
    }
    Buffer finish(){
        for(unsigned k=0;k<5;k++)shift();
        return std::move(output);
    }
};
struct Decoder {
    u32 code=0,range=~u32(0);Reader r;
    explicit Decoder(View input):r{input}{
        require(r.get()==0,"range prefix");
        for(unsigned k=0;k<4;k++)code=(code<<8)|r.get();
    }
    inline bool step(u32 p,bool){
        auto limit=(range>>14)*p;
        bool value=code>=limit;
        if(value){code-=limit;range-=limit;}else range=limit;
        while(range<(1u<<24)){range<<=8;code=(code<<8)|r.get();}
        return value;
    }
    void finish(){r.end();require(!code,"range ending");}
};
}
#include <unordered_map>
#include <string>
#include <tuple>
#include <cmath>
#include <numeric>
#include <functional>
namespace logs::hazard {
using Int=int64_t;
constexpr u64 maxval=1000000000000000000ull;
constexpr unsigned maximum=48,space=maximum+24;
constexpr u32 missing=~u32(0);
constexpr u8 type_x=98,type_z=99;
inline bool digit(u8 x){return u8(x-'0')<10;}
inline bool alpha(u8 x){return (x|32)>='a'&&(x|32)<='z';}
inline u64 fold(Int z){return z>=0?2*u64(z):2*u64(-z)-1;}
inline Int unfold(u64 z){return (z&1)?-Int((z>>1)+1):Int(z>>1);}
struct Column {
    std::vector<u32> row;
    std::vector<u64> values;
    std::vector<u8> widths;
    void add(u32 t,u64 x,u8 digits){
        row.push_back(t);values.push_back(x);widths.push_back(digits);
    }
    size_t size()const{return row.size();}
};
// A literal byte string with embedded descriptions of lossless composite
// number fields. The same automaton applies to every input.
struct Bundle {
    unsigned count=0;
    size_t end=0;
    std::array<u8,8> widths{},seps{};
    std::array<u64,8> item{};
    u8 convention=0;
    static u64 base(unsigned n){
        static constexpr auto powers=[](){std::array<u64,19> a{1};for(unsigned i=1;i<19;i++)a[i]=a[i-1]*10;return a;}();
        require(n&&n<19,"decimal base");return powers[n];
    }
    static bool separator(u8 c){return c=='.'||c==':'||c=='/'||c=='-'||c==','||c=='_';}
    static u64 radix(unsigned k,u8 mode,u8 width){
        if(mode==2)return 256;
        if(mode==1&&k<3)return 60;
        return base(width);
    }
    // Recognize a presentation, not a locale or a named source. Fractional
    // seconds are optional and every separator and width is explicit.
    bool clock_at(View v,size_t at,unsigned mode){
        if(!mode||at+8>v.size()||!digit(v[at])||!digit(v[at+1]))return false;
        u8 join=v[at+2];
        if(join!=':'&&!(mode>=2&&join=='.')&&!(mode>=3&&join=='-'))return false;
        if(join!=v[at+5]||!digit(v[at+3])||!digit(v[at+4])||!digit(v[at+6])||!digit(v[at+7]))return false;
        if(v[at+3]>'5'||v[at+6]>'5'||(at+8<v.size()&&digit(v[at+8])))return false;
        unsigned hour=10*(v[at]-'0')+v[at+1]-'0';
        if(hour>=24&&mode<4)return false;
        size_t stop=at+8;u64 tail=0;unsigned w=0;
        if(stop+1<v.size()&&(v[stop]=='.'||v[stop]==',')&&digit(v[stop+1])){
            auto k=stop+1;
            while(k<v.size()&&digit(v[k])&&w<10){tail=10*tail+v[k++]-'0';w++;}
            if(w>9)return false;
            if(join!=':'&&w<3&&mode<4)return false;
        }else if(join!=':'&&mode<3)return false;
        count=3+(w>0);end=stop+(w?w+1:0);
        widths[0]=widths[1]=widths[2]=2;widths[3]=u8(w);
        item[0]=hour;item[1]=10*(v[at+3]-'0')+v[at+4]-'0';
        item[2]=10*(v[at+6]-'0')+v[at+7]-'0';item[3]=tail;
        seps[0]=seps[1]=join;if(w)seps[2]=v[stop];convention=1;return true;
    }
    bool identify(View raw,size_t first,unsigned style,bool protect){
        size_t p=first;
        unsigned digits=0;
        while(count<8){
            size_t q=p;u64 x=0;
            while(q<raw.size()&&digit(raw[q])){
                if(q-p+digits>=18)return false;
                x=10*x+(raw[q++]-'0');
            }
            widths[count]=u8(q-p);digits+=widths[count];item[count]=x;count++;
            end=q;
            if(q+1>=raw.size()||!separator(raw[q])||!digit(raw[q+1]))break;
            seps[count-1]=raw[q];p=q+1;
        }
        if(count<2||(protect&&((first&&alpha(raw[first-1]))||(end<raw.size()&&alpha(raw[end])))))return false;
        bool triplet=(count==3||count==4)&&seps[0]==':'&&seps[1]==':'&&item[1]<60&&item[2]<60&&widths[1]==2&&widths[2]==2;
        bool quad=count==4&&seps[0]=='.'&&seps[1]=='.'&&seps[2]=='.';
        if(quad)for(unsigned k=0;k<4;k++)quad&=item[k]<256&&widths[k]<=3;
        if(quad)convention=2;
        if(triplet)convention=1;
        if(style==1&&!convention)return false;
        if(style==2&&!convention&&count<3)return false;
        if(style==4&&!triplet)return false;
        if(style==5&&!quad)return false;
        if(style==6){
            if(!convention&&count<3)return false;
            for(unsigned k=1;k<count;k++)if(seps[k-1]!=seps[0]&&!convention)return false;
        }
        return true;
    }
    u64 emit(std::string& key)const{
        key.push_back(char(count));key.push_back(char(convention));
        u64 v=item[0];
        for(unsigned i=0;i<count;i++){
            if(i){v=v*radix(i,convention,widths[i])+item[i];key.push_back(seps[i-1]);}
            unsigned digits=widths[i];
            if(convention==2&&(digits==1||item[i]>=base(digits-1)))digits=0;
            key.push_back(char(digits));
        }
        return v;
    }
    static size_t spec(std::string_view key,size_t at){
        require(at<key.size(),"missing descriptor");
        unsigned n=u8(key[at]);
        require(n<=8,"descriptor size");
        size_t stop=at+1+2*n;
        require(stop<=key.size(),"short descriptor");
        return stop;
    }
    static size_t arity(std::string_view key,u8 mark){
        size_t j=0,start=0;
        while(j<maximum){
            auto p=key.find(char(mark),start);
            if(p==std::string::npos)break;
            start=spec(key,p+1);j++;
        }
        return j;
    }
    static void print(Buffer& b,size_t& pos,std::string_view key,size_t at,u64 x){
        unsigned n=u8(key[at]),scheme=u8(key[at+1]);
        if(n==1){
            u8 width=u8(key[at+2]);require(width&&width<=14&&scheme<=1&&pos+width<=b.size(),"hex shape");
            auto letters=scheme?"0123456789ABCDEF":"0123456789abcdef";
            pos+=width;
            for(unsigned q=0;q<width;q++){b[pos-q-1]=u8(letters[x&15]);x>>=4;}
            require(!x,"hex residual");return;
        }
        require(scheme<=2&&n>=2,"unrecognized convention");
        u64 temp[8];u8 widths[8];
        for(unsigned k=n;k-->0;){
            u8 w=u8(key[at+2+2*k]);widths[k]=w;
            require((w&&w<=18)||(w==0&&scheme==2),"field width");
            if(k){u64 r=radix(k,scheme,w);temp[k]=x%r;x/=r;}
            else temp[0]=x;
        }
        for(unsigned k=0;k<n;k++){
            if(k){require(pos<b.size(),"separator space");b[pos++]=key[at+1+2*k];}
            char digits[24];size_t len=std::to_chars(digits,digits+24,temp[k]).ptr-digits;
            size_t width=widths[k]?widths[k]:len;
            require(width>=len&&pos+width<=b.size(),"component expansion");
            if(width>len)memset(b.data()+pos,'0',width-len);
            memcpy(b.data()+pos+width-len,digits,len);pos+=width;
        }
    }
};

// A word path is a code over the exposure calendar of each visited prefix.
// Class 0 is a singleton. All other symbols are ranked by count, but the
// physical index of each literal is still inferred in order of first use.

// Exact quotient on the probability-update domain. For x<2^26 and
// 1<=d<4096 the positive error of the scaled reciprocal is <2^-12.
// Any nonintegral x/d sits at least 1/d below the next integer, so
// rounding down after multiplication gives exactly floor(x/d).
inline constexpr auto quotient=[](){
    std::array<u64,4096> tbl{};
    for(u64 d=1;d<tbl.size();d++)tbl[d]=((1ull<<38)+d-1)/d;
    return tbl;
}();
inline u32 average(u32 x,u32 d){
    return u32((quotient[d]*x)>>38);
}
struct Bin {
    u16 a=0,n=0;
    u32 infer(u32 prior,u32 mass)const{
        return average(post::total*a+prior*mass+(n+mass)/2,n+mass);
    }
    void observe(bool high){
        if(n==3000){n=1500;a=(a+1)/2;}
        a+=!high;++n;
    }
};
struct Register{
    u32 at[2]{},end=0,history=0;
    u16 age[2]{};
    Bin prior;
    void commit(bool x,unsigned t){
        at[x]=end=t+1;history=history*2+x;
        age[x]=0;
        if(age[!x]<65000)++age[!x];
        prior.observe(x);
    }
};
struct Bucket{
    u32 key=0;Bin b;
    Bin& use(u32 k){
        if(key!=k){key=k;b={};}
        return b;
    }
};
inline u32 scramble(u64 x){x*=0x9e3779b97f4a7c15ull;return u32(x^(x>>28)^(x>>46));}
struct PathCoder {
    static constexpr unsigned states=512;
    std::vector<Register> nodes;
    std::vector<Bin> local,age,lag;
    std::vector<Bucket> bi,tri,far;
    u64 prev=0;u32 prev2=0;
    unsigned mode;
    explicit PathCoder(unsigned algorithm):mode(algorithm){
        nodes.resize(states);local.resize(16*states);age.resize(32*states);lag.resize(128*states);
        bi.resize(65536);tri.resize(32768);far.resize(65536);
    }
    template<class Coder> inline bool issue(Coder& out,u32 step,u32 node,bool truth){
        unsigned j=node<states?node:256+(scramble(node)&255);
        auto& s=nodes[j];auto fast=std::min<unsigned>(15,std::bit_width<unsigned>(s.age[1]));
        u32 elapsed=std::min<unsigned>(31,std::bit_width(step+1-s.at[1]));
        u32 gap=std::min<unsigned>(3,std::bit_width(step>=s.end?step-s.end:0u));
        auto& shortterm=local[(j<<4)+(s.history&15)];
        auto& late=age[(j<<5)+(fast<<1)+(s.history&1)];
        auto& slow=lag[(j<<7)+(elapsed<<2)+gap];
        u32 k=0x369dea0fu*node;
        auto h1=scramble(u32(prev)^k),h2=scramble(prev^k);
        auto h4=scramble((prev^(u64(prev2)<<17))+k);
        auto& single=bi[h1&65535].use(h1);
        auto& pair=tri[h2&32767].use(h2);
        auto& many=far[h4&65535].use(h4);
        u32 q=s.prior.infer(post::half,1);
        if(mode&1)q=shortterm.infer(q,10);
        if(mode&2)q=(late.infer(q,10)+slow.infer(q,10)+1)/2;
        if(mode&4)q=single.infer(q,4);
        if(mode&8)q=pair.infer(q,3);
        if(mode&16)q=many.infer(q,2);
        bool x=out.step(std::clamp(q,1u,post::total-1),truth);
        s.commit(x,step);
        shortterm.observe(x);late.observe(x);slow.observe(x);
        single.observe(x);pair.observe(x);many.observe(x);
        return x;
    }
    template<class Coder>
    u32 step(Coder& out,u32 t,u32 candidate){
        u32 bits=std::bit_width(candidate+1)-1;
        unsigned k=0;
        while(issue(out,t,k,bits>k)){k++;require(k<=30,"label path");}
        u32 x=1;
        for(unsigned b=k;b>0;b--){
            u32 node=32+((k-1)<<4)+(x-1)%16;
            if(x>16)node=512u+scramble((u64(k)<<32)|x)%1000000u;
            x=(x<<1)|issue(out,t,node,((candidate+1)>>(b-1))&1);
        }
        prev2=(prev2<<16)|u16(prev>>32);prev=(prev<<32)|x;
        return x-1;
    }
};
inline Buffer rank_code(const std::vector<u32>& labels,unsigned dictionary,unsigned model){
    std::vector<u32> count(dictionary),id(dictionary);
    for(auto x:labels)++count[x];
    std::vector<std::pair<u32,u32>> order;
    for(unsigned x=0;x<dictionary;x++)if(count[x]>1)order.emplace_back(count[x],x);
    std::sort(order.begin(),order.end(),[](auto a,auto b){return a.first!=b.first?a.first>b.first:a.second<b.second;});
    for(unsigned i=0;i<order.size();i++)id[order[i].second]=i+1;
    post::Encoder e;PathCoder h(model);
    for(u32 t=0;t<labels.size();t++){
        u32 z=id[labels[t]];
        require(h.step(e,t,z)==z,"label prediction");
    }
    return e.finish();
}
inline u32 decode_ranks(Reader& r,std::vector<u32>& labels,unsigned n,unsigned model){
    post::Decoder e(r.take(r.count(r.left())));PathCoder h(model);
    std::vector<u32> map(n/2+1,missing);u32 next=0;
    for(u32 t=0;t<n;t++){
        auto z=h.step(e,t,0);
        require(z<map.size(),"rank");
        if(!z)labels.push_back(next++);
        else {
            if(map[z]==missing)map[z]=next++;
            labels.push_back(map[z]);
        }
    }
    e.finish();return next;
}
struct Ledger {
    u8 mark=0;bool terminated=false;
    std::vector<u32> labels,context;
    std::vector<std::string> dictionary;
    std::array<Column,space> col;
    unsigned num=0;
    u32 rows()const{return u32(labels.size());}
    // Reuse one-cell descriptors for homogeneous-case hexadecimal words.
    // The first decimal in a word triggers the look-ahead. A leading run of
    // letters is rolled back only when still present literally at this point.
    bool word(View raw,size_t& start,unsigned& j,std::string& key,unsigned mode){
        if(!mode||mark=='0'||!digit(raw[start]))return false;
        size_t b=start;while(b&&alpha(raw[b-1]))--b;
        if(b&&digit(raw[b-1]))return false;
        size_t e=start+1;
        while(e<raw.size()&&(digit(raw[e])||alpha(raw[e])))++e;
        size_t n=e-b;
        unsigned threshold=mode==1?8:mode==2?4:mode==3?12:mode==4?16:mode==5?6:8;
        if(n<threshold||n>128)return false;
        bool lo=false,cap=false;
        for(size_t q=b;q<e;q++)if(!digit(raw[q])){
            auto x=raw[q]|32;if(x<'a'||x>'f')return false;
            if(raw[q]&32)lo=true;else cap=true;
        }
        if(lo==cap)return false;
        unsigned parts=unsigned((n+(mode==6?13:11))/(mode==6?14:12));
        if(mode==7)parts=(n+7)/8;
        if(j+parts>maximum||start-b>key.size())return false;
        if(start>b&&memcmp(raw.data()+b,key.data()+key.size()-(start-b),start-b))return false;
        key.resize(key.size()-(start-b));
        size_t pos=b;
        for(unsigned p=0;p<parts;p++){
            unsigned w=unsigned((e-pos+parts-p-1)/(parts-p));
            require(w>0&&w<=14,"hex span");
            u64 x=0;
            for(unsigned z=0;z<w;z++){
                unsigned ch=raw[pos++];x=16*x+(digit(ch)?ch-'0':(ch|32)-'a'+10);
            }
            key.push_back(char(mark));key.push_back(1);key.push_back(char(cap));key.push_back(char(w));
            col[j++].add(rows(),x,1);
        }
        start=e;return true;
    }
    void take(View raw,bool allow,unsigned bundle,unsigned mode,unsigned hex=1,unsigned time=2){
        bool protect=allow&&mode!=1;
        if(protect){
            while(mark<5&&!raw.empty()&&memchr(raw.data(),mark,raw.size()))mark++;
            if(mark==5){protect=false;mark='0';}
        }else mark='0';
        terminated=!raw.empty()&&raw.back()=='\n';
        std::unordered_map<std::string,u32> code;
        code.reserve(4096);labels.reserve(std::min<size_t>(100000,raw.size()/64+16));
        std::string key;
        for(size_t i=0;i<raw.size();){
            unsigned j=0;key.clear();
            do{
                size_t a=i;
                while(i<raw.size()&&raw[i]!='\n'&&(!digit(raw[i])||j==maximum))i++;
                if(i>a)key.append(reinterpret_cast<const char*>(raw.data()+a),i-a);
                if(i==raw.size()||raw[i]=='\n')break;
                if(time){
                    Bundle b;
                    if(b.clock_at(raw,i,time)){
                        key.push_back(char(mark));auto x=b.emit(key);
                        require(x<maxval,"clock span");
                        col[j++].add(rows(),x,1);i=b.end;continue;
                    }
                }
                if(hex&&word(raw,i,j,key,hex))continue;
                if(bundle){
                    Bundle b;
                    if(b.identify(raw,i,bundle,protect)){
                        key.push_back(char(mark));u64 value=b.emit(key);
                        require(value<maxval,"compound bound");
                        col[j++].add(rows(),value,1);i=b.end;continue;
                    }
                }
                size_t q=i+1;
                while(q<raw.size()&&digit(raw[q]))q++;
                bool before=i&&alpha(raw[i-1]),after=q<raw.size()&&alpha(raw[q]);
                bool keep=before||after;
                if(keep&&mode>=2){
                    switch(mode){
                        case 2:keep=before&&after;break;
                        case 3:keep=(before&&after)||q-i<3;break;
                        case 4:keep=after;break;
                        case 5:keep=before;break;
                        case 6:keep=q-i>3;break;
                        case 7:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple||(before&&after);break;
                        }
                        case 8:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple&&(q-i<6);break;
                        }
                        default:break;
                    }
                }
                if(protect&&keep){
                    key.append(reinterpret_cast<const char*>(raw.data()+i),q-i);i=q;continue;
                }
                while(i<q&&j<maximum){
                    size_t start=i,b=std::min(q,start+18);u64 x=0;
                    while(i<b)x=10*x+raw[i++]-'0';
                    col[j++].add(rows(),x,u8(b-start));key.push_back(char(mark));key.push_back(0);
                }
            }while(i<raw.size());
            if(i<raw.size())++i;
            auto [idx,fresh]=code.try_emplace(key,u32(code.size()));
            if(fresh)dictionary.push_back(key);
            labels.push_back(idx->second);context.push_back((idx->second<<6)|j);num=std::max(num,j);
        }
    }
    // A dormant field whose entire conditional stream equals its first value can
    // be represented once inside the literal. No dynamic state is spent on it.
    void fold_stable(unsigned rule){
        if(!rule||mark=='0'||!num)return;
        std::vector<unsigned> freq(dictionary.size());
        for(u32 id:labels)++freq[id];
        std::vector<std::array<u32,maximum>> first(dictionary.size());
        std::vector<std::array<u8,maximum>> stable(dictionary.size());
        unsigned threshold=rule==1?2:rule==2?8:rule==3?32:rule==4?1:2;
        size_t folded=0;
        for(unsigned j=0;j<num;++j){
            const auto& src=col[j];
            for(unsigned i=0;i<src.size();i++){
                auto k=labels[src.row[i]];
                if(freq[k]<threshold||(rule==5&&j<4))continue;
                auto& r=first[k][j];
                if(!r){r=i+1;stable[k][j]=1;folded+=freq[k];}
                else if(stable[k][j]&&(src.values[r-1]!=src.values[i]||src.widths[r-1]!=src.widths[i])){
                    stable[k][j]=0;folded-=freq[k];
                }
            }
        }
        if(!folded)return;
        for(size_t id=0;id<dictionary.size();id++){
            if(freq[id]<threshold)continue;
            std::string next;auto& word=dictionary[id];
            unsigned j=0;size_t begin=0;
            while(j<maximum){
                size_t pos=word.find(char(mark),begin);
                if(pos==std::string::npos)break;
                auto end=Bundle::spec(word,pos+1);
                if(stable[id][j]){
                    next.append(word,begin,pos-begin);
                    auto ix=first[id][j]-1;
                    u64 x=col[j].values[ix];u8 w=col[j].widths[ix];
                    if(!word[pos+1]){
                        char z[24];size_t len=std::to_chars(z,z+24,x).ptr-z;
                        require(len<=w,"fixed value");next.append(w-len,'0');next.append(z,len);
                    }else{
                        Buffer b(128);size_t written=0;Bundle::print(b,written,word,pos+1,x);
                        next.append(reinterpret_cast<const char*>(b.data()),written);
                    }
                }else next.append(word,begin,end-begin);
                begin=end;++j;
            }
            next.append(word,begin,std::string::npos);word.swap(next);
        }
        std::array<Column,space> next;
        std::array<u32,maximum> idx{};
        unsigned used=0;
        for(unsigned t=0;t<rows();t++){
            auto id=labels[t];unsigned n=context[t]&63,y=0;
            for(unsigned j=0;j<n;j++){
                auto& src=col[j];auto i=idx[j]++;
                if(!stable[id][j])next[y++].add(t,src.values[i],src.widths[i]);
            }
            context[t]=(id<<6)|y;used=std::max(used,y);
        }
        num=used;col.swap(next);
    }
    // Cache-free bisection of the label dictionary. A new entry in either
    // class still gets the next physical label number, so the literal
    // program and all temporal coordinates remain invariant.
    Buffer events(unsigned plan,unsigned limit)const{
        u32 next=0,n=std::min<size_t>(limit,labels.size());
        Buffer data;data.reserve(n);
        if(!plan){
            for(unsigned t=0;t<n;t++){
                u32 a=labels[t];
                if(a==next){data.push_back(0);next++;}else putnum(data,a+1);
            }
            return data;
        }
        std::vector<u32> count(dictionary.size()),id(dictionary.size());
        for(unsigned t=0;t<n;t++)count[labels[t]]++;
        unsigned low=0,high=0;Buffer tail;
        for(unsigned t=0;t<n;t++){
            auto k=labels[t];
            if(count[k]>=plan){
                if(!id[k])id[k]=++high;
                putnum(data,id[k]);
            }else{
                data.push_back(0);
                if(plan>2){
                    putnum(tail,id[k]);
                    if(!id[k])id[k]=++low;
                }
            }
        }
        append(data,tail);return data;
    }
    u32 event_labels(Reader& rd,size_t n,unsigned plan){
        u32 used=0;
        if(!plan){
            for(u32 t=0;t<n;t++){
                u32 k=rd.count(used);
                labels.push_back(k?k-1:used++);
            }
            return used;
        }
        std::vector<u32> head(n),first,second;
        u32 known=0;
        for(u32 i=0;i<n;i++){
            head[i]=rd.count(known+1);
            if(head[i]>known)++known;
        }
        for(auto code:head){
            if(code){
                if(code>first.size())first.push_back(used++);
                labels.push_back(first[code-1]);
            }else{
                auto q=plan>2?rd.count(second.size()):0;
                if(q)labels.push_back(second[q-1]);
                else{labels.push_back(used++);if(plan>2)second.push_back(used-1);}
            }
        }
        return used;
    }
    void write(Buffer& out,unsigned header=0,unsigned choice=0,unsigned controller=0) const {
        out.push_back(mark);out.push_back(terminated);putnum(out,labels.size());
        unsigned pick=choice;
        if(choice==1){
            pick=0;
            if(dictionary.size()>64&&labels.size()>=1024){
                size_t shortest=~size_t(0);
                for(unsigned k:{0u,2u,8u,64u,512u}){
                    auto raw=events(k,16384);
                    size_t price=zpack(raw,1).size();
                    if(price+(k?8:0)<shortest){pick=k;shortest=price;}
                }
            }
        }
        u8 split=header&2;
        auto text=events(pick,~u32(0));Buffer compressed;
        if(controller&&dictionary.size()>=2&&labels.size()>=256){
            size_t threshold=(controller&32)?~size_t(0):xpack(text,1).size();
            if(threshold>93){
                auto projected=rank_code(labels,dictionary.size(),controller);
                if(projected.size()+88<threshold)compressed.swap(projected);
            }
        }
        out.push_back(split+(compressed.empty()?0:1));
        if(compressed.empty()){putnum(out,pick);append(out,text);}
        else {out.push_back(controller);putnum(out,compressed.size());append(out,compressed);}
        if(!split)for(auto& text:dictionary){
            putnum(out,text.size());
            append(out,View(reinterpret_cast<const u8*>(text.data()),text.size()));
        }
        else{
            Buffer descriptors;
            for(auto& text:dictionary){
                size_t start=0;
                for(unsigned j=0;j<maximum;j++){
                    auto pos=text.find(char(mark),start);if(pos==std::string::npos)break;
                    auto stop=Bundle::spec(text,pos+1);
                    append(out,View(reinterpret_cast<const u8*>(text.data()+start),pos+1-start));
                    append(descriptors,View(reinterpret_cast<const u8*>(text.data()+pos+1),stop-pos-1));
                    start=stop;
                }
                append(out,View(reinterpret_cast<const u8*>(text.data()+start),text.size()-start));
                out.push_back('\n');
            }
            append(out,descriptors);
        }
    }
    void read(Reader& rd,size_t n){
        mark=rd.get();u8 end=rd.get();require(end<2,"newline");terminated=end;
        size_t count=rd.count(n);labels.reserve(count);
        auto protocol=rd.get();require(protocol<=3,"scaffold layout");
        u32 next=0;
        if(protocol&1){
            auto model=rd.get();require(model<=63,"word distribution");next=decode_ranks(rd,labels,count,model);
        }else{
            auto plan=rd.count(10000000);require(plan!=1,"rare code");
            next=event_labels(rd,count,plan);
        }
        std::vector<unsigned> widths(next);dictionary.reserve(next);
        if(!(protocol&2))for(u32 i=0;i<next;i++){
            auto text=rd.take(rd.count(std::min(2*n,rd.left())));
            dictionary.emplace_back(reinterpret_cast<const char*>(text.data()),text.size());
            unsigned j=unsigned(Bundle::arity(dictionary.back(),mark));
            widths[i]=j;num=std::max(num,j);
        }else{
            std::vector<View> pieces;pieces.reserve(next);
            for(u32 i=0;i<next;i++){
                require(rd.left(),"short literal pool");
                auto p=rd.b.data()+rd.pos;
                auto q=static_cast<const u8*>(memchr(p,'\n',rd.left()));
                require(q&&size_t(q-p)<=n,"literal length");
                pieces.push_back(rd.take(q-p));rd.get();
            }
            for(u32 i=0;i<next;i++){
                auto v=pieces[i];std::string text;unsigned j=0;size_t pos=0;
                while(pos<v.size()&&j<maximum){
                    auto start=v.data()+pos;
                    auto stop=static_cast<const u8*>(memchr(start,mark,v.size()-pos));
                    if(!stop)break;
                    text.append(reinterpret_cast<const char*>(start),stop-start+1);
                    auto ar=rd.get();require(ar<=8,"descriptor arity");
                    text.push_back(char(ar));auto z=rd.take(2*ar);
                    if(ar)text.append(reinterpret_cast<const char*>(z.data()),z.size());
                    pos=size_t(stop+1-v.data());j++;
                }
                if(pos<v.size())text.append(reinterpret_cast<const char*>(v.data()+pos),v.size()-pos);
                dictionary.push_back(std::move(text));widths[i]=j;num=std::max(num,j);
            }
        }
        size_t seen=0;
        for(u32 t=0;t<count;t++){
            auto length=widths[labels[t]];context.push_back((labels[t]<<6)|length);seen+=length;require(seen<=n,"too many values");
            for(unsigned j=0;j<length;j++)col[j].row.push_back(t);
        }
    }
    // Resolve event channels using only the literal dictionary and its use
    // counts. Repeated roles within a record receive distinct indices.
    std::vector<std::vector<u8>> route;
    void allocate(unsigned rule,bool reading){
        if(rule==0||!num)return;
        require(rule<=8,"unknown channel rule");
        std::vector<u32> weight(dictionary.size());
        for(auto v:labels)weight[v]++;
        std::vector<std::vector<u64>> signatures(dictionary.size());
        std::unordered_map<u64,u32> freq;
        for(size_t id=0;id<dictionary.size();++id){
            const std::string& word=dictionary[id];
            size_t begin=0;
            auto& row=signatures[id];
            std::array<u32,maximum> seen{};
            while(row.size()<maximum){
                auto q=word.find(char(mark),begin);
                if(q==std::string::npos)break;
                size_t after=Bundle::spec(word,q+1);
                u32 h=1;
                auto mix=[&](u32 c){h=h*16777619u+c;};
                auto cls=[](u8 x){return alpha(x)?257u:x<=32?258u:u32(x);};
                if(rule==1||rule==2||rule==6){
                    mix(q==begin?259u:cls(word[q-1]));
                    if(rule!=1)mix(after==word.size()?260u:cls(word[after]));
                }
                if(rule==3||rule==4){
                    size_t len=std::min<size_t>(q-begin,rule==3?5:12);
                    for(size_t u=q-len;u<q;u++)mix(u8(word[u]));
                }
                if(rule==5)mix(Bundle::arity(word,mark));
                if(rule==7)mix(unsigned(row.size()));
                if(rule==8&&q!=begin&&word[q-1]!=' ')mix(cls(word[q-1]));
                u8 m=word[q+1];
                if(rule!=5&&m){
                    mix(270+m);mix(word[q+2]);
                    for(unsigned u=1;u<m;u++)mix(u8(word[q+2+2*u]));
                }
                if(rule==6)mix(unsigned(row.size()));
                u64 index=0;
                for(size_t t=0;t<row.size();t++)index+=(seen[t]==h);
                seen[row.size()]=h;
                u64 role=(u64(h)<<6)|index;
                row.push_back(role);freq[role]+=weight[id];begin=after;
            }
        }
        constexpr unsigned extra=space-maximum;
        std::vector<std::pair<u32,u64>> popular;
        for(auto [k,n]:freq)if(n>=std::max<u32>(32,rows()/150))popular.emplace_back(n,k);
        std::sort(popular.begin(),popular.end(),[](auto a,auto b){
            return a.first==b.first?a.second<b.second:a.first>b.first;
        });
        std::unordered_map<u64,u8> compact;
        for(unsigned i=0;i<std::min<size_t>(extra,popular.size());i++)compact[popular[i].second]=u8(i+maximum);
        std::array<u8,space> rank{};rank.fill(255);
        unsigned allocated=0;route.resize(dictionary.size());
        for(size_t id=0;id<dictionary.size();++id){
            auto& code=route[id];unsigned j=0;
            for(auto signature:signatures[id]){
                auto it=compact.find(signature);
                unsigned index=it==compact.end()?j:it->second;
                if(rank[index]==255)rank[index]=u8(allocated++);
                code.push_back(rank[index]);j++;
            }
        }
        std::array<Column,space> result;
        std::array<u32,maximum> index{};
        for(unsigned t=0;t<rows();t++){
            auto& path=route[labels[t]];
            for(unsigned j=0;j<path.size();j++){
                auto& src=col[j];u32 i=index[j]++;
                require(i<src.row.size()&&src.row[i]==t,"ordinal index");
                auto& dst=result[path[j]];
                require(dst.row.empty()||dst.row.back()<t,"channel collision");
                if(reading)dst.row.push_back(t);
                else dst.add(t,src.values[i],src.widths[i]);
            }
        }
        for(unsigned j=0;j<num;j++)require(index[j]==col[j].size(),"channel total");
        col.swap(result);num=allocated;
    }
    Buffer bytes(size_t n)const{
        Buffer out(n);size_t pos=0;
        std::array<u32,space> idx{};
        for(u32 t=0;t<rows();++t){
            auto& key=dictionary[labels[t]];size_t k=0;unsigned j=0;
            while(k<key.size()&&j<maximum){
                auto stop=key.find(char(mark),k);
                if(stop==std::string::npos)break;
                require(pos+stop-k<=n,"literal extent");
                if(stop>k){memcpy(out.data()+pos,key.data()+k,stop-k);pos+=stop-k;}
                u32 slot=route.empty()?j:route[labels[t]][j];
                const auto& c=col[slot];auto q=idx[slot]++;
                require(q<c.size()&&c.row[q]==t,"wrong event");
                auto v=c.values[q];u8 digits=c.widths[q];
                size_t advance=Bundle::spec(key,stop+1);
                if(key[stop+1]!=0){
                    Bundle::print(out,pos,key,stop+1,v);k=advance;++j;continue;
                }
                char buf[24];size_t written=std::to_chars(buf,buf+24,v).ptr-buf;
                size_t size=digits?digits:written;
                require(v<maxval&&written<=size&&size<=18&&pos+size<=n,"decimal extent");
                if(size>written)memset(out.data()+pos,'0',size-written);
                memcpy(out.data()+pos+size-written,buf,written);pos+=size;
                ++j;k=advance;
            }
            if(k<key.size()){
                require(pos+key.size()-k<=n,"final text extent");
                memcpy(out.data()+pos,key.data()+k,key.size()-k);pos+=key.size()-k;
            }
            if(t+1<rows()||terminated){require(pos<n,"row terminator");out[pos++]='\n';}
        }
        require(pos==n,"output size");return out;
    }
};
inline void put_width(Buffer& out,const Column& c){
    static constexpr auto p=[](){std::array<u64,19> v{1};for(unsigned k=1;k<19;k++)v[k]=10*v[k-1];return v;}();
    bool fixed=true,natural=true;
    for(unsigned i=0;i<c.size();i++){
        auto s=c.widths[i];fixed&=s==c.widths[0];natural&=s==1||c.values[i]>=p[s-1];
    }
    u8 tag=fixed?c.widths[0]:natural?0:19;
    out.push_back(tag);
    if(tag==19)for(unsigned i=0;i<c.size();i++){
        u8 t=c.widths[i];out.push_back((t>1&&c.values[i]<p[t-1])?t:0);
    }
}
inline void take_width(Reader& r,Column& c){
    auto mode=r.get();require(mode<=19,"width");
    if(mode==19){
        auto v=r.take(c.size());c.widths.assign(v.begin(),v.end());
    }else c.widths.assign(c.size(),mode);
}
// A zero-order event clock. Only entire byte-identical records repeat,
// including their newline state. Its payload is paid in the containing frame.
inline Buffer pack_intervals(View raw,Buffer& out,bool permit){
    if(!permit||raw.size()<1024){out.push_back(0);return {};}
    auto end_of=[&](size_t k){
        auto next=static_cast<const u8*>(memchr(raw.data()+k,'\n',raw.size()-k));
        return next?size_t(next-raw.data())+1:raw.size();
    };
    size_t start=0,previous=0,duplicates=0,seen=0;
    while(start<raw.size()&&seen<2048){
        size_t end=end_of(start);
        if(seen&&start-previous==end-start&&!memcmp(raw.data()+previous,raw.data()+start,end-start))++duplicates;
        previous=start;start=end;++seen;
    }
    if(duplicates*16<seen){out.push_back(0);return {};}
    Buffer distinct,lengths;
    for(size_t i=0;i<raw.size();){
        auto j=end_of(i);size_t length=j-i;u32 repeat=0;
        append(distinct,raw.subspan(i,length));
        while(j+length<=raw.size()&&raw[i+length-1]=='\n'&&!memcmp(raw.data()+i,raw.data()+j,length)){
            ++repeat;j+=length;
        }
        putnum(lengths,repeat);i=j;
    }
    if(distinct.size()+lengths.size()+16>=raw.size()){out.push_back(0);return {};}
    out.push_back(1);putnum(out,distinct.size());putnum(out,lengths.size());append(out,lengths);return distinct;
}
inline Buffer duplicate(View sparse,View intervals,size_t n){
    Reader r{intervals};Buffer b;b.reserve(n);
    for(size_t k=0;k<sparse.size();){
        auto stop=static_cast<const u8*>(memchr(sparse.data()+k,'\n',sparse.size()-k));
        auto end=stop?size_t(stop-sparse.data())+1:sparse.size();
        size_t times=1+r.count(n);
        require((end-k)*times<=n-b.size(),"expanded length");
        require(times==1||stop,"invalid terminal repetition");
        for(size_t q=0;q<times;q++)append(b,sparse.subspan(k,end-k));
        k=end;
    }
    r.end();require(b.size()==n,"byte count");return b;
}


inline void write_residuals(Buffer& out,const std::vector<u64>& v,bool sparse){
    if(!sparse){for(auto x:v)putnum(out,x);return;}
    for(size_t i=0;i<v.size();){
        auto b=i;while(i<v.size()&&!v[i])i++;
        putnum(out,i-b);
        if(i<v.size())putnum(out,v[i++]-1);
    }
}
inline std::vector<u64> get_residuals(Reader& r,size_t n,bool sparse){
    std::vector<u64> out(n);
    if(!sparse){for(auto& x:out)x=r.count(8000000000000000000ull);return out;}
    for(size_t i=0;i<n;){
        i+=r.count(n-i);
        if(i<n)out[i++]=1+r.count(8000000000000000000ull);
    }
    return out;
}
inline Buffer dictionary(const Column& c,unsigned n){
    Buffer b;std::unordered_map<u64,u32> seen;
    std::vector<u64> v;
    for(unsigned t=0;t<n;t++){
        auto x=c.values[t];auto [it,newval]=seen.try_emplace(x,u32(v.size()));
        if(newval){v.push_back(x);b.push_back(0);}
        else putnum(b,1+it->second);
    }
    Int prev=0;
    for(u64 x:v){putnum(b,fold(Int(x)-prev));prev=Int(x);}
    return b;
}
inline void unbook(Reader& r,Column& c){
    auto n=c.size();c.values.resize(n);
    u32 count=0;
    for(auto& x:c.values){
        auto k=r.count(count);
        x=k?k-1:count++;
    }
    std::vector<u64> dict(count);Int p=0;
    for(auto& z:dict){
        p+=unfold(r.count(2*maxval));
        require(p>=0&&u64(p)<maxval,"book range");z=u64(p);
    }
    for(auto& x:c.values)x=dict[x];
}
inline void planes(Buffer& out,const std::vector<u64>& v){
    u64 u=0;for(auto x:v)u|=x;
    u8 len=u8((std::bit_width(u)+7)/8);out.push_back(len);
    for(unsigned t=0;t<len;t++)for(auto x:v)out.push_back(u8(x>>(8*t)));
}
inline std::vector<u64> unplane(Reader& r,size_t n){
    u8 len=r.get();require(len<=8&&n*len<=r.left(),"byte planes");std::vector<u64> v(n);
    for(unsigned t=0;t<len;t++)for(auto& x:v)x|=u64(r.get())<<(8*t);
    for(auto x:v)require(x<=8000000000000000000ull,"magnitude bound");
    return v;
}
inline void runs(Buffer& out,const std::vector<u64>& v){
    // An innovation streak with constant residual may be a sustained
    // completion of a nonzero expert. Its extent is independent of value.
    for(size_t i=0;i<v.size();){
        auto b=i++;while(i<v.size()&&v[i]==v[b])++i;
        putnum(out,v[b]);putnum(out,i-b-1);
    }
}
inline std::vector<u64> unruns(Reader& r,size_t n){
    std::vector<u64> v;v.reserve(n);
    while(v.size()<n){
        auto x=r.count(8000000000000000000ull);
        auto m=r.count(n-v.size()-1)+1;v.insert(v.end(),m,x);
    }
    return v;
}






// A clock is recognized by how it is printed, never by an input name.
// Date fragments are opaque program literals. Ticks have no time-zone or
// ordering assumption. The stored precision is the exact decimal precision.
struct Civil {
    u8 marker=0;size_t rest=0;
    std::vector<std::string> shapes;
    std::vector<u32> labels;
    std::array<Column,10> channel;
    struct Stamp {size_t start=0,stop=0;u64 ticks=0;u8 resolution=0;std::string shape;};
    inline static bool two(View v,size_t i){return digit(v[i])&&digit(v[i+1]);}
    inline static unsigned pair(View v,size_t i){return 10*(v[i]-'0')+(v[i+1]-'0');}
    inline static bool date_join(u8 x){return x=='/'||x=='-'||x=='.';}
    static bool name(View v,size_t p,bool month){
        if(p+3>v.size())return false;
        auto k=std::string_view(reinterpret_cast<const char*>(v.data()+p),3);
        constexpr std::string_view months="JanFebMarAprMayJunJulAugSepOctNovDec";
        constexpr std::string_view days="MonTueWedThuFriSatSun";
        auto pos=(month?months:days).find(k);return pos!=std::string_view::npos&&pos%3==0;
    }
    static size_t anchor(View v,size_t p){
        if(p<5)return p;
        auto sep=v[p-1];
        if(sep!='T'&&sep!=' '&&sep!=':'&&sep!='-')return p;
        // Recognize the punctuation pattern of two/three numeric fields,
        // a day and abbreviated month, or an abbreviated month and day.
        size_t q=p-1;
        if(q>=10&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8)&&two(v,q-10))
            return q-10;
        if(q>=11&&date_join(v[q-5])&&v[q-9]==v[q-5]&&two(v,q-2)&&two(v,q-4)&&two(v,q-11)&&name(v,q-8,true))
            return q-11;
        if(q>=8&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8))
            return q-8;
        if(q>=5&&date_join(v[q-3])&&two(v,q-2)&&two(v,q-5))return q-5;
        if(q>=5&&digit(v[q-1])){
            size_t b=q-1;if(b&&digit(v[b-1]))--b;
            unsigned space=0;while(b&&v[b-1]==' '&&space<2){++space;--b;}
            if(space&&b>=3&&name(v,b-3,true)){
                b-=3;if(b>=4&&v[b-1]==' '&&name(v,b-4,false))b-=4;
                return b;
            }
        }
        return p;
    }
    static bool extract(View row,unsigned option,Stamp& s){
        if(row.size()<8)return false;
        size_t limit=std::min<size_t>(option>=4?512:96,row.size()-8);
        for(size_t i=0;i<=limit;i++){
            auto split=row[i+2];
            if(split!=':'&&!((option==3||option==4||option==6)&&split=='.'))continue;
            if(row[i+5]!=split||!two(row,i)||!two(row,i+3)||!two(row,i+6))continue;
            if((i&&digit(row[i-1]))||(i+8<row.size()&&digit(row[i+8])))continue;
            auto a=pair(row,i),b=pair(row,i+3),c=pair(row,i+6);
            if(a>=24||b>=60||c>=60)continue;
            size_t stop=i+8;u64 value=(a*60+b)*60+c;
            unsigned precision=0;u8 fraction=0;
            if(stop+1<row.size()&&(row[stop]=='.'||row[stop]==',')&&digit(row[stop+1])){
                fraction=row[stop++];
                while(stop<row.size()&&digit(row[stop])&&precision<10){value=10*value+row[stop++]-'0';precision++;}
                if(precision>9)continue;
            }
            if(split!=':'&&precision<3)continue;
            s.start=option>=2?anchor(row,i):i;
            if(option==5||option==6){
                bool contains_text=false;
                for(auto j=s.start;j<i;j++)if(alpha(row[j])&&row[j]!='T')contains_text=true;
                if(!contains_text)s.start=i;
            }
            s.stop=stop;s.ticks=value;s.resolution=u8(precision);
            s.shape.clear();s.shape.push_back(char(precision));s.shape.push_back(char(split));s.shape.push_back(char(fraction));
            s.shape.append(reinterpret_cast<const char*>(row.data()+s.start),i-s.start);
            return true;
        }
        return false;
    }
    static View line(View raw,size_t& pos){
        auto start=pos;auto q=static_cast<const u8*>(memchr(raw.data()+pos,'\n',raw.size()-pos));
        size_t stop=q?size_t(q-raw.data()):raw.size();pos=stop+bool(q);return raw.subspan(start,stop-start);
    }
    Buffer prepare(View raw,unsigned option){
        if(!option||raw.size()<16)return {};
        unsigned hits=0,probe=0;
        Stamp stamp;
        for(size_t start=0;start<raw.size()&&probe<768;probe++){
            auto row=line(raw,start);hits+=extract(row,option,stamp);
        }
        if(hits*6<probe)return {};
        for(u8 k:{6,7,8,11,12,14,15,16,17,18,19,20,21,22,23,24})
            if(!memchr(raw.data(),k,raw.size())){marker=k;break;}
        if(!marker)return {};
        Buffer tmp;tmp.reserve(raw.size());
        std::unordered_map<std::string,u32> keys;
        for(size_t pos=0;pos<raw.size();){
            size_t begin=pos;auto row=line(raw,pos);
            if(!extract(row,option,stamp)){labels.push_back(0);append(tmp,raw.subspan(begin,pos-begin));continue;}
            auto [it,fresh]=keys.try_emplace(stamp.shape,u32(keys.size()+1));
            if(fresh)shapes.push_back(stamp.shape);
            channel[stamp.resolution].add(u32(labels.size()),stamp.ticks,16);
            labels.push_back(it->second);
            append(tmp,row.first(stamp.start));tmp.push_back(marker);
            append(tmp,raw.subspan(begin+stamp.stop,pos-begin-stamp.stop));
        }
        rest=tmp.size();return tmp;
    }
    void write(Buffer& out)const{
        out.push_back(marker);if(!marker)return;
        putnum(out,rest);putnum(out,shapes.size());
        for(auto& s:shapes){
            putnum(out,s.size());append(out,View(reinterpret_cast<const u8*>(s.data()),s.size()));
        }
        for(auto z:labels)putnum(out,z);
    }
    void read(Reader& rd,size_t size,unsigned rows){
        marker=rd.get();if(!marker){rest=size;return;}
        rest=rd.count(size);
        auto n=rd.count(rows);
        for(u32 j=0;j<n;j++){
            auto v=rd.take(rd.count(40));
            require(v.size()>=3&&v[0]<=9,"clock program");
            shapes.emplace_back(reinterpret_cast<const char*>(v.data()),v.size());
        }
        for(u32 i=0;i<rows;i++){
            u32 z=rd.count(n);labels.push_back(z);
            if(z)channel[u8(shapes[z-1][0])].row.push_back(i);
        }
    }
    Buffer restore(View packed,size_t size)const{
        require(marker&&packed.size()==rest,"clock buffer");
        Buffer out;out.reserve(size);std::array<u32,10> rank{};size_t i=0;
        auto emit=[&](unsigned d){out.push_back(u8('0'+d/10));out.push_back(u8('0'+d%10));};
        for(auto z:labels){
            require(i<packed.size(),"clock row count");
            auto s=i;auto row=line(packed,i);
            if(!z){append(out,packed.subspan(s,i-s));continue;}
            auto loc=std::find(row.begin(),row.end(),marker);require(loc!=row.end(),"clock field absent");
            auto pos=size_t(loc-row.begin());
            append(out,row.first(pos));auto& shape=shapes[z-1];auto prec=u8(shape[0]);
            auto x=channel[prec].values[rank[prec]++];
            char digits[10];
            for(unsigned k=prec;k-->0;){digits[k]=char('0'+x%10);x/=10;}
            require(x<86400,"time of day");
            append(out,View(reinterpret_cast<const u8*>(shape.data()+3),shape.size()-3));
            emit(x/3600);out.push_back(shape[1]);emit((x/60)%60);out.push_back(shape[1]);emit(x%60);
            if(prec){out.push_back(shape[2]);out.insert(out.end(),digits,digits+prec);}
            append(out,packed.subspan(s+pos+1,i-s-pos-1));
        }
        require(i==packed.size()&&out.size()==size,"clock expansion");return out;
    }
};
struct Config{
    unsigned roles=2,lex=7,hex=1,bundle=1,dormant=1,calendar=2,header=1;
    bool lattice=true,ordered=true,complete=true,unconditional=true;
    unsigned tax=128;
    unsigned trial=2048,model=31,threshold=104,pace=0,timeview=5,atoms=4,wordmodel=31,proposal=63,centers=6,guard=7;
    bool packed=true,streaks=true,intervals=true,impulses=true,tagged=true;
    bool force=false,all=false;
};

enum Representation:u8{Raw,Step,Slope,Flip,Low,Wrap,Table,rep_count};
enum Kind:u8{Variable,Gap,Plane,Uniform,kind_count};
inline std::vector<u64> transform(const Column& c,unsigned n,Representation rep,Buffer& out){
    std::vector<u64> values;values.reserve(n);Int lo=0,span=0;
    if(rep==Low||rep==Wrap){
        auto range=std::minmax_element(c.values.begin(),c.values.begin()+n);
        lo=Int(*range.first);span=Int(*range.second)-lo+1;
        putnum(out,u64(lo));if(rep==Wrap)putnum(out,u64(span));
    }
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        auto x=Int(c.values[i]);Int diff=x-prev;
        u64 v;
        if(rep==Raw)v=u64(x);
        else if(rep==Step)v=fold(diff);
        else if(rep==Slope)v=fold(diff-step);
        else if(rep==Flip)v=u64(x)^u64(prev);
        else if(rep==Low)v=u64(x-lo);
        else{
            auto delta=diff;
            if(delta>span/2)delta-=span;else if(delta<-(span/2))delta+=span;
            v=fold(delta);
        }
        values.push_back(v);prev=x;step=diff;
    }
    return values;
}
inline void encode_values(Buffer& dest,const std::vector<u64>& v,Kind mode){
    if(mode==Plane)planes(dest,v);
    else if(mode==Uniform)runs(dest,v);
    else write_residuals(dest,v,mode==Gap);
}
inline size_t estimate(View v){
    if(v.size()<56)return v.size();
    return std::min(v.size(),zpack(v,1).size());
}
inline u8 choose(const Column& c,const Config& cfg,size_t* objective=nullptr){
    unsigned n=std::min<size_t>(cfg.trial,c.size());size_t best=~size_t(0);u8 chosen=Step;
    for(unsigned rep=0;rep<rep_count;rep++){
        if(!cfg.packed&&rep!=Step)continue;
        if(rep==Table){
            if(n<24)continue;
            auto u=estimate(dictionary(c,n));
            if(u<best){best=u;chosen=Table;}
            continue;
        }
        Buffer header;auto v=transform(c,n,Representation(rep),header);
        u32 exact=0,repeat=0;
        for(unsigned t=0;t<n;t++){exact+=v[t]==0;repeat+=t>0&&v[t]==v[t-1];}
        for(unsigned m=0;m<kind_count;m++){
            if(!cfg.packed&&m!=Variable)continue;
            if(m==Gap&&exact*4<n)continue;
            if(m==Uniform&&(repeat*3<n||!cfg.streaks))continue;
            if(m==Plane&&n<8)continue;
            Buffer bytes(header);encode_values(bytes,v,Kind(m));
            auto cost=estimate(bytes);
            if(cost<best){best=cost;chosen=u8(rep+8*m);}
        }
    }
    if(objective)*objective=best;
    return chosen;
}
inline void write_wire(Buffer& out,const Column& c,u8 id){
    out.push_back(id);
    auto rep=Representation(id%8);
    if(rep==Table){append(out,dictionary(c,c.size()));return;}
    auto v=transform(c,c.size(),rep,out);
    encode_values(out,v,Kind(id/8));
}
inline void take(Reader& r,Column& c){
    take_width(r,c);auto tag=r.get();require(tag/8<kind_count&&tag%8<rep_count,"representation");
    auto rep=Representation(tag%8);auto form=Kind(tag/8);
    if(rep==Table){unbook(r,c);return;}
    auto n=c.size();Int lo=0,span=0;
    if(rep==Low||rep==Wrap)lo=Int(r.count(maxval-1));
    if(rep==Wrap){span=Int(r.count(maxval-lo));require(span>0,"zero span");}
    auto v=form==Plane?unplane(r,n):form==Uniform?unruns(r,n):get_residuals(r,n,form==Gap);
    c.values.resize(n);
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        u64 y=v[i];require(y<=4*maxval,"innovation overflow");Int x=0;
        switch(rep){
            case Raw:x=Int(y);break;
            case Step:x=prev+unfold(y);break;
            case Slope:x=prev+step+unfold(y);break;
            case Flip:x=Int(y^u64(prev));break;
            case Low:x=lo+Int(y);break;
            case Wrap:
                x=prev+unfold(y);
                if(x>=lo+span)x-=span;else if(x<lo)x+=span;
                require(x>=lo&&x<lo+span,"wrap");break;
            default:require(false,"representation");
        }
        require(x>=0&&x<Int(maxval),"scalar bounds");step=x-prev;prev=x;
        c.values[i]=u64(x);
    }
}


// Each new column sees the public observation times and only the earlier
// reconstructed columns. A gap in observation is not a measured zero.
struct Population {
    const Ledger& d;
    std::vector<u8> cross;
    std::vector<u8> counts;
    std::vector<Int> prior;
    std::vector<u8> return_lag,local_phase;
    explicit Population(const Ledger& src):d(src),cross(d.rows()),counts(d.rows()),prior(d.rows(),-1),return_lag(d.rows()),local_phase(d.rows()){
        std::vector<u32> last(d.dictionary.size(),missing);
        for(u32 t=0;t<d.rows();t++){
            auto& a=last[d.labels[t]];
            return_lag[t]=a==missing?15:std::min<unsigned>(14,std::bit_width(t-1-a));
            a=t;
        }
    }
    void times(const Column& c){
        u64 prev=0;
        for(u32 i=0;i<c.size();i++){
            auto x=c.values[i];
            auto k=x<prev?31u:std::min<unsigned>(30,std::bit_width(x-prev));
            local_phase[c.row[i]]=u8(k+1);prev=x;
        }
    }
    void update(const Column& c){
        u64 previous=0;
        for(unsigned i=0;i<c.size();i++){
            auto t=c.row[i];bool edge=(c.values[i]!=previous);previous=c.values[i];
            cross[t]=u8(cross[t]*2+edge);
            prior[t]=Int(c.values[i]);if(edge&&counts[t]!=255)++counts[t];
        }
    }
};
// Integer interpolation with fixed prior counts. Renormalization only
// acts on an already observed bin, and never suppresses a possible bit.
struct Counter {
    u16 silent=0,total=0;
    inline u32 conditional(u32 prior,u32 scale)const{
        return average(silent*post::total+prior*scale+(total+scale)/2,total+scale);
    }
    inline void update(bool pulse){
        if(total==3500){total=1750;silent=(silent+1)/2;}
        ++total;silent+=!pulse;
    }
};
struct Context{
    unsigned flags=31;
    Counter overall{};
    std::array<Counter,32> old{};
    std::array<Counter,128> history{};
    std::array<Counter,1024> age{},elapsed{};
    std::array<Counter,4096> coupled{},role{};
    std::array<Counter,512> any{};
    std::array<Counter,2048> wall{},reentry{};
    u32 recent=0,previous=0,previous_tag=missing,since=0,span=0;
    explicit Context(unsigned mode):flags(mode){}
    template<class Coder>
    bool apply(Coder& work,const Population& pop,u32 t,bool target){
        u32 label=pop.d.labels[t];unsigned gap=t+1-previous;
        u32 opportunities=std::min<unsigned>(31u,std::bit_width(since));
        unsigned g=std::min<unsigned>(7u,std::bit_width(gap-1));
        unsigned delta=std::min<unsigned>(31u,std::bit_width(t+1-span));
        u32 local=(label==previous_tag?0u:1u);
        u32 run=(recent&3u);
        u32 key=(label*2654435761u)>>24;
        u32 cross=(pop.cross[t]&15u);
        auto& c=old[opportunities];
        auto& h=history[recent&127];
        auto& a=age[(opportunities*8+g)*4+run];
        auto& e=elapsed[(delta*4+run)*8+g];
        auto& x=coupled[((cross*2+local)*4+run)*32+opportunities];
        auto& y=role[(key*2+local)*8+(recent&7)];
        auto& f=any[(cross*4+run)*8+std::min<u32>(7,pop.counts[t])];
        auto& w=wall[(u32(pop.local_phase[t])*8+g)*4+run];
        auto& b=reentry[(u32(pop.return_lag[t])*32+opportunities)*4+run];
        auto initial=overall.conditional(post::half,1);auto q=initial;
        if(flags&1)q=c.conditional(q,3);
        if(flags&2)q=h.conditional(q,8);
        if(flags&4){
            auto candidate=a.conditional(q,12);
            auto alternate=e.conditional(q,12);
            q=(candidate+alternate+1)/2;
        }
        if(flags&8){auto a=f.conditional(q,12);q=x.conditional((3*q+a+2)/4,18);}
        if((flags&32)&&pop.local_phase[t])q=w.conditional(q,18);
        if(flags&64)q=b.conditional(q,12);
        if(flags&16)q=y.conditional(q,24);
        bool pulse=work.step(std::clamp(q,1u,post::total-1),target);
        overall.update(pulse);
        if(flags&1)c.update(pulse);
        if(flags&2)h.update(pulse);
        if(flags&4){a.update(pulse);e.update(pulse);}
        if(flags&8){f.update(pulse);x.update(pulse);}
        if((flags&32)&&pop.local_phase[t])w.update(pulse);
        if(flags&64)b.update(pulse);
        if(flags&16)y.update(pulse);
        recent=recent*2+pulse;previous_tag=label;previous=t+1;
        if(pulse){since=0;span=t+1;}else ++since;
        return pulse;
    }
};
enum Source:u8{Level,Motion,Curvature,Class,LevelTag,source_count};
// Only nonzero events contribute marks. Class models see past values at
// the same recoverable shape. No predictor path must be transmitted.
inline std::vector<u64> pulses(const Population& pop,const Column& c,Source k,unsigned n){
    std::vector<Int> memory;
    if(k==Class||k==LevelTag)memory.resize(pop.d.dictionary.size());
    std::vector<u64> v(n);Int previous=0,step=0;
    for(unsigned i=0;i<n;i++){
        Int x=Int(c.values[i]);auto tag=pop.d.labels[c.row[i]];
        if(k==Level)v[i]=u64(x);
        else if(k==Motion)v[i]=fold(x-previous);
        else if(k==Curvature)v[i]=fold(x-previous-step);
        else{
            Int old=memory[tag];
            v[i]=k==Class?fold(x-old):u64(x==old?0:x+1);
            memory[tag]=x;
        }
        step=x-previous;previous=x;
    }
    return v;
}
inline void unpulse(const Population& pop,Column& c,Source k,const std::vector<u64>& v){
    auto n=c.size();c.values.resize(n);
    std::vector<Int> memory;
    if(k==Class||k==LevelTag)memory.resize(pop.d.dictionary.size());
    Int previous=0,step=0;
    for(unsigned i=0;i<n;i++){
        require(v[i]<=4*maxval,"pulse bound");
        auto tag=pop.d.labels[c.row[i]];Int x;
        if(k==Level)x=Int(v[i]);
        else if(k==Motion)x=previous+unfold(v[i]);
        else if(k==Curvature)x=step+previous+unfold(v[i]);
        else{
            auto old=memory[tag];
            x=k==Class?old+unfold(v[i]):v[i]?Int(v[i]-1):old;
            memory[tag]=x;
        }
        require(x>=0&&x<Int(maxval),"pulse range");
        step=x-previous;previous=x;c.values[i]=u64(x);
    }
}
inline Buffer split(const Population& pop,const Column& c,const std::vector<u64>& v,unsigned flags){
    Context h(flags);post::Encoder stream;Buffer marks;
    for(unsigned i=0;i<v.size();i++){
        auto x=v[i];bool event=h.apply(stream,pop,c.row[i],x!=0);
        if(event)putnum(marks,x-1);
    }
    auto a=stream.finish();
    Buffer answer;putnum(answer,a.size());append(answer,a);append(answer,marks);
    return answer;
}
inline std::vector<u64> join(Reader& r,const Population& pop,const Column& c,unsigned flags){
    Context h(flags);post::Decoder stream(r.take(r.count(r.left())));
    std::vector<u64> v(c.size());
    for(unsigned i=0;i<c.size();i++){
        if(h.apply(stream,pop,c.row[i],false))v[i]=1+r.count(4*maxval-1);
    }
    stream.finish();return v;
}



// Censored mark supports. Symbol 0 is considered first, followed by
// frequent innovations in pick order. A rejected alternative exposes the
// next one. A success advances no later clock in this row.
inline std::vector<u64> select_atoms(const std::vector<u64>& values,unsigned cap){
    std::vector<u64> set;if(!cap)return set;
    unsigned freq[256]{};
    for(auto x:values)if(x<256)freq[x]++;
    if(freq[0]>=values.size()/100)set.push_back(0);
    for(unsigned i=set.size();i<cap;i++){
        unsigned k=unsigned(std::max_element(freq+1,freq+256)-freq);
        if(freq[k]*50<values.size()||!freq[k])break;
        set.push_back(k);freq[k]=0;
    }
    return set;
}
inline Buffer distribute(const Population& pop,const Column& c,const std::vector<u64>& v,unsigned flags,const std::vector<u64>& set){
    unsigned m=set.size();require(m&&m<=8,"empty atoms");
    std::vector<Context> rows;rows.reserve(m);for(unsigned j=0;j<m;j++)rows.emplace_back(flags);
    post::Encoder stream;Buffer tail;
    for(unsigned i=0;i<v.size();i++){
        auto x=v[i];unsigned j=0;
        while(j<m&&rows[j].apply(stream,pop,c.row[i],x!=set[j]))++j;
        if(j==m)putnum(tail,x-unsigned(set[0]==0));
    }
    auto mass=stream.finish();
    Buffer out;out.push_back(u8(m));for(auto z:set)out.push_back(u8(z));putnum(out,mass.size());
    append(out,mass);append(out,tail);return out;
}
inline std::vector<u64> compose(Reader& r,const Population& pop,const Column& c,unsigned flags){
    auto m=r.get();require(m&&m<=8,"atom count");auto set=r.take(m);
    std::vector<Context> rows;rows.reserve(m);for(unsigned j=0;j<m;j++)rows.emplace_back(flags);
    post::Decoder stream(r.take(r.count(r.left())));
    std::vector<u64> v(c.size());
    for(size_t i=0;i<c.size();i++){
        unsigned j=0;
        while(j<m&&rows[j].apply(stream,pop,c.row[i],false))++j;
        v[i]=j<m?set[j]:r.count(4*maxval)+unsigned(set[0]==0);
    }
    stream.finish();return v;
}


// The opportunity clock of an event refers only to eligible tests.
// Structurally absent and already rejected values do not advance it.
// The final conditional law is over the numeric payload after survival.
enum Event:u8{Hold,Label,Other,Conditional,Alternate,Shift,Count};
struct Matches{
    std::vector<Int> same;
    struct Entry{u64 key=~u64(0);Int val=-1;};
    std::vector<Entry> table;
    Int last=-1,older=-1,previous=-1;
    Matches(const Population& p,unsigned n):same(p.d.dictionary.size(),-1){
        table.resize(std::clamp(std::bit_ceil(n*2u),32u,32768u));
    }
    std::array<Int,Count> prepare(u32 label,Int anchor){
        auto& entry=table[scramble(u64(anchor))&(table.size()-1)];
        Int join=anchor>=0&&entry.key==u64(anchor)?entry.val:-1;
        Int shift=last>=0&&previous>=0&&anchor>=0?last+anchor-previous:-1;
        return {last,same[label],anchor,join,older,shift};
    }
    void next(u32 label,Int anchor,Int curr){
        if(anchor>=0)table[scramble(u64(anchor))&(table.size()-1)]={u64(anchor),curr};
        previous=anchor;older=last;last=curr;same[label]=curr;
    }
};
inline Int center(unsigned scheme,const std::array<Int,Count>& offers){
    if(scheme==0)return 0;
    auto p=offers[scheme-1];return p<0||p>=Int(maxval)?0:p;
}

// Latent response causes. A test is exposed only when earlier causes
// neither explained the observed value nor offered an identical value.
// Every eligible order is a simple path in the subset lattice.
struct Order {
    u32 word=0;
    static Order natural(unsigned eligible){
        Order o;
        for(unsigned j=Count;j-->0;)if((eligible>>j)&1)o.word=(o.word<<3)|(j+1);
        return o;
    }
    std::array<u8,Count+1> read()const{
        std::array<u8,Count+1> list{};list.fill(Count);u32 hit=0,n=0;
        for(u32 w=word;w;w>>=3){
            auto d=(w&7);require(d&&d<=Count&&!((hit>>(d-1))&1),"event order");
            list[n++]=u8(d-1);hit|=1u<<(d-1);
        }
        return list;
    }
};
inline Int tail_cost(Int x,Int base,unsigned code){
    auto magnitude=code?fold(x-base):u64(x);
    return 1+2*(std::bit_width(magnitude+1)-1);
}
constexpr unsigned subsets=1u<<Count;
struct Search {
    using Row=std::array<Int,subsets>;
    std::array<Row,Count> exposure{},hits{};
    std::array<Row,Count+1> tail{};
    u32 size=0;
    std::vector<Int> logfact{0};
    static constexpr Int unit=1024;
    void see(Int x,const std::array<Int,Count>& guesses){
        u32 cover=0;
        for(unsigned k=0;k<Count;k++)if(guesses[k]==x)cover|=1u<<k;
        for(unsigned k=0;k<Count;k++){
            auto v=guesses[k];if(v<0||v>=Int(maxval))continue;
            u32 forbidden=cover;
            for(unsigned j=0;j<Count;j++)if(guesses[j]==v)forbidden|=1u<<j;
            ++exposure[k][forbidden];
            if(v==x)++hits[k][forbidden];
        }
        for(unsigned j=0;j<=Count;j++)tail[j][cover]+=tail_cost(x,center(j,guesses),j);
        size++;
    }
    // zeta[M] sums exactly the counts whose forbidden set is contained
    // in M. Reverse the index so the query takes the earlier prefix.
    static void zeta(Row& row){
        for(unsigned b=1;b<subsets;b*=2)
            for(unsigned m=0;m<subsets;m++)if(m&b)row[m]+=row[m^b];
        std::reverse(row.begin(),row.end());
    }
    void finish(){
        for(auto& r:exposure)zeta(r);
        for(auto& r:hits)zeta(r);
        for(auto& r:tail)zeta(r);
        logfact.resize(size+2);
        for(unsigned i=1;i<=size+1;i++)logfact[i]=logfact[i-1]+Int(std::llround(unit*std::log2(double(i))));
    }
    Int price(unsigned s,unsigned j,unsigned tax)const{
        Int n=exposure[j][s],h=hits[j][s];
        // Negative log probability of a binary sequence integrated over
        // a uniform beta prior. Table entries are rounded per factor.
        return logfact[n+1]-logfact[h]-logfact[n-h]+3*unit+tax*n;
    }
    struct Solution{Int value;Order order;u8 center;unsigned used;};
    Solution solve(unsigned eligible,unsigned centers,unsigned tax,bool complete)const{
        constexpr Int inf=1ll<<60;
        Row score;score.fill(inf);score[0]=0;
        std::array<u32,subsets> via{};
        Solution best{inf,{},0,0};
        for(unsigned s=0;s<subsets;s++){
            if(s&~eligible)continue;
            if(!complete||s==eligible)for(unsigned k=0;k<=centers;k++){
                Int candidate=score[s]+unit*tail[k][s];
                if(candidate<best.value)best={candidate,{via[s]},u8(k),s};
            }
            for(unsigned j=0;j<Count;j++){
                if(!((eligible>>j)&1)||((s>>j)&1))continue;
                u32 to=s|(1u<<j);
                auto x=score[s]+price(s,j,tax);
                if(x<score[to]){
                    score[to]=x;
                    via[to]=via[s]|((j+1)<<(3*std::popcount(s)));
                }
            }
        }
        return best;
    }
};
inline Order propose(const Population& p,const Column& c,unsigned n,const Config& cfg){
    if(!cfg.lattice)return Order::natural(cfg.proposal);
    Search path;Matches state(p,n);
    for(unsigned i=0;i<n;i++){
        auto index=c.row[i];auto label=p.d.labels[index];Int a=p.prior[index],x=Int(c.values[i]);
        path.see(x,state.prepare(label,a));state.next(label,a,x);
    }
    path.finish();
    auto sol=path.solve(cfg.proposal,cfg.centers,cfg.tax,cfg.complete);
    return cfg.ordered?sol.order:Order::natural(sol.used);
}
template<bool send,class Coder>
inline Buffer occurrences(Coder& stream,const Population& p,const Column& c,unsigned n,
               unsigned flags,Order order,unsigned scheme,Reader* r,std::vector<u64>* result,std::vector<Buffer>* trials=nullptr){
    std::vector<Context> models;models.reserve(Count);
    for(unsigned i=0;i<Count;i++)models.emplace_back(flags);
    Matches state(p,n);Buffer marks;auto stages=order.read();
    for(unsigned i=0;i<n;i++){
        u32 row=c.row[i],label=p.d.labels[row];Int anchor=p.prior[row];
        auto choices=state.prepare(label,anchor);
        Int x=-1;u32 exposed=0;
        if constexpr(send)x=Int(c.values[i]);
        bool known=false;
        for(unsigned k:stages){
            if(k==Count)break;
            Int candidate=choices[k];if(candidate<0||candidate>=Int(maxval))continue;
            bool redundant=false;
            for(unsigned z=0;z<Count;z++)if(((exposed>>z)&1)&&choices[z]==candidate){redundant=true;break;}
            if(redundant)continue;
            exposed|=1u<<k;
            if(!models[k].apply(stream,p,row,candidate!=x)){
                x=candidate;known=true;break;
            }
        }
        if(!known){
            auto base=center(scheme,choices);
            if constexpr(send){
                if(trials){
                    for(unsigned j=0;j<trials->size();j++){
                        auto b=center(j,choices);
                        putnum((*trials)[j],j?fold(x-b):u64(x));
                    }
                }else putnum(marks,scheme?fold(x-base):u64(x));
            }
            else{
                auto w=r->count(2*maxval);
                x=scheme?base+unfold(w):Int(w);
                require(x>=0&&x<Int(maxval),"new occurrence");
            }
        }
        state.next(label,anchor,x);
        if constexpr(!send)(*result)[i]=u64(x);
    }
    return marks;
}
inline Buffer compete(const Population& p,const Column& c,unsigned n,unsigned flags,Order mask,unsigned scheme){
    post::Encoder stream;
    auto v=occurrences<true>(stream,p,c,n,flags,mask,scheme,nullptr,nullptr);
    auto a=stream.finish();
    if(!mask.word)return v;
    Buffer b;putnum(b,a.size());append(b,a);append(b,v);return b;
}
inline void rebuild(Reader& r,const Population& p,Column& c,unsigned model,Order mask,unsigned scheme){
    if(!mask.word){
        Matches state(p,c.size());c.values.resize(c.size());
        for(unsigned i=0;i<c.size();i++){
            auto t=c.row[i],label=p.d.labels[t];auto a=p.prior[t];
            auto guess=state.prepare(label,a);auto v=r.count(2*maxval);
            Int x=scheme?center(scheme,guess)+unfold(v):Int(v);
            require(x>=0&&x<Int(maxval),"uncoded mark extent");
            c.values[i]=u64(x);state.next(label,a,x);
        }
        return;
    }
    post::Decoder stream(r.take(r.count(r.left())));c.values.resize(c.size());
    occurrences<false>(stream,p,c,c.size(),model,mask,scheme,&r,&c.values);stream.finish();
}

enum Scheme:u8{Original,Unsplit,Sparse,Sorted,Pulsed,Marked,Offered};
struct Decision {
    Scheme kind=Original;
    u8 control=0;
    Source src=Level;
    std::vector<u64> symbols{};
    Order order{};
};
inline Decision fit(const Population& pop,const Column& c,const Config& cfg){
    size_t best=0;
    Decision decision{Original,choose(c,cfg,&best),Level};
    auto n=unsigned(std::min<size_t>(cfg.trial,c.size()));
    if(n<40||(!cfg.tagged&&!cfg.impulses&&!cfg.unconditional))return decision;
    if(cfg.guard&&best*100<=cfg.guard*n)return decision;
    for(u8 j=0;j<source_count;j++){
        auto k=Source(j);
        if((k==Class||k==LevelTag)&&!cfg.tagged)continue;
        auto v=pulses(pop,c,k,n);
        unsigned count=std::count(v.begin(),v.end(),0);
        auto weigh=[&](Scheme scheme,size_t z){
            if(z<best){best=z;decision={scheme,0,k};}
        };
        if(k>=Class){
            Buffer b;write_residuals(b,v,false);weigh(Unsplit,estimate(b));
            if(count*3>=n){
                b.clear();write_residuals(b,v,true);weigh(Sparse,estimate(b));
            }
            b.clear();planes(b,v);weigh(Sorted,estimate(b));
        }
        if(!cfg.impulses)continue;
        if(cfg.atoms&&!cfg.force&&n>=96&&best>32){
            auto elements=select_atoms(v,cfg.atoms);
            if(elements.size()>=2||(elements.size()==1&&elements[0]!=0)){
                auto z=distribute(pop,c,v,cfg.model,elements);
                auto charge=1+(estimate(z)*cfg.threshold+50)/100;
                if(charge<best){best=charge;decision={Marked,0,k,std::move(elements)};}
            }
        }
        if(!cfg.all&&(count<=n/40||count+2>=n))continue;
        auto tape=split(pop,c,v,cfg.model);
        auto z=estimate(tape);
        if(cfg.force&&k==Motion)return Decision{Pulsed,0,k};
        weigh(Pulsed,1+(z*cfg.threshold+50)/100);
    }
    // Zero-test path retains all the same scalar anchor alternatives.
    // This keeps a strong control even when the best risk set is empty.
    if(cfg.unconditional&&n>=64&&best>=32){
        Matches state(pop,n);std::vector<Buffer> raw(cfg.centers+1);
        for(unsigned i=0;i<n;i++){
            auto t=c.row[i],label=pop.d.labels[t];auto a=pop.prior[t];Int x=Int(c.values[i]);
            auto v=state.prepare(label,a);
            for(unsigned k=1;k<raw.size();k++)putnum(raw[k],fold(x-center(k,v)));
            state.next(label,a,x);
        }
        for(u8 k=1;k<raw.size();k++){
            auto cost=estimate(raw[k])+3;
            if(cost<best){best=cost;decision={Offered,k,Level,{},Order{}};}
        }
    }
    if(cfg.proposal&&cfg.impulses&&n>=64&&best>=32){
        auto path=propose(pop,c,n,cfg);
        if(!path.word)return decision;
        post::Encoder e;std::vector<Buffer> trials(cfg.centers+1);
        occurrences<true>(e,pop,c,n,cfg.model,path,0,nullptr,nullptr,&trials);
        auto mask=e.finish();Buffer coded;putnum(coded,mask.size());append(coded,mask);
        size_t first=coded.size();
        for(u8 which=0;which<trials.size();which++){
            coded.resize(first);append(coded,trials[which]);
            auto cost=estimate(coded)+2+width(path.word);
            if(cost<best){decision={Offered,which,Level,{},path};best=cost;}
        }
    }
    return decision;
}
inline void send(Buffer& out,const Population& pop,const Column& c,const Config& cfg){
    auto choice=fit(pop,c,cfg);
    out.push_back(choice.kind);put_width(out,c);
    if(choice.kind==Original){write_wire(out,c,choice.control);return;}
    if(choice.kind==Offered){
        putnum(out,choice.order.word);out.push_back(choice.control);
        append(out,compete(pop,c,c.size(),cfg.model,choice.order,choice.control));return;
    }
    out.push_back(choice.src);auto v=pulses(pop,c,choice.src,c.size());
    if(choice.kind==Marked)append(out,distribute(pop,c,v,cfg.model,choice.symbols));
    else if(choice.kind==Pulsed)append(out,split(pop,c,v,cfg.model));
    else if(choice.kind==Sorted)planes(out,v);
    else write_residuals(out,v,choice.kind==Sparse);
}
inline void recover(Reader& rd,const Population& pop,Column& c,unsigned flags){
    auto kind=rd.get();require(kind<=Offered,"unknown event channel");
    if(kind==Original){take(rd,c);return;}
    take_width(rd,c);
    if(kind==Offered){
        Order mask{u32(rd.count((1u<<(Count*3))-1))};u8 scheme=rd.get();require(scheme<=Count,"offer description");
        rebuild(rd,pop,c,flags,mask,scheme);return;
    }
    auto k=rd.get();require(k<source_count,"unknown pulse source");
    auto v=kind==Marked?compose(rd,pop,c,flags):kind==Pulsed?join(rd,pop,c,flags):kind==Sorted?unplane(rd,c.size()):get_residuals(rd,c.size(),kind==Sparse);
    unpulse(pop,c,Source(k),v);
}
inline Buffer forward(View raw,Config cfg){
    Buffer out;auto compact=pack_intervals(raw,out,cfg.intervals);if(!compact.empty())raw=View(compact);
    Civil wall;auto body=wall.prepare(raw,cfg.timeview);if(wall.marker)raw=View(body);
    Ledger d;d.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);d.fold_stable(cfg.dormant);
    d.write(out,2,cfg.header,cfg.wordmodel);
    out.push_back(cfg.roles);out.push_back(cfg.model);d.allocate(cfg.roles,false);
    wall.write(out);Population pop(d);
    for(auto& c:wall.channel)if(c.size()){send(out,pop,c,cfg);pop.update(c);pop.times(c);}
    for(unsigned j=0;j<d.num;j++){auto& c=d.col[j];send(out,pop,c,cfg);pop.update(c);}
    return out;
}
inline Buffer back(View bytes,size_t n){
    Reader rd{bytes};auto rle=rd.get();require(rle<=1,"bad RLE");View lens;auto size=n;
    if(rle){size=rd.count(n);lens=rd.take(rd.count(n));}
    Ledger d;d.read(rd,size);auto roles=rd.get();auto flags=rd.get();
    require(roles<=8&&flags<128,"header");d.allocate(roles,true);
    Civil wall;wall.read(rd,size,d.rows());Population pop(d);
    for(auto& c:wall.channel)if(c.size()){recover(rd,pop,c,flags);pop.update(c);pop.times(c);}
    for(unsigned j=0;j<d.num;j++){auto& c=d.col[j];recover(rd,pop,c,flags);pop.update(c);}
    rd.end();auto sparse=d.bytes(wall.rest);if(wall.marker)sparse=wall.restore(sparse,size);
    return rle?duplicate(sparse,lens,n):sparse;
}
inline std::optional<Config> recognize(Key id){
    Config c;
    auto flag=[&](char x,unsigned& where){
        if(id.size()>=3&&id[0]==x&&id[1]>='0'&&id[1]<='9'&&id[2]=='_'){
            where=unsigned(id[1]-'0');id.remove_prefix(3);
        }
    };
    flag('a',c.atoms);flag('t',c.timeview);flag('h',c.header);flag('c',c.calendar);flag('b',c.bundle);flag('l',c.lex);
    flag('d',c.dormant);flag('x',c.hex);flag('r',c.roles);
    if(c.atoms>8||c.calendar>4||c.roles>8||c.bundle>6||c.lex>8||c.hex>7)return {};
    if(id=="pulse")return c;
    if(id=="natural"){c.lattice=false;return c;}
    if(id=="orderless"){c.ordered=false;return c;}
    if(id=="complete"){c.complete=true;return c;}
    if(id=="subset"){c.complete=false;return c;}
    if(id=="early"){c.complete=false;c.unconditional=false;return c;}
    if(id=="legacy"){c.unconditional=false;return c;}
    if(id=="freetest"){c.tax=0;return c;}
    if(id=="pricey"){c.tax=512;return c;}
    if(id=="fullmodel"){c.model=127;return c;}
    if(id=="flat"){c.model=31;return c;}
    if(id=="nophysical"){c.model=95;return c;}
    if(id=="noreentry"){c.model=63;return c;}
    if(id=="near"){c.centers=2;return c;}
    if(id=="wide"){c.guard=0;return c;}
    if(id=="local"){c.guard=16;return c;}
    if(id=="nooffer"){c.proposal=0;return c;}
    if(id=="history"){c.proposal=19;return c;}
    if(id=="adjacent"){c.proposal=15;return c;}
    if(id=="noids"){c.wordmodel=0;return c;}
    if(id=="onlyids"){c.impulses=false;return c;}
    if(id=="always"){c.wordmodel=63;return c;}
    if(id=="minimal"){c.wordmodel=0;c.impulses=false;return c;}
    if(id=="brief"){c.wordmodel=7;return c;}
    if(id=="frequency"){c.wordmodel=28;return c;}
    if(id=="joint")c.impulses=false;
    else if(id=="classic"){c.impulses=false;c.tagged=false;}
    else if(id=="forced"){c.force=true;c.all=true;}
    else if(id=="zero")c.model=0;
    else if(id=="since")c.model=1;
    else if(id=="recent")c.model=2;
    else if(id=="physical")c.model=4;
    else if(id=="own")c.model=7;
    else if(id=="nocross")c.model=23;
    else if(id=="noscope")c.model=15;
    else if(id=="low")c.threshold=79;
    else if(id=="high")c.threshold=120;
    else if(id=="notag")c.tagged=false;
    else return {};
    return c;
}
}

namespace logs {
inline Buffer calibrated(View v){
    lzma_options_lzma p;
    require(!lzma_lzma_preset(&p,3),"preset");
    p.lc=2;p.lp=0;p.pb=0;p.mode=LZMA_MODE_NORMAL;
    p.depth=16;p.nice_len=48;p.mf=LZMA_MF_BT3;
    lzma_filter f[2]={{LZMA_FILTER_LZMA2,&p},{LZMA_VLI_UNKNOWN,nullptr}};
    Buffer out(lzma_stream_buffer_bound(v.size()));size_t n=0;
    auto rc=lzma_stream_buffer_encode(f,LZMA_CHECK_CRC64,nullptr,v.data(),v.size(),out.data(),&n,out.size());
    require(rc==LZMA_OK,"XZ backend");out.resize(n);
    return out;
}
inline std::optional<Encoded> variant(Key id,View raw){
    bool alt=id.starts_with("z_");if(alt)id.remove_prefix(2);
    if(id=="matched")return Encoded{2,calibrated(raw)};
    auto c=hazard::recognize(id);if(!c)return {};
    auto input=hazard::forward(raw,*c);
    if(alt)return Encoded{hazard::type_z,zpack(input,9)};
    Buffer b;putnum(b,input.size());append(b,calibrated(input));
    return Encoded{hazard::type_x,std::move(b)};
}
inline Buffer inverse(u8 method,View coded,size_t raw){
    if(method==hazard::type_z)return hazard::back(zexpand(coded,limit),raw);
    require(method==hazard::type_x,"wrong event frame");
    Reader rd{coded};size_t n=rd.count(limit);
    auto original=xunpack(rd.take(rd.left()),n);
    return hazard::back(original,raw);
}
}
