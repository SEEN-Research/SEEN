#include "../variants/hazard.hpp"
#include <iostream>
#include <random>
using namespace logs;
using namespace logs::hazard;
int main(){
    std::mt19937_64 g(679212);unsigned checks=0;size_t bits=0;
    for(u32 d=1;d<4096;d++){
        for(u32 j=0;j<192;j++){
            u32 x=g()%((1u<<26)-1);
            require(average(x,d)==x/d&&average(x-x%d,d)==x/d&&average((1u<<26)-1,d)==((1u<<26)-1)/d,"integer update");
        }
    }
    for(unsigned rep=0;rep<14;rep++){
        Ledger d;d.dictionary.resize(51);Column c,x;
        for(u32 i=0;i<24025;i++){
            d.labels.push_back(g()%51);
            if(i%17<3)x.add(i,g()%19,2);
            if(i%7==1||i%19==8)continue;
            c.add(i,rep==0?0:rep==1?maxval-1:rep==2?i:rep==3?d.labels[i]:
                 i%51>33?0:g()%maxval,18);
        }
        Population pop(d);pop.update(x);
        for(u8 k=0;k<=Count;k++)for(u8 mask:{0,1,3,5,15,31,47,63}){
            auto data=compete(pop,c,c.size(),31,Order::natural(mask),k);
            Column z;z.row=c.row;Reader rd{data};rebuild(rd,pop,z,31,Order::natural(mask),k);rd.end();
            require(z.values==c.values,"event exclusions");checks++;
        }
        for(u8 k=0;k<source_count;k++)for(unsigned flags:{0u,1u,2u,4u,7u,8u,15u,16u,23u,31u}){
            auto v=pulses(pop,c,Source(k),c.size());auto b=split(pop,c,v,flags);Reader r{b};
            auto u=join(r,pop,c,flags);r.end();
            require(u==v,"pulse tape");
            if((flags==31||flags==2)&&k==Motion){
                for(unsigned cap:{1u,2u,4u,8u}){
                    auto symbols=select_atoms(v,cap);if(symbols.empty())symbols={0,1,2};
                    auto coded=distribute(pop,c,v,flags,symbols);
                    Reader rr{coded};auto x=compose(rr,pop,c,flags);rr.end();require(x==v,"censored decoder");
                }
            }
            Column decoded;decoded.row=c.row;unpulse(pop,decoded,Source(k),u);
            require(c.values==decoded.values,"pulse inversion");
            checks++;bits+=v.size();
        }
    }
    for(unsigned p:{1u,27u,489u,8192u,16383u}){
        post::Encoder e;std::vector<bool> values;
        for(u32 i=0;i<65000;i++){bool x=(i%8<2||g()%3==1);values.push_back(x);e.step(p,x);}
        auto b=e.finish();post::Decoder d(b);
        for(auto x:values)require(d.step(p,false)==x,"posterior step");
        d.finish();
    }
    std::cout<<"PASS "<<checks<<" asymmetric source streams "<<bits<<" exposed observations and 325000 probability extremes\n";
}
