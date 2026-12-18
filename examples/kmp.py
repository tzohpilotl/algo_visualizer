INPUTS = [("Text", "str"), ("Pattern", "str")]


def solve(text: str, pattern: str) -> list[int]:
    """Knuth-Morris-Pratt: start index of every occurrence of pattern in text."""
    n, m = len(text), len(pattern)
    lps = [0] * m  # lps[k]: longest proper prefix of pattern[:k+1] that is also a suffix
    matches: list[int] = []

    def step(note, text_ptrs=None, pat_ptrs=None, lps_ptrs=None):
        arrays = {"Text": list(text), "Pattern": list(pattern), "lps": lps}
        if matches:
            arrays["matches"] = matches
        return {
            "arrays": arrays,
            "pointers": {"Text": text_ptrs or {}, "Pattern": pat_ptrs or {},
                         "lps": lps_ptrs or {}},
            "note": note,
        }

    # Phase 1: build the lps (failure) table from the pattern alone.
    k, i = 0, 1  # k = length of the current matched prefix
    yield step("build lps: lps[0] is always 0", pat_ptrs={"k": 0, "i": 1},
               lps_ptrs={"i": 1})
    while i < m:
        if pattern[i] == pattern[k]:
            k += 1
            lps[i] = k
            yield step(f"Pattern[i] == Pattern[k]: lps[{i}] = {k}",
                       pat_ptrs={"k": k - 1, "i": i}, lps_ptrs={"i": i})
            i += 1
        elif k:
            yield step(f"mismatch: fall back k = lps[{k - 1}] = {lps[k - 1]}",
                       pat_ptrs={"k": k, "i": i}, lps_ptrs={"k-1": k - 1})
            k = lps[k - 1]
        else:
            lps[i] = 0
            yield step(f"mismatch with k = 0: lps[{i}] = 0",
                       pat_ptrs={"k": 0, "i": i}, lps_ptrs={"i": i})
            i += 1

    # Phase 2: scan the text; i never moves back, j falls back via lps.
    i = j = 0
    while i < n:
        if text[i] == pattern[j]:
            yield step(f"Text[i] == Pattern[j] ({text[i]!r})",
                       text_ptrs={"i": i}, pat_ptrs={"j": j})
            i += 1
            j += 1
            if j == m:
                matches.append(i - m)
                yield step(f"full match at index {i - m}",
                           text_ptrs={"i": i - 1}, pat_ptrs={"j": m - 1})
                j = lps[j - 1]
        else:
            yield step(f"Text[i] != Pattern[j] ({text[i]!r} vs {pattern[j]!r})",
                       text_ptrs={"i": i}, pat_ptrs={"j": j})
            if j:
                j = lps[j - 1]
            else:
                i += 1
    yield step(f"done: {len(matches)} match(es)")
    return matches
