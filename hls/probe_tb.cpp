#include "interface.hpp"
#include <iostream>
#include <cstdint>
#include <cstdlib>

static uint32_t code(unsigned n, unsigned j) {
    return (0x8001u + n*17 + j) | ((0xffffu - 4*n - j) << 16);
}

static void check(bool ok, unsigned l, unsigned n, unsigned beat, const char *what) {
    if (!ok) {
        std::cerr << "FAIL " << what << " L=" << l << " N=" << n << " beat=" << beat << std::endl;
        std::exit(1);
    }
}

static void run(unsigned l, unsigned n, bool valid) {
    Port in, out;
    unsigned count = valid ? n : 1;
    for (unsigned i=0; i<count; ++i) {
        Beat s;
        s.data = 0;
        for (unsigned j=0; j<4; ++j)
            s.data |= ap_uint<128>(code(i,j)) << (32*j);
        s.last = (i+1 == count);
        s.keep = s.strb = 0xffff;
        in.write(s);
    }
    bool bad = valid, clip = true;
    lane_probe(in,out,l,n,bad,clip);
    check(bad == !valid && !clip,l,n,0,"status");
    if (!valid) {
        check(!in.empty() && out.empty(),l,n,0,"rejected transfer");
        in.read();
        return;
    }
    check(in.empty(),l,n,0,"residual input");
    for (unsigned b=0; b<8*n; ++b) {
        check(!out.empty(),l,n,b,"short packet");
        Beat r = out.read();
        check(r.keep == 65535 && r.strb == 65535 && r.last == (b == 8*n-1),l,n,b,"sidebands");
        for (unsigned j=0; j<4; ++j) {
            unsigned t = b/4, m = 4*(b%4)+j;
            uint32_t expected = (j<l ? code(t/2,j) : 0u) ^ (((t%2)*16+m)<<24);
            check((r.data >> (32*j)).to_uint() == expected,l,n,b,"lane");
        }
    }
    check(out.empty(),l,n,8*n,"extra beat");
    std::cout << "L=" << l << " N=" << n << " last=" << 8*n-1 << std::endl;
}

int main() {
    for (unsigned l : {0u,5u,0x10001u,0xffffffffu}) run(l,1,false);
    for (unsigned n : {0u,1025u,0x10001u,0xffffffffu}) run(1,n,false);
    for (unsigned l=1; l<=4; ++l)
        for (unsigned n : {1u,2u,17u,1023u,1024u}) run(l,n,true);
    std::cout << "PASS lane_probe: 20 valid blocks, 8 rejected starts" << std::endl;
    return 0;
}
