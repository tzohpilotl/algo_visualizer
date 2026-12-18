INPUTS = [("Sorted A", "ints"), ("Sorted B", "ints")]


def solve(a: list[int], b: list[int]) -> float:
    """Median of two sorted arrays in O(log(min(m, n))): binary-search a cut."""
    if a != sorted(a) or b != sorted(b):
        raise ValueError("both arrays must be sorted")
    swapped = len(a) > len(b)
    if swapped:  # always binary-search the shorter array
        a, b = b, a
    m, n = len(a), len(b)
    half = (m + n + 1) // 2  # size of the combined left half
    lo, hi = 0, m
    inf = float("inf")

    def at(arr, k):  # arr[k], or +-infinity past either end
        return -inf if k < 0 else inf if k >= len(arr) else arr[k]

    def step(note, i, j):
        # L is the last element left of a cut, R the first one right of it.
        return {
            "arrays": {"A": a, "B": b},
            "pointers": {"A": {"lo": lo, "hi": hi, "L": i - 1, "R": i},
                         "B": {"L": j - 1, "R": j}},
            "note": note,
        }

    yield step("swapped so A is the shorter array" if swapped else "A is the shorter array", -1, -1)
    while lo <= hi:
        i = (lo + hi) // 2  # cut A before index i ...
        j = half - i  # ... and B before j, so the left sides hold `half` items
        a_l, a_r, b_l, b_r = at(a, i - 1), at(a, i), at(b, j - 1), at(b, j)
        if a_l <= b_r and b_l <= a_r:
            yield step(f"cut A at {i}, B at {j}: A.L={a_l} <= B.R={b_r} and "
                       f"B.L={b_l} <= A.R={a_r}: valid cut", i, j)
            left = max(a_l, b_l)
            return left if (m + n) % 2 else (left + min(a_r, b_r)) / 2
        if a_l > b_r:
            yield step(f"cut A at {i}, B at {j}: A.L={a_l} > B.R={b_r}: move the cut left", i, j)
            hi = i - 1
        else:
            yield step(f"cut A at {i}, B at {j}: B.L={b_l} > A.R={a_r}: move the cut right", i, j)
            lo = i + 1
