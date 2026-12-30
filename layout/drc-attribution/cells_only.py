"""Write a copy of the stream with all routed M1 (19/0) and M3 (30/0) removed:
top-cell shapes and VIA_* cells. What is left on those layers is the cell
library's and the macro's, so the tip rules on the copy say what the placed
cells bring without any routing.

    klayout -b -r cells_only.py -rd input=<stream.gds> -rd out=<copy.gds>
"""
import pya

ly = pya.Layout()
ly.read(input)  # noqa: F821 (klayout -rd)
top = ly.top_cell()
for num in (19, 30):
    li = ly.find_layer(num, 0)
    top.shapes(li).clear()
    for cell in ly.each_cell():
        if cell.name.startswith("VIA"):
            cell.shapes(li).clear()
ly.write(out)  # noqa: F821
