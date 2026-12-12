#pragma once
#include <ap_axi_sdata.h>
#include <hls_stream.h>

using Beat = ap_axiu<128,0,0,0>;
using Port = hls::stream<Beat>;
using Lane = ap_uint<32>;

inline bool valid_sizes(unsigned l, unsigned n) {
    return l >= 1 && l <= 4 && n >= 1 && n <= 1024;
}

inline void unpack_symbol(const Beat &beat, unsigned l, Lane lanes[4]) {
#pragma HLS INLINE
    for (int j=0; j<4; ++j) {
#pragma HLS UNROLL
        lanes[j] = 0;
        if (j < l) lanes[j] = beat.data.range(32*j+31,32*j);
    }
}

inline Beat pack_group(const Lane lanes[4], bool last) {
#pragma HLS INLINE
    Beat beat;
    for (int j=0; j<4; ++j) {
#pragma HLS UNROLL
        beat.data.range(32*j+31,32*j) = lanes[j];
    }
    beat.keep = -1;
    beat.strb = -1;
    beat.last = last;
    return beat;
}

void lane_probe(Port &s_axis, Port &x_axis, unsigned n_streams,
                unsigned block_len, bool &bad_config, bool &any_clip);
