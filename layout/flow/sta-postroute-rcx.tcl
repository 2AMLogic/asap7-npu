# layout/flow/sta-postroute-rcx.tcl -- derive the SPEF of a routed DEF with
# OpenROAD's own extractor (OpenRCX `extract_parasitics`), from the DEF and the
# LEF views alone: no GDS, no DEF-to-GDS merge. Sourced by sta-postroute.sh,
# never by hand; openroad takes one command file, so every input arrives as an
# OPENROAD_RCX_* environment variable, which the `openroad` Docker wrapper on
# PATH forwards by name.
#
# One interconnect corner: the rules file's own defaults (MinMax0).

read_lef $::env(OPENROAD_RCX_TECH_LEF)
read_lef $::env(OPENROAD_RCX_CELL_LEF)
read_lef $::env(OPENROAD_RCX_MACRO_LEF)
read_def $::env(OPENROAD_RCX_DEF)
extract_parasitics -ext_model_file $::env(OPENROAD_RCX_RULES)
write_spef $::env(OPENROAD_RCX_SPEF)
