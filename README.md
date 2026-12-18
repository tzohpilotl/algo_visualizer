# visualize_array

A small Textual workbench for studying algorithms: type some inputs, run an
implementation, and step through it visually.

    uv run main.py

## Layout

Algorithm picker, the implementation (scrollable), the inputs, the steps and
finally the result.

## Keys

| Key | Action |
|---|---|
| Enter (in any input) | Run, once every input is filled in |
| Ctrl+R | Re-read the algorithm file and the examples list, then run |
| PageDown / PageUp | Next / previous step (while an input is focused) |
| Tab | Move focus (to scroll the code box, focus it and use the arrow keys) |

Each run happens in a fresh child process with a timeout (`TIMEOUT` in
`main.py`, 5 s). Anything the algorithm prints is shown under the result.

## Adding an algorithm

Drop a `.py` file in `examples/`. It shows up in the picker (press Ctrl+R if
the app is already running). The file must define `solve` and may define
`INPUTS`.

### `INPUTS`

One `(label, kind)` per argument of `solve`. It is read without running the
file, so keep it a plain literal. Omit it for two `"digits"` inputs.

| Kind | You type | `solve` receives |
|---|---|---|
| `"digits"` | `9042` | `[9, 0, 4, 2]` |
| `"ints"` | `3, -1 7` | `[3, -1, 7]` |
| `"str"` | `ababc` | `"ababc"` |

### `solve`

Either a plain function (`return` the result) or a generator that yields
steps for the visualizer and `return`s the result.

A step is a dict, every key optional:

```python
yield {
    "arrays":   {"A": a, "B": b, "out": out},    # name -> list to draw
    "pointers": {"A": {"i": i}, "B": {"j": j}},  # array name -> {label: index}
    "note":     "compare 3 and 5",               # text shown above the arrays
}
```

- Lists are copied when yielded, so it is safe to keep mutating them.
- A pointer whose index is out of range is not drawn.
- At most 5000 steps are kept (`MAX_STEPS` in `runner.py`).
- Inputs and results must be JSON-serializable.

See `examples/merge.py` and `examples/kmp.py`.
