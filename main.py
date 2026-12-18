import ast
import asyncio
import json
import re
import sys
from pathlib import Path

from rich import box
from rich.console import Group
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.validation import Length
from textual.widgets import Footer, Input, Select, Static


TIMEOUT = 5.0  # seconds before solve() is killed
RUNNER = Path(__file__).with_name("runner.py")
EXAMPLES = RUNNER.with_name("examples")

# How each kind of input is typed and turned into the argument given to solve().
#   digits: "9042"      -> [9, 0, 4, 2]
#   ints:   "3, -1  7"  -> [3, -1, 7]
#   str:    "abab"      -> "abab"
KINDS = {
    "digits": (r"\d*", "digits, e.g. 9042"),
    "ints": (r"[-\d,\s]*", "integers, e.g. 3, -1, 7"),
    "str": (None, "any text"),
}
DEFAULT_INPUTS = (("Array A", "digits"), ("Array B", "digits"))


def list_examples() -> list[Path]:
    return sorted(EXAMPLES.glob("*.py"))


def read_inputs(path: Path) -> tuple[tuple[tuple[str, str], ...], str | None]:
    """Read INPUTS from an algorithm file without running it -> (spec, error message)."""
    try:
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "INPUTS" for t in node.targets
            ):
                spec = tuple((str(t), str(k)) for t, k in ast.literal_eval(node.value))
                bad = [k for _, k in spec if k not in KINDS]
                if not spec or bad:
                    return DEFAULT_INPUTS, f"INPUTS: unknown kind {bad or '(empty)'}; use {list(KINDS)}"
                return spec, None
    except (SyntaxError, ValueError, TypeError) as e:
        return DEFAULT_INPUTS, f"Could not read INPUTS ({e}); using defaults"
    return DEFAULT_INPUTS, None


def parse_value(kind: str, text: str):
    if kind == "digits":
        return [int(ch) for ch in text]
    if kind == "ints":
        return [int(t) for t in re.split(r"[,\s]+", text.strip()) if t]
    return text


def make_cells(values) -> list[Static]:
    """One bordered box per value, with its index on the bottom border."""
    cells = []
    for index, value in enumerate(values):
        cell = Static(str(value), classes="box")
        cell.border_subtitle = str(index)
        cells.append(cell)
    return cells


def render_step(step: dict, number: int, total: int, truncated: bool) -> Group:
    """Draw one step: a header, then each array as a row of boxes with pointers."""
    pointers = step.get("pointers", {})
    header = f"Step {number}/{total}" + (" (truncated)" if truncated else "")
    if step.get("note"):
        header += f" - {step['note']}"
    parts: list = [Text(header, style="bold")]
    for name, values in step.get("arrays", {}).items():
        marks: dict[int, list[str]] = {}
        for label, index in pointers.get(name, {}).items():
            marks.setdefault(index, []).append(label)
        table = Table(title=name, title_justify="left", box=box.ROUNDED,
                      pad_edge=False, show_header=False)
        for i in range(len(values)):
            table.add_column(justify="center", min_width=3)
        table.add_row(*(
            Text(str(v), style="bold black on yellow" if i in marks else "")
            for i, v in enumerate(values)
        ), end_section=True)  # rule between the data and the indexes
        table.add_row(*(Text(str(i), style="dim") for i in range(len(values))))
        table.add_row(*(Text("^" + ",".join(marks.get(i, [])) if i in marks else "",
                             style="bold yellow") for i in range(len(values))))
        parts.append(table)
    return Group(*parts)


class SourceBox(VerticalScroll):
    """Scrollable code box; says so on its border while it has the focus."""

    def on_focus(self) -> None:
        self.border_subtitle = "↑/↓ PgUp/PgDn scroll"

    def on_blur(self) -> None:
        self.border_subtitle = ""


class ArrayPanel(Vertical):
    """A required input of a given kind, plus the cells built from its value."""

    def __init__(self, title: str, kind: str, value: str = "", **kwargs) -> None:
        super().__init__(**kwargs)
        self.title = title
        self.kind = kind
        self.initial = value
        self.parsed = None

    def compose(self) -> ComposeResult:
        restrict, hint = KINDS[self.kind]
        yield Input(
            value=self.initial,
            placeholder=f"{self.title}: {hint}, press Enter",
            restrict=restrict,
            validators=[Length(minimum=1, failure_description="Required")],
            valid_empty=False,  # empty counts as invalid (red border)
        )
        yield Horizontal(classes="row")

    @property
    def input(self) -> Input:
        return self.query_one(Input)

    async def show(self) -> None:
        """Parse the input (may raise ValueError) and draw one cell per item."""
        self.parsed = parse_value(self.kind, self.input.value)
        row = self.query_one(".row", Horizontal)
        await row.remove_children()
        await row.mount_all(make_cells(list(self.parsed)))


