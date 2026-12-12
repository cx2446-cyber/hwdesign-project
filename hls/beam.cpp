#include "beam.hpp"
#ifndef FOLD
#define FOLD 4
#endif
constexpr int F = FOLD, K = 16/F;
static_assert(F==4 || F==2,"unsupported folding");
template<int B> struct IQ { ap_int<B> i,q; };
template<int B> struct Group { IQ<B> a[K]; };
struct Monitor { ap_uint<48> sum; ap_uint<32> peak; ap_uint<12> count; };
using Symbols = ap_uint<128>;
using Codes = ap_uint<32*K>;
using Tap = ap_int<16>;

template<int OUT,int SHIFT,int IN>
static ap_int<OUT> quantize(ap_int<IN> v) {
#pragma HLS INLINE
    ap_int<IN> q = v >> SHIFT;
    ap_uint<SHIFT> rem = v.range(SHIFT-1,0);
    const unsigned half = 1u << (SHIFT-1);
    q += rem > half || (rem == half && q[0]);
    const long long lim = 1LL << (OUT-1);
    if (q >= lim) return lim-1;
    if (q < -lim) return -lim;
    return q;
}

static IQ<16> decode(Lane x) {
#pragma HLS INLINE
    IQ<16> v;
    v.i = x.range(15,0);
    v.q = x.range(31,16);
    return v;
}

static void unpack(Port &s, hls::stream<Symbols> &out, unsigned L, unsigned N) {
    A: for (unsigned n=0;n<N;n++) {
#pragma HLS PIPELINE II=1
        Lane a[4];
#pragma HLS ARRAY_PARTITION variable=a complete
        unpack_symbol(s.read(),L,a);
        Symbols x;
        for (int j=0;j<4;j++) {
#pragma HLS UNROLL
            x.range(32*j+31,32*j)=a[j];
        }
        out.write(x);
    }
}

static void precode(hls::stream<Symbols> &in,hls::stream<Group<24>> &out,
                    const Lane weights[K][F*4],unsigned N) {
    Symbols s=0;
    IQ<36> acc[K];
#pragma HLS ARRAY_PARTITION variable=acc complete
    B: for (unsigned u=0;u<N*F*4;u++) {
#pragma HLS PIPELINE II=1
        int slot=u%(F*4), l=slot%4;
        if (slot==0) s=in.read();
        IQ<16> x=decode(s.range(32*l+31,32*l));
        Group<24> y;
        for (int j=0;j<K;j++) {
#pragma HLS UNROLL
            IQ<16> w=decode(weights[j][slot]);
            ap_int<36> re=w.i*x.i-w.q*x.q, im=w.i*x.q+w.q*x.i;
            if (l) { re+=acc[j].i; im+=acc[j].q; }
            acc[j].i=re; acc[j].q=im;
            y.a[j].i=quantize<24,12>(re);
            y.a[j].q=quantize<24,12>(im);
        }
        if (l==3) out.write(y);
    }
}

// Two issue slots per group. Pair k and 16-phase-k before multiplying.
static void interpolate(hls::stream<Group<24>> &in,hls::stream<Group<32>> &out,
                        const Tap taps[17],unsigned N) {
    IQ<24> hist[K][F][17]={};
#pragma HLS ARRAY_PARTITION variable=hist complete dim=0
    IQ<46> partial[K];
#pragma HLS ARRAY_PARTITION variable=partial complete
    C: for (unsigned u=0;u<N*4*F;u++) {
#pragma HLS PIPELINE II=1
        const int phase=(u/(2*F))%2, b=(u/2)%F, slot=u%2;
        Group<24> x;
        if (!phase && !slot) x=in.read();
        Group<32> z;
        for (int j=0;j<K;j++) {
#pragma HLS UNROLL
            if (!phase && !slot) {
                for (int k=16;k>0;--k) {
#pragma HLS UNROLL
                    hist[j][b][k]=hist[j][b][k-1];
                }
                hist[j][b][0]=x.a[j];
            }
            ap_int<46> ri=0,rq=0;
            for (int r=0;r<5;r++) {
#pragma HLS UNROLL
                int k=r+5*slot;
                if (k<8 || (k==8 && !phase)) {
                    IQ<24> a=hist[j][b][k], c=hist[j][b][16-phase-k];
                    ap_int<25> ai=a.i, aq=a.q;
                    if (k!=8) { ai+=c.i; aq+=c.q; }
                    Tap t=taps[2*k+phase];
                    ri+=ai*t; rq+=aq*t;
                }
            }
            if (slot) { ri+=partial[j].i; rq+=partial[j].q; }
            else { partial[j].i=ri; partial[j].q=rq; }
            z.a[j].i=quantize<32,11>(ri);
            z.a[j].q=quantize<32,11>(rq);
        }
        if (slot) out.write(z);
    }
}

static bool clipped(ap_int<49> x) {
#pragma HLS INLINE
    return x < -(32768LL<<21) || x > (32767LL<<21);
}

