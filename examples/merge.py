INPUTS = [("Array A", "digits"), ("Array B", "digits")]


def solve(a: list[int], b: list[int]) -> list[int]:
    """Merge two sorted arrays with two pointers."""
    out: list[int] = []
    i = j = 0

    def step(note):
        return {
            "arrays": {"A": a, "B": b, "out": out},
            "pointers": {"A": {"i": i}, "B": {"j": j}},
            "note": note,
        }

    yield step("start")
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i])
            i += 1
            yield step("A[i] <= B[j]: take from A")
        else:
            out.append(b[j])
            j += 1
            yield step("A[i] > B[j]: take from B")
    out += a[i:] + b[j:]
    i, j = len(a), len(b)
    yield step("append the leftovers")
    return out
