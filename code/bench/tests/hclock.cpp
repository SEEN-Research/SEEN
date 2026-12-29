#include "../variants/hazard.hpp"
#include <iostream>
#include <random>
using namespace logs;
using namespace logs::hazard;
int main(){
    std::mt19937_64 g(370053);
    u32 passes=0,count=0;
    for(unsigned r=0;r<8;r++){
        std::string in;
        for(unsigned w=1;w<=140;w++)for(unsigned lt=0;lt<4;lt++){
            for(unsigned j=0;j<(w%2?3:1);j++){
                std::string part(w,'x');auto alphabet=(lt==0?"abcdef":lt==1?"ABCDEF":lt==2?"ABCdef":"abcdez");
                for(auto& x:part)x=g()%5?char('0'+(g()%10)):alphabet[g()%6];
                if(w>2){part[0]=alphabet[0];part[1]='1';part[w-1]=alphabet[2];}
                in+=part;in+=".99 "+part+":01:20.31/"+"00003.0 "+part+" ";
                if(j==2)in+="\r";
                in+="\n";
            }
        }
        for(unsigned j=0;j<125;j++)in+="02030405aaaafee2,";
        if(r<6)for(unsigned j=0;j<r;j++)in+=char(j);
        for(std::string b:{"12:00:34.00","12:00:34.124678901","23.55.24.234","01.60.34.22","01.02.13.1234567898765","99:99:59,012","12:00:00","2023-03-27T14:25:10.776543Z","Wed Jan  6 01:03:59 2041","31/Dec/1998:23:59:59","2018.04.03-07.04.41.012","20.12.03 11:22:33.999", "Apr 15 02:03:04Z"}){
            for(std::string p:{"Z","."," 1","42","",":"})in+="\n"+p+b;
        }
        std::string intro;
        for(unsigned i=0;i<1700;i++)intro+="01/Jan/1979:04:04:55.001 ok\n";
        in=intro+in;
        if(r%2)in.push_back('\n');
        View raw(reinterpret_cast<const u8*>(in.data()),in.size());
        for(unsigned hx:{0u,1u,3u})for(unsigned h:{0u,2u,4u}){
            Config o;o.hex=hx;o.timeview=h;
            auto s=forward(raw,o);auto restored=back(s,in.size());
            require(restored.size()==in.size()&&!memcmp(in.data(),restored.data(),in.size()),"lexical inverse");
            ++passes;count+=raw.size();
        }
    }
    std::cout<<"PASS "<<passes<<" mixed clock identifier boundary cases over "<<count<<" bytes\n";
}
