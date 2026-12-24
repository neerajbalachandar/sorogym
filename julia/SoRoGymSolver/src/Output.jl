"""
    Output

Output of SoRoGym for ParaView and for the Python renderer (CLAUDE.md section 4.1 item 10;
Task 07 Part 3).

- Legacy VTK files, written by hand (ASCII, no Julia dependency), one file set per snapshot:
  `fin_NNNN.vtk` holds the lattice panels as quads (POLYDATA, POLYGONS) with the ring strength
  as cell data; `particles_NNNN.vtk` holds the particles as points (POLYDATA, VERTICES) with
  their strength and release time as point data. ParaView groups files with the same name and
  a running number into one time series. `write_vtk_series` writes the `.vtk.series` files
  that give ParaView the time of each file in seconds.
- `write_vtk_readme` writes a short README.txt into the output folder.
- `side_view_outline` returns the fin outline in the side view (x, z) for the renderer.

The particle writer takes any particles; the wake particles of the solver will use the same
call once `Wake.jl` exists.
"""
module Output

using ..Geometry

export side_view_outline, vtk_file_name, write_fin_vtk, write_particles_vtk, write_vtk_series,
       write_vtk_readme

"""
    side_view_outline(lattice, h, θ) -> Matrix{Float64}

Side view (x, z) of the fin placed at heave h and pitch angle θ: a 2 × 3 matrix whose columns
are the leading edge, the pivot and the trailing edge.
"""
function side_view_outline(lattice::Lattice, h::Real, θ::Real)
    c, xp = lattice.planform.chord, lattice.planform.pivot_position
    body = [-xp 0.0 c - xp; 0.0 0.0 0.0; 0.0 0.0 0.0]
    world = body_to_world(body, h, θ)
    return [world[1, :]'; world[3, :]']
end

"File name of snapshot `index` (0-based) of a series: `<stem>_NNNN.vtk`, at least four digits."
vtk_file_name(stem::AbstractString, index::Integer) = string(stem, "_", lpad(index, 4, '0'), ".vtk")

# Legacy VTK allows 256 characters on the title line, with no line break.
title_line(text::AbstractString) = first(replace(text, '\n' => ' '), 255)

number(x::Real) = repr(Float64(x))

"""
    write_fin_vtk(path, panel_nodes, ring_strengths; title) -> path

Legacy VTK POLYDATA file of the lattice: the (N_c + 1)(N_s + 1) panel corners
(`panel_nodes`, 3 × (N_c + 1) × (N_s + 1), world frame) as points, the N_c N_s panels as quads,
and the ring strength of each panel (`ring_strengths`, N_c × N_s, square metre per second) as
cell data named `ring_strength`. Point k = i + (j − 1)(N_c + 1) − 1 (0-based) is corner (i, j);
cell k = i + (j − 1) N_c − 1 is panel (i, j), the order of the lattice unknowns.
"""
function write_fin_vtk(path::AbstractString, panel_nodes::AbstractArray{<:Real,3},
                       ring_strengths::AbstractMatrix{<:Real}; title::AbstractString = "SoRoGym fin lattice")
    size(panel_nodes, 1) == 3 || throw(ArgumentError("panel nodes must have 3 coordinates in the first dimension"))
    nc, ns = size(panel_nodes, 2) - 1, size(panel_nodes, 3) - 1
    size(ring_strengths) == (nc, ns) ||
        throw(ArgumentError("ring strengths must be $nc × $ns to match the panel nodes, got $(size(ring_strengths))"))
    point(i, j) = (i - 1) + (j - 1) * (nc + 1)
    open(path, "w") do io
        println(io, "# vtk DataFile Version 3.0")
        println(io, title_line(title))
        println(io, "ASCII")
        println(io, "DATASET POLYDATA")
        println(io, "POINTS ", (nc + 1) * (ns + 1), " double")
        for j in 1:ns+1, i in 1:nc+1
            println(io, number(panel_nodes[1, i, j]), " ", number(panel_nodes[2, i, j]), " ", number(panel_nodes[3, i, j]))
        end
        println(io, "POLYGONS ", nc * ns, " ", 5 * nc * ns)
        for j in 1:ns, i in 1:nc
            println(io, "4 ", point(i, j), " ", point(i + 1, j), " ", point(i + 1, j + 1), " ", point(i, j + 1))
        end
        println(io, "CELL_DATA ", nc * ns)
        println(io, "SCALARS ring_strength double 1")
        println(io, "LOOKUP_TABLE default")
        for j in 1:ns, i in 1:nc
            println(io, number(ring_strengths[i, j]))
        end
    end
    return path
