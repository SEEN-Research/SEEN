#include "../variants/hazard.hpp"
#include <random>
#include <iostream>
using namespace logs;
using namespace logs::hazard;
int main(){
    std::mt19937_64 g(1168467);size_t n=0;
    for(unsigned maximum:{1,2,5,16,32,81,256,999,65536}){
        std::vector<u32> ids;
        std::unordered_map<u64,u32> dict;
        for(unsigned i=0;i<130000;i++){
            u64 key=i%71?g()%maximum:g();
            auto it=dict.try_emplace(key,u32(dict.size())).first;
            ids.push_back(it->second);
        }
        for(unsigned model:{1,3,7,15,28,31,63}){
            auto b=rank_code(ids,dict.size(),model);Buffer a;putnum(a,b.size());append(a,b);
            std::vector<u32> restored;Reader r{a};
            require(decode_ranks(r,restored,ids.size(),model)==dict.size()&&ids==restored,"new and repeated labels");
            r.end();
            n+=ids.size();
            bool failed=false;a.pop_back();
            try{Reader shortread{a};restored.clear();decode_ranks(shortread,restored,ids.size(),model);}
            catch(const std::runtime_error&){failed=true;}
            require(failed,"truncated label stream");
        }
    }
    std::cout<<"PASS "<<n<<" label events, all paths inverted, all deliberately truncated tags rejected\n";
}
