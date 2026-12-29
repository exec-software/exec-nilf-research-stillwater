"""Trace the first stone step and its eastern neighbor into Hivemind source."""

from hive import call, link, scratchpad, show, state

u = state("u", "i32", 168)
with scratchpad(link("relief"), link("erosion"), u, share_literals=True) as pad:
    x = u.v
    depth = 44
    show(call("relief::ridges", x, depth, 37))
    show(call("erosion::path_distance", x, depth))

    # Move one grid cell east. The next live run starts here.
    east = x + 8
    u.v = east
    clearance = call("erosion::path_distance", east, depth)
    show(clearance)

source = bytes(pad)
