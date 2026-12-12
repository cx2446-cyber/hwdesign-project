#include "interface.hpp"

// Milestone 3 only. Encode antenna and phase into each masked symbol lane.
void lane_probe(Port &s_axis, Port &x_axis, unsigned n_streams,
                unsigned block_len, bool &bad_config, bool &any_clip) {
#pragma HLS INTERFACE axis port=s_axis
#pragma HLS INTERFACE axis port=x_axis
#pragma HLS INTERFACE s_axilite port=n_streams bundle=control
#pragma HLS INTERFACE s_axilite port=block_len bundle=control
#pragma HLS INTERFACE s_axilite port=bad_config bundle=control
#pragma HLS INTERFACE s_axilite port=any_clip bundle=control
#pragma HLS INTERFACE s_axilite port=return bundle=control
    bad_config = !valid_sizes(n_streams, block_len);
    any_clip = false;
    if (bad_config) return;

    Lane symbol[4];
#pragma HLS ARRAY_PARTITION variable=symbol complete
    for (unsigned n=0; n<block_len; ++n) {
        unpack_symbol(s_axis.read(), n_streams, symbol);
        for (unsigned slot=0; slot<8; ++slot) {
#pragma HLS PIPELINE II=1
            Lane tagged[4];
#pragma HLS ARRAY_PARTITION variable=tagged complete
            for (unsigned j=0; j<4; ++j) {
#pragma HLS UNROLL
                tagged[j] = symbol[j] ^ ((4*slot+j) << 24);
            }
            x_axis.write(pack_group(tagged, n+1 == block_len && slot == 7));
        }
    }
}
