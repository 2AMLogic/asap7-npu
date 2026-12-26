# npu_top post-route SS SDF (issue #82): the delay file the SDF-annotated
# bit-exact suite back-annotates (verification/postroute/).
#
# Run by layout/flow/postroute-sdf.sh through the host's `openroad` (flow/
# bin/openroad caps its threads); never by hand on a shared worker. Every
# input arrives as an environment variable, so the script carries no host
# path. The Docker `openroad` wrapper forwards OPENROAD_* variables only:
#
#   OPENROAD_SDF_LEF_TECH, OPENROAD_SDF_LEF_CELLS, OPENROAD_SDF_LEF_MACRO
#                                   the tech, cell and macro LEF views
#   OPENROAD_SDF_LIBERTY            one Liberty file: the corner being timed
#   OPENROAD_SDF_DEF                the routed DEF with its net routing
#                                   removed (flow/strip-routed.py)
#   OPENROAD_SDF_OUT                the SDF written
#   OPENROAD_SDF_RPT                the timing report written
#   OPENROAD_POSTROUTE_PERIOD_NS, OPENROAD_POSTROUTE_WIRE_R_OHM_PER_UM,
#   OPENROAD_POSTROUTE_WIRE_C_PF_PER_UM
#                                   the route request's own `constraints`
#                                   and `library.wire_rc`, verbatim
#
# What this is. The committed routed DEF is read as is: nothing is placed,
# CTS'd or re-routed. The parasitics are OpenROAD's global-route estimate
# (`global_route` + `estimate_parasitics -global_routing`) under the same
# wire RC the route request carried, i.e. the same parasitic model as the
# route stage's own post-route timing, at the SS library instead of TT.
# OpenROAD's global router routes none of a DEF's nets once they carry
# detailed routing, which is why the DEF arrives with the routing removed
# and every net is estimated afresh; placement, CTS, tracks, blockages and
# fillers are the route's own geometry. `write_spef` needs OpenRCX
# extraction data this estimate does not produce, so the SDF is written in
# the same session, with the command and flags `klt place-and-route`'s own
# `post_route_sdf` uses. The result is a predicted model against ASAP7, not
# a measurement. Memory banks have no Liberty here, exactly as in the route
# (`macros[].lib: null`): no arc through a macro is timed, and the SDF
# carries none.
#
# Units. The Liberty reads time in ps, capacitance in fF and resistance in
# kohm, and `set_wire_rc` takes its values in those units, verbatim as the
# flow passes them (klt does not convert). The command units are pinned so
# the clock period is read in ns and the report is readable.
set tech    $::env(OPENROAD_SDF_LEF_TECH)
set cells   $::env(OPENROAD_SDF_LEF_CELLS)
set macro   $::env(OPENROAD_SDF_LEF_MACRO)
set liberty $::env(OPENROAD_SDF_LIBERTY)
set def     $::env(OPENROAD_SDF_DEF)
set out     $::env(OPENROAD_SDF_OUT)
set rpt     $::env(OPENROAD_SDF_RPT)
set period  $::env(OPENROAD_POSTROUTE_PERIOD_NS)
set wire_r  $::env(OPENROAD_POSTROUTE_WIRE_R_OHM_PER_UM)
set wire_c  $::env(OPENROAD_POSTROUTE_WIRE_C_PF_PER_UM)

read_lef $tech
read_lef $cells
read_lef $macro
read_liberty $liberty
read_def $def

set_cmd_units -time ns -capacitance fF -resistance kohm
create_clock -name clk -period $period [get_ports clk]
set_input_delay 0.0 -clock clk [delete_from_list [all_inputs] clk]
set_output_delay 0.0 -clock clk [all_outputs]

set_wire_rc -signal -resistance $wire_r -capacitance $wire_c
set_wire_rc -clock  -resistance $wire_r -capacitance $wire_c
set_routing_layers -signal M2-M7 -clock M2-M7
global_route
estimate_parasitics -global_routing
set_propagated_clock [get_clocks clk]

write_sdf -divider . -include_typ $out

report_checks -path_delay max -format full_clock_expanded \
  -fields {slew cap input_pins fanout} -digits 4 > $rpt
report_checks -path_delay min -format full_clock_expanded \
  -fields {slew cap input_pins fanout} -digits 4 >> $rpt
report_worst_slack -max >> $rpt
report_worst_slack -min >> $rpt
report_tns -max >> $rpt
report_tns -min >> $rpt
report_clock_skew -setup >> $rpt
