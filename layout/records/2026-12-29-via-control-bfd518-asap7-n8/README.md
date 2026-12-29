# 2026-12-29 8 x 8 control route without via-in-pin: finished

Append-only record. A tool result against a predictive model, not a measurement.

**Outcome: `finished`.** The control for
`../2026-12-29-via-in-pin-bfd518-asap7-n8`: the same source commit
(`7f9331a9`), klt (`bfd518a9`), OpenROAD (`26Q4-1310-g98c6045c72`) and batch
image, with no request option. `request.json` equals
`../2026-12-28-rerun-asap7-n8/request.json`. 1,667.9 s, peak 10,485,200 KiB.

It was run because the batch image was rebuilt after the December 28 route.
`npu_top.def.gz` (`f0ace984...`) and `npu_top_postroute.v` (`b1dc65ae...`) are
byte for byte the current route's, so the DEF difference in the via-in-pin
run comes from the request key.

The GDS is not byte-identical: the layer map changed in between (#164,
`tool-versions.txt`). Read with KLayout, cell names and instance count match
and the file has 94 more shapes, the number of DEF pins.
