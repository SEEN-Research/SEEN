// Demonstration of the test-list routine for Figures 1 and 2 of the paper. It supplies a channel of eight values and
// calls the state, search, scan and coding functions of the codec on it, first with three predictors, then with six.
// Prints every candidate, test and history count, the 64-set statistics, the fitted order and the scan probabilities.
// The last line is the route that the automatic choice of the codec, fit(), returns for the same channel.
#include "variants/hazard.hpp"
#include <cmath>
#include <iomanip>
#include <iostream>
using namespace logs;
using namespace logs::hazard;
static const char* name[Count]={"Hold","Layout","Anchor","Key","Lag2","Shift"};
// Stands in for the range coder and records the acceptance probability of every exposed test.
struct Probe{
    std::vector<std::pair<u32,bool>> seen;
    bool step(u32 p,bool value){seen.push_back({p,value});return value;}
};
int main(){
    // layout 0 = send, layout 1 = retry; anchor = src, value = dst
    const u32 z[]={0,0,1,0,1,0,1,0};const Int a[]={42,28,51,42,28,42,60,17},x[]={42,42,42,17,42,42,60,17};
    const unsigned n=8;
    Ledger d;d.dictionary.resize(2);Column src,dst;
    for(unsigned t=0;t<n;t++){d.labels.push_back(z[t]);src.add(t,a[t],2);dst.add(t,x[t],2);}
    Population pop(d);pop.update(src);
    Search s;Matches m(pop,n);
    for(unsigned t=0;t<n;t++){auto v=m.prepare(z[t],pop.prior[t]);s.see(x[t],v);m.next(z[t],pop.prior[t],x[t]);}
    s.finish();
    for(unsigned mask:{7u,63u}){
        auto best=s.solve(mask,0,128,true);
        for(int fitted=1;fitted>=0;fitted--){
            Order o=fitted?best.order:Order::natural(mask);auto path=o.read();
            std::vector<std::pair<unsigned,unsigned>> read;
            Matches h(pop,n);std::array<unsigned,Count> tests{},hits{},absent{},alias{},closed{};unsigned escape=0;
            std::cout<<"\nmask "<<mask<<(fitted?" fitted":" fixed")<<" order:";for(auto j:path){if(j==Count)break;std::cout<<' '<<name[j];}std::cout<<"\n";
            for(unsigned t=0;t<n;t++){
                auto v=h.prepare(z[t],pop.prior[t]);std::vector<Int> rejected;bool found=false;std::string bits;
                std::cout<<"t="<<t+1<<(z[t]?" retry":" send ")<<" a="<<a[t]<<" x="<<x[t]<<" |";
                for(auto j:path){
                    if(j==Count)break;std::cout<<' '<<name[j]<<'=';if(v[j]<0)std::cout<<'-';else std::cout<<v[j];
                    if(v[j]<0){absent[j]++;std::cout<<":absent";continue;}
                    if(found){closed[j]++;std::cout<<":closed";continue;}
                    if(std::find(rejected.begin(),rejected.end(),v[j])!=rejected.end()){alias[j]++;std::cout<<":alias";continue;}
                    tests[j]++;read.push_back({t+1,j});if(v[j]==x[t]){hits[j]++;found=true;bits+='0';std::cout<<":hit";}else{rejected.push_back(v[j]);bits+='1';std::cout<<":reject";}
                }
                if(!found)escape++;
                std::cout<<" | bits "<<bits<<(found?"":" + escape")<<"\n";
                h.next(z[t],pop.prior[t],x[t]);
            }
            u32 prefix=0;Int total=0;
            for(auto j:path){if(j==Count)break;
                require(s.exposure[j][prefix]==tests[j]&&s.hits[j][prefix]==hits[j],"zeta counts equal scan");
                Int w=s.price(prefix,j,128);total+=w;prefix|=1u<<j;
                std::cout<<"  "<<name[j]<<" tests "<<tests[j]<<" hits "<<hits[j]<<" alias "<<alias[j]<<" closed "<<closed[j]<<" absent "<<absent[j]<<" price "<<w<<"\n";}
            std::cout<<"  sum "<<total<<" escapes "<<escape<<"\n";
            auto coded=compete(pop,dst,n,31,o,0);Column y;y.row=dst.row;Reader r{coded};rebuild(r,pop,y,31,o,0);r.end();
            require(y.values==dst.values,"round trip");std::cout<<"  decoded all "<<n<<" values from "<<coded.size()<<" bytes\n";
            if(mask==7&&fitted){
                Probe probe;occurrences<true>(probe,pop,dst,n,31,o,0,nullptr,nullptr);
                require(probe.seen.size()==read.size(),"one probability per exposed test");double sum=0;
                std::cout<<"  acceptance probability of each exposed test, scaled by 16384, and ideal cost of its reply\n";
                for(unsigned k=0;k<read.size();k++){
                    auto [p,reject]=probe.seen[k];double q=p/16384.,cost=-std::log2(reject?1-q:q);sum+=cost;
                    std::cout<<"  t="<<read[k].first<<' '<<name[read[k].second]<<" p "<<p<<" = "<<std::fixed<<std::setprecision(3)<<q<<" reply "<<reject<<" bits "<<std::setprecision(2)<<cost<<"\n";
                }
                std::cout<<"  ideal cost of all replies "<<sum<<" bits\n";
            }
        }
        if(mask==7){std::cout<<"edge prices (units of 1/1024 bit, constant 3072 included)\n";
            for(unsigned S=0;S<8;S++)for(unsigned j=0;j<3;j++)if(!((S>>j)&1))std::cout<<"  S="<<S<<" + "<<name[j]<<" n="<<s.exposure[j][S]<<" h="<<s.hits[j][S]<<" w="<<s.price(S,j,128)<<"\n";}
    }
    auto route=fit(pop,dst,Config{}).kind;
    std::cout<<"\nautomatic choice for these "<<n<<" values: "<<(route==Offered?"test list":route==Pulsed||route==Marked?"event":"ordinary")<<" route\n";
}
