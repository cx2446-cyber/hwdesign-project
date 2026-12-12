set src [file dirname [file normalize [info script]]]
open_project -reset probe_prj
set_top lane_probe
add_files [file join $src lane_probe.cpp]
add_files -tb [file join $src probe_tb.cpp]
open_solution -reset solution1 -flow_target vivado
set_part xc7z020clg484-1
create_clock -period 10
csim_design
exit
