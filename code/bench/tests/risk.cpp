#include "../variants/hazard.hpp"
#include <random>
#include <iostream>
using namespace logs;
using namespace logs::hazard;
int main(){
    std::mt19937_64 rnd(768154);u32 enumerated=0,problems=0;
    for(unsigned rep=0;rep<96;rep++){
        Search d;
        std::vector<std::array<Int,Count>> values;
        std::vector<Int> truth;
        unsigned n=rep%19+1;
        for(unsigned t=0;t<n;t++){
            std::array<Int,Count> candidates{};
            for(auto& x:candidates){
                x=Int(rnd()%7)-2;
                if(rnd()%29==0)x=Int(maxval)+1;
            }
            truth.push_back(Int(rnd()%6));values.push_back(candidates);
            d.see(truth.back(),candidates);
        }
        d.finish();
        for(unsigned s=0;s<subsets;s++){
            std::array<Int,Count> hit{},exposed{};
            std::array<Int,Count+1> tail{};
            for(unsigned t=0;t<n;t++){
                auto& v=values[t];bool resolved=false;
                for(unsigned k=0;k<Count;k++)if(((s>>k)&1)&&v[k]==truth[t])resolved=true;
                if(resolved)continue;
                for(unsigned k=0;k<Count;k++){
                    bool seen=false;
                    for(unsigned j=0;j<Count;j++)if(((s>>j)&1)&&v[k]==v[j])seen=true;
                    if(seen||v[k]<0||v[k]>=Int(maxval))continue;
                    exposed[k]++;hit[k]+=v[k]==truth[t];
                }
                for(unsigned k=0;k<=Count;k++)tail[k]+=tail_cost(truth[t],center(k,v),k);
            }
            for(unsigned k=0;k<Count;k++)require(d.exposure[k][s]==exposed[k]&&d.hits[k][s]==hit[k],"unseen risk set");
            for(unsigned k=0;k<=Count;k++)require(d.tail[k][s]==tail[k],"surviving marks");
        }
        unsigned rate=rnd()%551;
        for(unsigned eligible:{63u,55u,19u})for(bool compulsory:{false,true}){
            auto answer=d.solve(eligible,Count,rate,compulsory);
            Int optimum=1ll<<60;
            std::function<void(u32,Int)> f=[&](u32 s,Int score){
                ++enumerated;
                if(!compulsory||s==eligible)for(unsigned j=0;j<=Count;j++)
                    optimum=std::min(optimum,score+d.tail[j][s]*Search::unit);
                for(unsigned j=0;j<Count;j++)if(((eligible&~s)>>j)&1)
                    f(s|(1u<<j),score+d.price(s,j,rate));
            };
            f(0,0);Int q=0;u32 nodes=0;
            for(auto j:answer.order.read()){
                if(j==Count)break;
                q+=d.price(nodes,j,rate);nodes|=1u<<j;
            }
            q+=d.tail[answer.center][nodes]*Search::unit;
            require(q==answer.value&&answer.value==optimum&&answer.used==nodes,"lattice solution");
            problems++;
        }
    }
    std::cout<<"PASS "<<problems<<" exact optima over "<<enumerated<<" order prefixes, 6144 direct risk-set checks\n";
}
