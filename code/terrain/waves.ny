module waves

import contours
inline hive "fold.hvb"

# Fold the signed phase around zero to get a triangular ridge.
pub fn wave(x: i32, w: i32) -> i32
    return contours::distance(phase(x, w))
end fn