end

"""
    write_particles_vtk(path, positions, strengths, release_times; title) -> path

Legacy VTK POLYDATA file of P particles: `positions` (3 × P, world frame) as points, one
vertex per point, and the point data `strength` (square metre per second) and `release_time`
(second). P may be 0.
"""
function write_particles_vtk(path::AbstractString, positions::AbstractMatrix{<:Real},
                             strengths::AbstractVector{<:Real}, release_times::AbstractVector{<:Real};
                             title::AbstractString = "SoRoGym particles")
    size(positions, 1) == 3 || throw(ArgumentError("positions must be 3 × P"))
    count = size(positions, 2)
    (length(strengths) == count && length(release_times) == count) ||
        throw(ArgumentError("one strength and one release time per particle are needed"))
    open(path, "w") do io
        println(io, "# vtk DataFile Version 3.0")
        println(io, title_line(title))
        println(io, "ASCII")
        println(io, "DATASET POLYDATA")
        println(io, "POINTS ", count, " double")
        for p in 1:count
            println(io, number(positions[1, p]), " ", number(positions[2, p]), " ", number(positions[3, p]))
        end
        println(io, "VERTICES ", count, " ", 2 * count)
        for p in 1:count
            println(io, "1 ", p - 1)
        end
        println(io, "POINT_DATA ", count)
        println(io, "SCALARS strength double 1")
        println(io, "LOOKUP_TABLE default")
        for p in 1:count
            println(io, number(strengths[p]))
        end
        println(io, "SCALARS release_time double 1")
        println(io, "LOOKUP_TABLE default")
        for p in 1:count
            println(io, number(release_times[p]))
        end
    end
    return path
end

"""
    write_vtk_series(directory, stem, times) -> path

ParaView file-series description `<stem>.vtk.series` (JSON) for the files
`<stem>_0000.vtk`, `<stem>_0001.vtk`, … with the given times in seconds.
"""
function write_vtk_series(directory::AbstractString, stem::AbstractString, times::AbstractVector{<:Real})
    path = joinpath(directory, string(stem, ".vtk.series"))
    open(path, "w") do io
        println(io, "{")
        println(io, "  \"file-series-version\" : \"1.0\",")
        println(io, "  \"files\" : [")
        for (k, t) in enumerate(times)
            separator = k < length(times) ? "," : ""
            println(io, "    { \"name\" : \"", vtk_file_name(stem, k - 1), "\", \"time\" : ", number(t), " }", separator)
        end
        println(io, "  ]")
        println(io, "}")
    end
    return path
end

"""
    write_vtk_readme(directory; label = "") -> path

README.txt for a folder of VTK files: how to open the series in ParaView and, if `label` is
not empty, what made them (for the test backend: "test backend, not physics").
"""
function write_vtk_readme(directory::AbstractString; label::AbstractString = "")
    path = joinpath(directory, "README.txt")
    open(path, "w") do io
        println(io, "SoRoGym VTK output (legacy VTK, ASCII)")
        println(io)
        if !isempty(label)
            println(io, "Written by the $(label). These files are not a physical result.")
            println(io)
        end
        println(io, "Files, one set per snapshot (sub-step), numbered from 0000:")
        println(io, "  fin_NNNN.vtk        lattice panels as quads; cell data ring_strength (square metre per second)")
        println(io, "  particles_NNNN.vtk  particles as points; point data strength (square metre per second)")
        println(io, "                      and release_time (second)")
        println(io, "  fin.vtk.series, particles.vtk.series   the time of each file, in seconds")
        println(io)
        println(io, "To open in ParaView: File > Open, select fin.vtk.series and particles.vtk.series")
        println(io, "(times in seconds; needs ParaView 5.6 or later), or the grouped entries fin_..vtk and")
        println(io, "particles_..vtk (ParaView groups the numbered files; the time is then the file number).")
        println(io, "Press Apply, colour the fin by ring_strength and the particles by strength, and use the")
        println(io, "Play button to run the series. Coordinates are in metre: x downstream, y along the span,")
        println(io, "z across the stream.")
    end
    return path
end

end # module Output
