// Zero-delay buffer of the simulation copy only (prepare_sim.py): it carries
// one fanned-out top-level input bit to one load, so that Icarus can annotate
// that load's INTERCONNECT from the buffer output. No specify block: it adds
// no delay. It is not a cell of the routed netlist.
module klt_sim_portbuf (input A, output Y);
  buf (Y, A);
endmodule
