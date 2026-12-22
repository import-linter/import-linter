from io import StringIO

from rich.console import Console

from importlinter.application import output


def _render_with_color(fn) -> str:
    buffer = StringIO()
    original_console = output.console
    output.console = Console(
        file=buffer,
        force_terminal=True,
        color_system="standard",
        highlight=False,
    )
    try:
        fn()
    finally:
        output.console = original_console
    return buffer.getvalue()


def test_print_preserves_color_with_bold():
    result = _render_with_color(lambda: output.print("Error", bold=True, color="red"))

    assert result == "\x1b[1;31mError\x1b[0m\n"


def test_print_error_and_success_include_color():
    result = _render_with_color(
        lambda: (
            output.print_error("Broken"),
            output.print_success("Kept"),
        )
    )

    assert result == "\x1b[1;31mBroken\x1b[0m\n\x1b[1;32mKept\x1b[0m\n"


def test_print_heading_preserves_style_color_with_bold():
    result = _render_with_color(
        lambda: output.print_heading("Broken", output.HEADING_LEVEL_THREE, style=output.ERROR)
    )

    assert result == "\x1b[1;31mBroken\x1b[0m\n\x1b[1;31m------\x1b[0m\n\n"


def test_print_does_not_parse_text_as_rich_markup():
    result = _render_with_color(
        lambda: (
            output.print("No [legacy] imports"),
            output.print("No [/bold] imports"),
            output.print_error("Bad [/red] value"),
        )
    )

    assert result == (
        "No [legacy] imports\nNo [/bold] imports\n\x1b[1;31mBad [/red] value\x1b[0m\n"
    )
