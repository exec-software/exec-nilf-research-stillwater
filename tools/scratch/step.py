"""Trace the first stone step and its eastern neighbor into Hivemind source."""

from hive import call, link, scratchpad, show, state

u = state("u", "i32", 168)
with scratchpad(link("relief"), link("erosion"), u) as pad:
    depth = 44
    show(call("relief::ridges", u.v, depth, 37))
    show(call("erosion::path_distance", u.v, depth))

    # Move one grid cell east. The next live run starts here.
    u.v = u.v + 8
    clearance = call("erosion::path_distance", u.v, depth)
    show(clearance)

source = bytes(pad)
