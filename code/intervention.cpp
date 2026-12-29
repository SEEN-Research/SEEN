// Post-primary analysis. No change to the tested executable.
// Use the locked decoder to recover one channel. Emit and independently
// decode the same channel under four fixed policies, without another pilot.
#define VARIANT "variants/hazard.hpp"
#define main locked_entry
#include "chunkio.cpp"
#undef main
namespace fixedroutes {
using namespace logs::hazard;
enum Mode { Factual, Repeat, Impute, Natural, Length };
struct Placeholder {
    bool step(u32,bool bad){require(bad,"padding value");return bad;}
};
template<bool send,typename C>
void replay(C& coder,const Population& p,const Column& c,Mode m,Order path,unsigned scheme,View payload){
    std::vector<Context> models(Count,Context(31));
    Matches history(p,c.size());auto queue=path.read();Reader suffix{payload};Placeholder pad;
    for(unsigned i=0;i<c.size();i++){
        auto t=c.row[i],label=p.d.labels[t];auto anchor=p.prior[t];
        auto guesses=history.prepare(label,anchor);u32 seen=0;
        Int resolved=-1;
        for(unsigned j:queue){
            if(j==Count)break;
            if(resolved>=0&&m!=Impute)break;
            auto v=guesses[j];
            bool enabled=resolved<0&&v>=0&&v<Int(maxval);
            if(enabled&&m!=Repeat){
                for(unsigned l=0;l<Count;l++)if(((seen>>l)&1)&&guesses[l]==v){enabled=false;break;}
            }
            if(!enabled){
                if(m==Impute)models[j].apply(pad,p,t,true);
                continue;
            }
            seen|=1u<<j;
            bool miss=false;
            if constexpr(send)miss=Int(c.values[i])!=v;
            if(!models[j].apply(coder,p,t,miss))resolved=v;
        }
        if(resolved<0){
            auto b=suffix.count(2*maxval);
            resolved=scheme?center(scheme,guesses)+unfold(b):Int(b);
        }
        require(resolved>=0&&resolved<Int(maxval)&&u64(resolved)==c.values[i],"scalar equality");
        history.next(label,anchor,resolved);
    }
    suffix.end();
}
struct Item{
    u64 scalar=0,used=0,channels=0,tests[Length]{},size[Length]{};
};
struct Intervention {
    View input;
    std::array<Buffer,Length> coded{};
    size_t position=0;
    Item count{};
    explicit Intervention(View v):input(v){}
    void copy(size_t to){
        require(to>=position&&to<=input.size(),"invalid span");
        auto bytes=input.subspan(position,to-position);
        for(auto& b:coded)append(b,bytes);
        position=to;
    }
    void act(Reader start,Reader end,const Population& p,const Column& c){
        count.scalar+=c.size();
        auto kind=start.get();if(kind!=Offered)return;
        if(start.get()==19)start.take(c.size());
        auto prefix=start.pos;
        Order path{u32(start.num())};if(!path.word)return;
        require(path.read()[Count-1]!=Count,"incomplete path");
        u8 control=start.get();
        size_t oldlen=start.num();auto old=start.take(oldlen);
        auto tail=start.take(end.pos-start.pos);
        copy(prefix);count.channels++;count.used+=c.size();
        for(int k=0;k<Length;k++){
            auto order=k==Natural?Order::natural(63):path;
            post::Encoder enc;replay<true>(enc,p,c,Mode(k),order,control,tail);
            auto mask=enc.finish();
            if(k==Factual)require(mask.size()==old.size()&&std::equal(mask.begin(),mask.end(),old.begin()),"factual range output");
            post::Decoder dec(mask);replay<false>(dec,p,c,Mode(k),order,control,tail);dec.finish();
            putnum(coded[k],order.word);coded[k].push_back(control);
            putnum(coded[k],mask.size());append(coded[k],mask);append(coded[k],tail);
            count.tests[k]+=mask.size();
        }
        position=end.pos;
    }
    void finish(View measured){
        copy(input.size());
        require(std::equal(coded[Factual].begin(),coded[Factual].end(),input.begin(),input.end()),"factual preimage");
        for(unsigned k=0;k<Length;k++){
            auto& x=coded[k];auto b=calibrated(x);
            if(!k)require(std::equal(b.begin(),b.end(),measured.begin(),measured.end()),"factual archive");
            require(xunpack(b,x.size())==x,"inverse check");
            count.size[k]=header+width(x.size())+b.size();
        }
    }
};
Item one(View coded,View raw){
    Reader piece{coded};auto size=piece.count(limit);auto xz=piece.take(piece.left());
    auto original=xunpack(xz,size);Reader rd{original};Intervention edit(original);
    auto rle=rd.get();require(rle<=1,"path");View repeats;
    auto n=raw.size();
    if(rle){n=rd.count(n);repeats=rd.take(rd.count(n));}
    Ledger d;d.read(rd,n);auto roles=rd.get(),flags=rd.get();
    require(roles==2&&flags==31,"profile");d.allocate(roles,true);
    Civil wall;wall.read(rd,n,d.rows());Population pop(d);
    auto process=[&](Column& c){
        auto begin=rd;recover(rd,pop,c,flags);edit.act(begin,rd,pop,c);pop.update(c);
    };
    for(auto& c:wall.channel)if(c.size()){process(c);pop.times(c);}
    for(unsigned j=0;j<d.num;j++)process(d.col[j]);
    rd.end();auto data=d.bytes(wall.rest);
    if(wall.marker)data=wall.restore(data,n);
    if(rle)data=duplicate(data,repeats,raw.size());
    require(std::equal(data.begin(),data.end(),raw.begin(),raw.end()),"underlying record bytes");
    edit.finish(xz);return edit.count;
}
void dataset(fs::path frames,fs::path src,unsigned jobs){
    Mapped raw(src);auto v=raw.bytes();
    Mapped init(frames/slot(0,true));auto n=unpack_meta(init.bytes()).parts;
    std::vector<size_t> offsets{0};
    for(unsigned t=0;t<n;t++){
        Mapped temp(frames/slot(t,true));auto info=unpack_meta(temp.bytes());
        require(info.index==t&&info.parts==n&&info.method==type_x,"frame header");
        offsets.push_back(offsets.back()+info.size);
    }
    require(v.size()==offsets.back(),"archive size");
    std::vector<Item> rows(n);
    execute(jobs,n,[&](size_t t){
        Mapped temp(frames/slot(t,true));auto z=temp.bytes();
        auto input=v.subspan(offsets[t],offsets[t+1]-offsets[t]);
        rows[t]=one(z.subspan(header),input);drop_pages(input);
        require(rows[t].size[0]==z.size(),"archive equality");
    });
    for(size_t t=0;t<n;t++){
        auto& a=rows[t];
        std::cout<<src.stem().string()<<','<<t<<','<<offsets[t+1]-offsets[t]<<','<<a.scalar<<','<<a.used<<','<<a.channels;
        for(auto s:a.tests)std::cout<<','<<s;
        for(auto s:a.size)std::cout<<','<<s;
        std::cout<<"\n";
    }
}
}
int main(int argc,char**argv){
    try{
        require(argc==5,"frames source project workers");
        std::string k=argv[3];
        fixedroutes::dataset(fs::path(argv[1])/k/"frames",fs::path(argv[2])/k/(k+".log"),positive(argv[4],12));
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
