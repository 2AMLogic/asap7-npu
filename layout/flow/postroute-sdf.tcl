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
#   OPENROAD_SDF_DEF                the routed DEF
#   OPENROAD_SDF_SPEF               the SPEF extracted from that DEF
#   OPENROAD_SDF_OUT                the SDF written
#   OPENROAD_SDF_RPT                the timing report written
#   OPENROAD_POSTROUTE_PERIOD_NS    the route request's own clock period
#
# What this is. The committed routed DEF is read as is: nothing is placed,
# CTS'd or re-routed. The parasitics are the routed interconnect's, from the
# OpenRCX SPEF committed with the post-route STA record (read_spef), so no
# wire RC or command capacitance unit enters the calculation. The SDF is
# written with the command and flags `klt place-and-route`'s own
# `post_route_sdf` uses. The result is a predicted model against ASAP7, not
# a measurement. Memory banks have no Liberty here, exactly as in the route
# (`macros[].lib: null`): no arc through a macro is timed.
set tech    $::env(OPENROAD_SDF_LEF_TECH)
set cells   $::env(OPENROAD_SDF_LEF_CELLS)
set macro   $::env(OPENROAD_SDF_LEF_MACRO)
set liberty $::env(OPENROAD_SDF_LIBERTY)
set def     $::env(OPENROAD_SDF_DEF)
set spef    $::env(OPENROAD_SDF_SPEF)
set out     $::env(OPENROAD_SDF_OUT)
set rpt     $::env(OPENROAD_SDF_RPT)
set period  $::env(OPENROAD_POSTROUTE_PERIOD_NS)

read_lef $tech
read_lef $cells
read_lef $macro
read_liberty $liberty
read_def $def

set_cmd_units -time ns
create_clock -name clk -period $period [get_ports clk]
set_input_delay 0.0 -clock clk [delete_from_list [all_inputs] clk]
set_output_delay 0.0 -clock clk [all_outputs]

read_spef $spef
report_parasitic_annotation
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
