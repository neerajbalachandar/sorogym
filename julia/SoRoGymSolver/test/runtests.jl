# Run with: julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'
# One test file per module (CLAUDE.md section 4.1).

using Test

@testset "SoRoGymSolver" begin
    include("test_geometry.jl")
    include("test_lattice.jl")
    include("test_loads_steady.jl")
    include("test_test_kinematics.jl")
    include("test_output.jl")
end
