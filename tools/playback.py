# Copyright (C) MMVIII - MMXXVI Execute Software.  All rights reserved.
"""Scene inputs shared by the interactive inspector and the headless stream."""


def next_seed(seed):
    # Match New scene on the phone. Every seed is visited before one repeats.
    return (21 * seed + 3791) % 10000


def scene_args(frame, seed, camera, scale):
    return ["--live", str(frame), str(seed), str(camera), str(scale)]
