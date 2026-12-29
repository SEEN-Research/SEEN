// Dump the integer acceptance probabilities of one test history on a generated channel.
// paper/scripts/history_model.py recomputes them from the definitions in Table 2 of the paper.
#include "variants/hazard.hpp"
#include <iostream>
#include <random>
using namespace logs;
using namespace logs::hazard;
struct Probe{
    u32 last=0;
    bool step(u32 p,bool value){last=p;return value;}
};
int main(){
    std::mt19937_64 g(20270907);const unsigned rows=60000,layouts=9;
    Ledger d;d.dictionary.resize(layouts);Column first,second,third;
    for(u32 t=0;t<rows;t++){
        d.labels.push_back(u32(g()%layouts));
        if(g()%3)first.add(t,g()%4,1);
        if(g()%2)second.add(t,g()%2,1);
        third.add(t,g()%5?7:g()%9,1);
    }
    Population pop(d);pop.update(first);pop.update(second);pop.update(third);
    Context history(31);Probe coder;
    std::cout<<"record,layout,change_bits,changed_channels,reply,probability\n";
    for(u32 t=0;t<rows;t++){
        // Long quiet stretches exercise the caps of the two record gaps.
        if((t/400)%3==1&&g()%97)continue;
        if(g()%4==0)continue;
        bool reject=g()%16<(t%8000<4000?2u:9u);
        history.apply(coder,pop,t,reject);
        std::cout<<t<<','<<d.labels[t]<<','<<(pop.cross[t]&15u)<<','<<unsigned(pop.counts[t])<<','<<reject<<','<<coder.last<<'\n';
    }
}
