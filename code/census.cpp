// Read frozen archives. No fitting, encoder calls or additional predictor choices.
// Traverse recovered numbers once to recount the reasons a comparison is absent.
#define VARIANT "variants/hazard.hpp"
#define main sealed_cli
#include "chunkio.cpp"
#undef main
namespace account {
using namespace logs::hazard;
struct Record{
    u64 rows=0,ranked=0,numbers=0,program=0,bits=0,offers=0,compared=0,invalid=0,matches=0,duplicate=0,hidden=0,zero=0;
    u64 other=0,ordered=0;
    std::array<u64,Count> cover{},exposed{};
    void audit(const Population& pop,const Column& c,Order path){
        Matches state(pop,c.size());auto seq=path.read();
        if(!path.word){zero+=c.size();return;}
        offers+=c.size();++ordered;
        require(path.word!=0,"empty");
        for(unsigned i=0;i<c.size();i++){
            auto t=c.row[i];auto y=Int(c.values[i]);auto label=pop.d.labels[t];
            auto a=pop.prior[t];auto x=state.prepare(label,a);
            bool found=false;
            u32 seen=0;
            for(auto j:seq){
                if(j==Count)break;
                if(x[j]<0||x[j]>=Int(maxval)){++invalid;continue;}
                if(found){++hidden;continue;}
                bool alias=false;
                for(u32 k=0;k<Count;k++)if((seen&(1u<<k))&&x[k]==x[j])alias=true;
                if(alias){++duplicate;continue;}
                ++compared;++exposed[j];
                seen|=1u<<j;
                if(y==x[j]){++matches;++cover[j];found=true;}
            }
            state.next(label,a,y);
        }
    }
    void output(const std::string& name,size_t n,size_t parts)const{
        require(matches<=offers&&compared+invalid+duplicate+hidden==Count*offers,"exposure census");
        require(other+zero+bits+offers==numbers,"scalar census");
        require(std::accumulate(cover.begin(),cover.end(),u64(0))==matches,"hits");
        require(std::accumulate(exposed.begin(),exposed.end(),u64(0))==compared,"tests");
        std::cout<<name<<','<<n<<','<<parts<<','<<rows<<','<<ranked<<','<<numbers<<','<<program<<','<<bits<<','<<other<<','<<zero<<','<<ordered<<','<<offers<<','<<compared<<','<<matches<<','<<invalid<<','<<hidden<<','<<duplicate;
        for(auto z:cover)std::cout<<','<<z;
        for(auto z:exposed)std::cout<<','<<z;
        std::cout<<"\n";
    }
};
Buffer examine(Record& tally,View bytes,size_t n){
    Reader rd{bytes};auto rle=rd.get();require(rle<=1,"RLE");View lens;auto size=n;
    if(rle){size=rd.count(n);lens=rd.take(rd.count(n));}
    auto skip=rd;skip.get();skip.get();auto rows=skip.count(n);auto protocol=skip.get();tally.rows+=rows;
    if(protocol&1)tally.ranked+=rows;
    Ledger d;d.read(rd,size);auto roles=rd.get();auto flags=rd.get();
    require(roles==2&&flags==31,"version");d.allocate(roles,true);
    Civil wall;wall.read(rd,size,d.rows());Population pop(d);
    auto apply=[&](Column& c){
        auto cursor=rd;
        u8 kind=cursor.get();auto width=cursor.get();
        if(width==19)cursor.take(c.size());
        recover(rd,pop,c,flags);
        tally.numbers+=c.size();++tally.program;
        if(kind==Offered)tally.audit(pop,c,Order{u32(cursor.num())});
        else if(kind==Pulsed||kind==Marked)tally.bits+=c.size();
        else tally.other+=c.size();
        pop.update(c);
    };
    for(auto& c:wall.channel)if(c.size()){apply(c);pop.times(c);}
    for(unsigned j=0;j<d.num;j++)apply(d.col[j]);
    rd.end();auto sparse=d.bytes(wall.rest);if(wall.marker)sparse=wall.restore(sparse,size);
    return rle?duplicate(sparse,lens,n):sparse;
}
void census(fs::path files,fs::path input,unsigned workers){
    Mapped src(input);
    auto stream=src.bytes();
    Mapped top(files/slot(0,true));
    unsigned n=unpack_meta(top.bytes()).parts;
    std::vector<size_t> offsets{0};
    for(unsigned j=0;j<n;j++){
        Mapped data(files/slot(j,true));auto info=unpack_meta(data.bytes());
        require(info.index==j&&info.parts==n&&info.method==type_x,"frame profile");
        offsets.push_back(offsets.back()+info.size);
    }
    require(stream.size()==offsets.back(),"file");
    std::vector<Record> result(n);
    execute(workers,n,[&](size_t j){
        Mapped data(files/slot(j,true));
        Reader rd{data.bytes().subspan(header)};
        size_t len=rd.count(limit);
        auto coded=xunpack(rd.take(rd.left()),len);
        auto reference=stream.subspan(offsets[j],offsets[j+1]-offsets[j]);
        auto check=examine(result[j],coded,reference.size());
        require(check.size()==reference.size()&&std::equal(check.begin(),check.end(),reference.begin()),"byte comparison");
        drop_pages(reference);
    });
    for(size_t i=0;i<n;i++)result[i].output(input.stem().string(),i,offsets[i+1]-offsets[i]);
}
}
int main(int argc,char**argv){
    try{
        require(argc==5,"archive-tree source project workers");
        std::string key=argv[3];
        account::census(fs::path(argv[1])/key/"frames",fs::path(argv[2])/key/(key+".log"),positive(argv[4],8));
        return 0;
    }catch(const std::exception& e){std::cerr<<"account "<<e.what()<<"\n";return 1;}
}
