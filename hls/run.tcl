set src [file dirname [file normalize [info script]]]
set fold $::env(FOLD)
open_project -reset tx
set_top beam
add_files [file join $src beam.cpp] -cflags "-DFOLD=$fold"
add_files -tb [file join $src beam_tb.cpp]
add_files -tb [file join [pwd] cases.txt]
open_solution -reset sol -flow_target vivado
set_part xc7z020clg484-1
create_clock -period 10
csim_design
csynth_design
cosim_design -rtl verilog -tool xsim
exit
