"""Opens a VTK series written by SoRoGym in ParaView (pvpython) and prints what ParaView reads
(Task 07 Part 3: an independent check that the hand-written legacy VTK files are readable).

    pvpython verification/paraview_reads_vtk/check_series.py <vtk folder>

Prints, for fin.vtk.series and particles.vtk.series: the number of time steps and the first
and last times ParaView reports, and for the first and last time step the number of points,
the number of cells and the data arrays with their ranges.
"""

import sys

from paraview.simple import OpenDataFile, UpdatePipeline, servermanager

directory = sys.argv[1]
for stem in ("fin", "particles"):
    reader = OpenDataFile(f"{directory}/{stem}.vtk.series")
    times = list(reader.TimestepValues)
    print(f"{stem}.vtk.series: {len(times)} time steps, first {times[0]!r} second, last {times[-1]!r} second")
    for t in (times[0], times[-1]):
        UpdatePipeline(time=t, proxy=reader)
        data = servermanager.Fetch(reader)
        arrays = []
        for association, collection in (("cell", data.GetCellData()), ("point", data.GetPointData())):
            for k in range(collection.GetNumberOfArrays()):
                array = collection.GetArray(k)
                arrays.append(f"{association} {array.GetName()} range {array.GetRange()}")
        print(f"  time {t!r}: {data.GetNumberOfPoints()} points, {data.GetNumberOfCells()} cells; " + "; ".join(arrays))
