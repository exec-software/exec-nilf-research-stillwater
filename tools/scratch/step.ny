import relief
import erosion

# Start on the first stone step. Sample the raw ridge and trail distance.
let mut u = 168
let depth = 44
println(relief::ridges(u, depth, 37))
println(erosion::path_distance(u, depth))

# Move one grid cell east. The next live run starts here.
u = u + 8
let clearance = erosion::path_distance(u, depth)
println(clearance)