class HorizontalRulesApp(App):

    CSS_PATH = "horizontal_rules.tcss"
    BINDINGS = [
        ("ctrl+r", "rerun", "Reload & run"),
        ("pageup", "step(-1)", "Prev step"),
        ("pagedown", "step(1)", "Next step"),
    ]
    steps: list[dict] = []
    truncated = False
    step_index = 0

    def __init__(self) -> None:
        super().__init__()
        examples = list_examples()
        if not examples:
            raise SystemExit(f"No algorithms found: add .py files to {EXAMPLES}")
        self.algo_path = examples[0]

    def compose(self) -> ComposeResult:
        spec, _ = read_inputs(self.algo_path)
        yield Select(self.example_options(), value=self.algo_path,
                     allow_blank=False, id="picker")
        with SourceBox(id="source-box"):
            yield Static("", id="source")
        with Horizontal(id="panels"):
            for title, kind in spec:
                yield ArrayPanel(title, kind)
        yield Static("", id="steps")
        yield Static("Result", id="result-title")
        yield Horizontal(id="result", classes="row")
        yield Static("", id="error")
        yield Footer()

    @staticmethod
    def example_options() -> list[tuple[str, Path]]:
        return [(p.stem, p) for p in list_examples()]

    def on_mount(self) -> None:
        self.show_source()
        self.query_one(ArrayPanel).input.focus()
        _, error = read_inputs(self.algo_path)
        if error:
            self.notify(error, severity="warning")

    async def on_select_changed(self, event: Select.Changed) -> None:
        """Switch algorithm: show its source and inputs, clear the old output."""
        event.stop()
        if event.value == self.algo_path:
            return
        self.algo_path = event.value
        self.steps = []
        self.show_step()
        await self.query_one("#result", Horizontal).remove_children()
        self.query_one("#error", Static).update("")
        self.show_source()
        await self.sync_inputs(same_kind_only=True)
        self.query_one(ArrayPanel).input.focus()

    def action_step(self, delta: int) -> None:
        if self.steps:
            self.step_index = max(0, min(len(self.steps) - 1, self.step_index + delta))
            self.show_step()

    def show_step(self) -> None:
        panel = self.query_one("#steps", Static)
        panel.display = bool(self.steps)
        if self.steps:
            panel.update(render_step(self.steps[self.step_index], self.step_index + 1,
                                     len(self.steps), self.truncated))

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter in any input runs everything, once both arrays are filled in."""
        event.stop()
        await self.submit()

    async def sync_inputs(self, same_kind_only: bool = False) -> list[ArrayPanel]:
        """Rebuild the input panels if INPUTS changed, keeping typed values.

        With same_kind_only (switching algorithm) a value is kept only when the
        input at that position has the same kind; otherwise "9042" would end up
        in a text input, or the other way round.
        """
        spec, error = read_inputs(self.algo_path)
        if error:
            self.notify(error, severity="warning")
        panels = list(self.query(ArrayPanel))
        if spec != tuple((p.title, p.kind) for p in panels):
            old = [(p.kind, p.input.value) for p in panels]

            def keep(n: int, kind: str) -> str:
                if n < len(old) and (not same_kind_only or old[n][0] == kind):
                    return old[n][1]
                return ""

            container = self.query_one("#panels", Horizontal)
            await container.remove_children()
            await container.mount_all(
                [ArrayPanel(t, k, keep(n, k)) for n, (t, k) in enumerate(spec)]
            )
            panels = list(self.query(ArrayPanel))
        return panels

    async def submit(self) -> None:
        panels = await self.sync_inputs()
        missing = [p for p in panels if not p.input.value.strip()]
        if missing:
            for p in missing:
                p.input.validate("")  # mark invalid right away
            missing[0].input.focus()
            self.notify("Fill in every input first", severity="warning")
            return
        try:
            for p in panels:
                await p.show()
        except ValueError:
            self.notify(f"{p.title}: not a valid {p.kind} value", severity="error")
            p.input.focus()
            return
        self.run_algo([p.parsed for p in panels])

    def show_source(self) -> None:
        """Display the current contents of the selected algorithm file."""
        self.query_one("#source-box").border_title = self.algo_path.name
        self.query_one("#source", Static).update(
            Syntax(self.algo_path.read_text().rstrip(), "python", theme="monokai",
                   background_color="default")
        )

    async def action_rerun(self) -> None:
        # Pick up files added to examples/ since startup, keeping the selection.
        picker = self.query_one("#picker", Select)
        with picker.prevent(Select.Changed):  # not a user choice: keep inputs
            picker.set_options(self.example_options())
            if self.algo_path.exists():
                picker.value = self.algo_path
        await self.submit()

    @work(exclusive=True)
    async def run_algo(self, args: list) -> None:
        """Run solve(*args) in a child process with a timeout; show the result.

        A fresh process per run means edits to the algorithm file always apply, a hung or
        crashing solve() can't hurt the UI, and on timeout (or when a newer run
        cancels this one) the process is actually killed.
        """
        self.show_source()
        result_row = self.query_one("#result", Horizontal)
        status = self.query_one("#error", Static)
        await result_row.remove_children()
        self.steps = []
        self.show_step()
        status.update(f"[dim]running (timeout {TIMEOUT:g}s)...[/]")

        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(RUNNER), str(self.algo_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=RUNNER.parent,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(json.dumps({"args": args}).encode()),
                TIMEOUT,
            )
        except asyncio.TimeoutError:
            status.update(f"[red]Timed out after {TIMEOUT:g}s (process killed)[/]")
            return
        finally:
            if proc.returncode is None:  # timeout or cancelled by a newer run
                proc.kill()
                await proc.wait()

        try:
            reply = json.loads(stdout)
        except ValueError:
            status.update(
                f"[red]Runner crashed (exit {proc.returncode}):\n"
                f"{stderr.decode(errors='replace')}[/]"
            )
            return

        printed = reply.get("stdout", "").rstrip()
        note = f"[dim]stdout:[/]\n{printed}" if printed else ""
        if not reply["ok"]:
            status.update(f"[red]{reply['error']}[/]\n{note}")
            return
        status.update(note)
        self.steps = reply.get("steps", [])
        self.truncated = reply.get("truncated", False)
        self.step_index = 0
        self.show_step()
        value = reply["result"]
        if isinstance(value, list):
            await result_row.mount_all(make_cells(value))
        else:
            await result_row.mount(Static(str(value), classes="box"))


if __name__ == "__main__":
    HorizontalRulesApp().run()
