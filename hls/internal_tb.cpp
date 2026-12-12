// Host-only probe. Include the design so the actual static tasks are tested.
#include "beam.cpp"
#include <iostream>
#include <fstream>
#include <cstdlib>

void require(bool cond, const char *what) {
    if (!cond) { std::cerr<<"FAIL "<<what<<std::endl; std::exit(1); }
}

int main() {
    std::ifstream f("internal.txt");
    int L,N,v,jobs=0;
    long long a,b;
    while(f>>L>>N && L) {
        Lane w[K][4*F];
        Tap h[17];
        for(int m=0;m<16;m++) for(int l=0;l<4;l++) {
            f>>a; w[m%K][4*(m/K)+l]=a;
        }
        for(auto &t:h) { f>>v; t=v; }
        Port src;
        for(int n=0;n<N;n++) {
            Beat beat;
            for(int l=0;l<4;l++) { f>>a; beat.data.range(32*l+31,32*l)=a; }
            beat.keep=-1; beat.strb=-1; beat.last=n+1==N;
            src.write(beat);
        }
        hls::stream<Symbols> s;
        hls::stream<Group<24>> x,copy;
        hls::stream<Group<32>> z;
        unpack(src,s,L,N);
        precode(s,x,w,N);
        for(int i=0;i<N*F;i++) {
            auto y=x.read();
            copy.write(y);
            for(auto p:y.a) {
                f>>a>>b;
                require(p.i==a && p.q==b,"precoder");
            }
        }
        interpolate(copy,z,h,N);
        for(int i=0;i<2*N*F;i++) {
            auto y=z.read();
            for(auto p:y.a) {
                f>>a>>b;
                require(p.i==a && p.q==b,"FIR");
            }
        }
        require(f.good() && src.empty() && s.empty() && x.empty() && copy.empty() && z.empty(),"counts");
        std::cout<<"MATCH B,C "<<jobs++<<" L="<<L<<" N="<<N<<std::endl;
    }
    require(jobs>0 && L==0 && f.good(),"trailer");
    long long lo=-(32768LL<<21),hi=32767LL<<21;
    require(!clipped(lo) && !clipped(hi) && clipped(lo-1) && clipped(hi+1),"rails");
    for(int k=-5;k<=5;k+=2) {
        int ref[]={-2,-2,0,0,2,2};
        require(quantize<16,21>(ap_int<49>(k*1048576))==ref[(k+5)/2],"ties");
    }
    Lane gain[K][F];
    for(auto &row:gain) for(auto &g:row) g=16384;
    hls::stream<Group<32>> z;
    hls::stream<Codes> codes;
    hls::stream<Monitor> records;
    Port out;
    Stats stats;
    bool flag=false;
    for(int u=0;u<2048*F;u++) {
        Group<32> group;
        for(auto &p:group.a) p.i=p.q=-4194305;
        z.write(group);
    }
    calibrate(z,codes,records,gain,1024);
    emit(codes,records,out,stats,1024,flag);
    require(flag,"clip");
    for(int i=0;i<8192;i++) {
        auto t=out.read();
        for(int j=0;j<4;j++) require((t.data>>(j*32)).to_uint()==0x80008000u,"negative rail pair");
    }
    for(int i=0;i<48;i++) require(stats.read().data==(i%3==2 ? 2048u : 2147483648u),"monitor");
    for(int i=0;i<2*F;i++) codes.write(0);
    for(int m=0;m<16;m++) records.write(Monitor{ap_uint<48>(m%2?3:1),2,0});
    emit(codes,records,out,stats,1,flag);
    for(int i=0;i<8;i++) out.read();
    for(int m=0;m<16;m++) {
        require(stats.read().data==(m%2?2:0),"mean ties");
        stats.read(); stats.read();
    }
    require(!flag && out.empty() && stats.empty(),"clear");
    std::cout<<"PASS jobs="<<jobs<<" plus ties, rails and maximum power/count"<<std::endl;
}
