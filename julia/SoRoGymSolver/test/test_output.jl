# Tests of Output (Task 07 Part 3): the hand-written legacy VTK files parse back, with the right
# counts and the values written (repr of a Float64 reads back exactly, so the check is equality).

# A small reader of the files written by Output: returns the sections as a Dict.
function read_legacy_vtk(path)
    lines = readlines(path)
    @assert lines[1] == "# vtk DataFile Version 3.0"
    result = Dict{String,Any}("title" => lines[2], "format" => lines[3], "dataset" => lines[4])
    k = 5
    while k <= length(lines)
        words = split(lines[k])
        if words[1] == "POINTS"
            n = parse(Int, words[2])
            result["points"] = reduce(hcat, [parse.(Float64, split(lines[k + p])) for p in 1:n]; init = zeros(3, 0))
            k += n + 1
        elseif words[1] in ("POLYGONS", "VERTICES")
            n, size_total = parse(Int, words[2]), parse(Int, words[3])
            cells = [parse.(Int, split(lines[k + p])) for p in 1:n]
            @assert sum(length, cells; init = 0) == size_total
            result[lowercase(words[1])] = cells
            k += n + 1
        elseif words[1] in ("CELL_DATA", "POINT_DATA")
            result[lowercase(words[1])] = parse(Int, words[2])
            k += 1
        elseif words[1] == "SCALARS"
            name = words[2]
            count = haskey(result, "point_data") ? result["point_data"] : result["cell_data"]
            @assert lines[k + 1] == "LOOKUP_TABLE default"
            result[name] = [parse(Float64, lines[k + 1 + p]) for p in 1:count]
            k += count + 2
        else
            error("unexpected line $(lines[k]) in $path")
        end
    end
    return result
end

@testset "Output (VTK files and side-view outline)" begin
    lattice = Lattice(FinPlanform(0.1, 0.3, 0.025), 3, 5)
    placed = place(lattice, 0.012, 0.21)
    Γ = reshape(collect(1.0:15.0) ./ 7, 3, 5)

    @testset "side-view outline" begin
        outline = side_view_outline(lattice, 0.012, 0.21)
        # The trailing edge is computed as c - x_p (0.1 - 0.025), as in the code, not as the literal 0.075.
        world = body_to_world([-0.025 0.0 0.1 - 0.025; 0.0 0.0 0.0; 0.0 0.0 0.0], 0.012, 0.21)
        @test size(outline) == (2, 3)
        @test outline[1, :] == world[1, :]
        @test outline[2, :] == world[3, :]
        @test outline[:, 2] == [0.0, 0.012]          # the pivot sits at X = 0, Z = h
    end

    mktempdir() do directory
        @testset "fin file" begin
            path = write_fin_vtk(joinpath(directory, vtk_file_name("fin", 3)), placed.panel_nodes, Γ;
                                 title = "a title\nwith a line break")
            @test basename(path) == "fin_0003.vtk"
            data = read_legacy_vtk(path)
            @test data["title"] == "a title with a line break"
            @test data["format"] == "ASCII" && data["dataset"] == "DATASET POLYDATA"
            @test size(data["points"]) == (3, 4 * 6)
            @test data["points"] == reshape(placed.panel_nodes, 3, :)
            @test length(data["polygons"]) == 15 && all(c -> c[1] == 4, data["polygons"])
            @test data["cell_data"] == 15
            @test data["ring_strength"] == vec(Γ)
            # Quad of panel (i, j) = (2, 3): corners (2,3), (3,3), (3,4), (2,4), 0-based i + (j-1)(N_c+1) - 1.
            k = 2 + (3 - 1) * 3
            @test data["polygons"][k] == [4, 1 + 2 * 4, 2 + 2 * 4, 2 + 3 * 4, 1 + 3 * 4]
            @test_throws ArgumentError write_fin_vtk(joinpath(directory, "bad.vtk"), placed.panel_nodes, zeros(2, 5))
        end

        @testset "particle files" begin
            positions = [0.1 0.2 0.3; -0.1 0.0 0.1; 0.01 0.02 0.03]
            path = write_particles_vtk(joinpath(directory, vtk_file_name("particles", 0)), positions,
                                       [1.5, -2.0, 0.25], [0.0, 0.5, 1.0])
            data = read_legacy_vtk(path)
            @test data["points"] == positions
            @test data["vertices"] == [[1, 0], [1, 1], [1, 2]]
            @test data["point_data"] == 3
            @test data["strength"] == [1.5, -2.0, 0.25]
            @test data["release_time"] == [0.0, 0.5, 1.0]
            empty = read_legacy_vtk(write_particles_vtk(joinpath(directory, "particles_empty.vtk"),
                                                        zeros(3, 0), Float64[], Float64[]))
            @test size(empty["points"]) == (3, 0) && empty["point_data"] == 0
            @test vtk_file_name("particles", 12345) == "particles_12345.vtk"
        end

        @testset "series and README" begin
            path = write_vtk_series(directory, "fin", [0.0, 0.025, 0.05])
            text = read(path, String)
            @test basename(path) == "fin.vtk.series"
            @test occursin("\"file-series-version\" : \"1.0\"", text)
            @test occursin("{ \"name\" : \"fin_0002.vtk\", \"time\" : 0.05 }", text)
            @test count("\"name\"", text) == 3
            readme = read(write_vtk_readme(directory; label = "test backend, not physics"), String)
            @test occursin("test backend, not physics", readme)
            @test occursin("ParaView", readme)
        end
    end
end
