"""Write the same geometry on a 0.00025 um database grid (every coordinate x4).

    klayout -b -r rescale.py -rd input=<stream.gds> -rd out=<copy.gds>
"""
import pya

ly = pya.Layout()
ly.read(input)  # noqa: F821 (klayout -rd)
factor = round(ly.dbu / 0.00025)
ly.transform(pya.ICplxTrans(float(factor)))
ly.dbu = 0.00025
ly.write(out)  # noqa: F821
