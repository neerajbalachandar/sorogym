SoRoGym VTK output (legacy VTK, ASCII)

Written by the test backend, not physics. These files are not a physical result.

Files, one set per snapshot (sub-step), numbered from 0000:
  fin_NNNN.vtk        lattice panels as quads; cell data ring_strength (square metre per second)
  particles_NNNN.vtk  particles as points; point data strength (square metre per second)
                      and release_time (second)
  fin.vtk.series, particles.vtk.series   the time of each file, in seconds

To open in ParaView: File > Open, select fin.vtk.series and particles.vtk.series
(times in seconds; needs ParaView 5.6 or later), or the grouped entries fin_..vtk and
particles_..vtk (ParaView groups the numbered files; the time is then the file number).
Press Apply, colour the fin by ring_strength and the particles by strength, and use the
Play button to run the series. Coordinates are in metre: x downstream, y along the span,
z across the stream.