static void calibrate(hls::stream<Group<32>> &in,hls::stream<Codes> &out,
                      hls::stream<Monitor> &records,const Lane gain[K][F],unsigned N) {
    Monitor states[K][F]={};
#pragma HLS ARRAY_PARTITION variable=states complete dim=0
    D: for (unsigned u=0;u<2*F*N;u++) {
#pragma HLS PIPELINE II=1
        int b=u%F;
        Group<32> z=in.read();
        Codes y;
        for (int j=0;j<K;j++) {
#pragma HLS UNROLL
            IQ<16> g=decode(gain[j][b]);
            IQ<32> x=z.a[j];
            ap_int<49> i=g.i*x.i-g.q*x.q, q=g.i*x.q+g.q*x.i;
            ap_int<16> a=quantize<16,21>(i), c=quantize<16,21>(q);
            y.range(32*j+15,32*j)=a;
            y.range(32*j+31,32*j+16)=c;
            ap_uint<32> p=a*a+c*c;
            Monitor &m=states[j][b];
            m.sum+=p;
            if (p>m.peak) m.peak=p;
            m.count+=clipped(i)||clipped(q);
        }
        out.write(y);
    }
    for (int m=0;m<16;m++) records.write(states[m%K][m/K]);
}

static void emit(hls::stream<Codes> &data,hls::stream<Monitor> &records,
                 Port &x,Stats &stats,unsigned N,bool &any) {
    Codes y=0;
    E: for (unsigned b=0;b<8*N;b++) {
#pragma HLS PIPELINE II=1
        if (b%(K/4)==0) y=data.read();
        Lane lanes[4];
#pragma HLS ARRAY_PARTITION variable=lanes complete
        for (int j=0;j<4;j++) {
#pragma HLS UNROLL
            lanes[j]=y.range(32*j+31,32*j);
        }
        x.write(pack_group(lanes,b+1==8*N));
        y >>= 128;
    }
    bool flag=false;
    ap_uint<12> den=2*N;
    for (int a=0;a<16;a++) {
        Monitor m=records.read();
        ap_uint<32> mean=m.sum/den;
        ap_uint<13> twice=(m.sum-mean*den)*2;
        mean+=twice>den || (twice==den && mean[0]);
        flag |= (m.count!=0);
        for (int j=0;j<3;j++) {
            StatBeat t;
            t.keep=-1; t.strb=-1; t.last=(a==15 && j==2);
            t.data=j==0 ? mean : (j==1 ? m.peak : ap_uint<32>(m.count));
            stats.write(t);
        }
    }
    any=flag;
}

static void pipeline(Port &s,Port &x,Stats &stats,unsigned L,unsigned N,
                     const Lane w[K][F*4],const Tap taps[17],const Lane gain[K][F],bool &flag) {
#pragma HLS DATAFLOW
    hls::stream<Symbols>symbols;
    hls::stream<Group<24>>precoded;
    hls::stream<Group<32>>filtered;
    hls::stream<Codes>codes;
    hls::stream<Monitor>records;
#pragma HLS STREAM variable=symbols depth=4
#pragma HLS STREAM variable=precoded depth=4
#pragma HLS STREAM variable=filtered depth=4
#pragma HLS STREAM variable=codes depth=4
#pragma HLS STREAM variable=records depth=16
    unpack(s,symbols,L,N);
    precode(symbols,precoded,w,N);
    interpolate(precoded,filtered,taps,N);
    calibrate(filtered,codes,records,gain,N);
    emit(codes,records,x,stats,N,flag);
}

void beam(Port &s_axis,Port &x_axis,Stats &stat_axis,
          unsigned n_streams,unsigned block_len,
          const unsigned W[64],const unsigned h[17],const unsigned g[16],
          bool &bad_config,bool &any_clip) {
#pragma HLS INTERFACE axis port=s_axis depth=1024
#pragma HLS INTERFACE axis port=x_axis depth=8192
#pragma HLS INTERFACE axis port=stat_axis depth=48
#pragma HLS INTERFACE s_axilite port=n_streams bundle=control
#pragma HLS INTERFACE s_axilite port=block_len bundle=control
#pragma HLS INTERFACE s_axilite port=W bundle=control
#pragma HLS INTERFACE s_axilite port=h bundle=control
#pragma HLS INTERFACE s_axilite port=g bundle=control
#pragma HLS INTERFACE s_axilite port=bad_config bundle=control
#pragma HLS INTERFACE s_axilite port=any_clip bundle=control
#pragma HLS INTERFACE s_axilite port=return bundle=control
    bad_config=!valid_sizes(n_streams,block_len);
    any_clip=false;
    if (!valid_sizes(n_streams,block_len)) return;
    Lane weights[K][F*4],gain[K][F];
    Tap taps[17];
#pragma HLS ARRAY_PARTITION variable=weights complete dim=1
#pragma HLS ARRAY_PARTITION variable=gain complete dim=1
#pragma HLS ARRAY_PARTITION variable=taps complete
    for (int m=0;m<64;m++) weights[(m/4)%K][4*(m/(4*K))+m%4]=W[m];
    for (int m=0;m<16;m++) gain[m%K][m/K]=g[m];
    for (int i=0;i<17;i++) taps[i]=h[i];
    bool flag;
    pipeline(s_axis,x_axis,stat_axis,n_streams,block_len,weights,taps,gain,flag);
    any_clip=flag;
}
