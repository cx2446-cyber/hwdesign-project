#pragma once
#include "interface.hpp"
using StatBeat = ap_axiu<32,0,0,0>;
using Stats = hls::stream<StatBeat>;
void beam(Port &s_axis, Port &x_axis, Stats &stat_axis,
          unsigned n_streams, unsigned block_len,
          const unsigned W[64], const unsigned h[17], const unsigned g[16],
          bool &bad_config, bool &any_clip);
