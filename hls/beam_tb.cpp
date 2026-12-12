#include "beam.hpp"
#include <fstream>
#include <iostream>
#include <string>
#include <cstdlib>

std::ifstream input("cases.txt");
std::string name;
void check(bool ok,const char *what,int b) {
    if (!ok) {
        std::cerr<<"FAIL "<<name<<" "<<what<<" beat="<<b<<std::endl;
        exit(1);
    }
}
unsigned word() {
    unsigned x;
    input>>std::hex>>x;
    check(!input.fail(),"input",-1);
    return x;
}
int main() {
    int jobs=0;
    while (input>>name && name!="END") {
        unsigned L=word(),N=word(),bad_ref=word(),clip_ref=word();
        unsigned w[64],h[17],g[16];
        for(auto &x:w) x=word();
        for(auto &x:h) x=word();
        for(auto &x:g) x=word();
        Port s,x;
        Stats stat;
        for(unsigned n=0;n<(bad_ref?0:N);n++) {
            Beat t;
            for(int l=0;l<4;l++) t.data.range(32*l+31,32*l)=word();
            t.keep=-1; t.strb=-1; t.last=n+1==N;
            s.write(t);
        }
        bool bad=false,clip=true;
        beam(s,x,stat,L,N,w,h,g,bad,clip);
        check(bad==bad_ref && clip==clip_ref && s.empty(),"status/input",0);
        if (!bad_ref) {
            for(unsigned b=0;b<8*N;b++) {
                check(!x.empty(),"short x",b);
                Beat y=x.read();
                check(y.keep==65535 && y.strb==65535 && y.last==(b+1==8*N),"sideband x",b);
                for(int j=0;j<4;j++) {
                    unsigned ref=word(), got=(y.data>>(32*j)).to_uint();
                    if (ref!=got) std::cerr<<"antenna="<<4*(b%4)+j<<" t="<<b/4<<" ref="<<ref<<" got="<<got<<std::endl;
                    check(ref==got,"x",b);
                }
            }
            for(int b=0;b<48;b++) {
                check(!stat.empty(),"short stat",b);
                StatBeat r=stat.read();
                check(r.keep==15 && r.strb==15 && r.last==(b==47),"sideband stat",b);
                check(r.data==word(),"stat",b);
            }
        }
        check(x.empty() && stat.empty(),"extra output",0);
        ++jobs;
        std::cout<<"MATCH "<<name<<" L="<<L<<" N="<<N<<" bad="<<bad<<" clip="<<clip<<std::endl;
    }
    check(jobs>0 && name=="END","missing trailer",0);
    std::cout<<"PASS jobs="<<jobs<<std::endl;
    return 0;
}
