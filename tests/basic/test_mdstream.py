from textwrap import dedent

from rich.text import Text

from aider.mdstream import MarkdownStream


def render(markdown):
    lines = MarkdownStream()._render_markdown_to_lines(markdown)
    return Text.from_ansi("".join(lines)).plain


def test_nested_fences_in_streaming_edit_block():
    edit = dedent(
        """\
        ```markdown
        README.md
        <<<<<<< SEARCH
          ```bash
          fortune
          ```
        =======
          ```bash
          fortune | cowsay
          ```
        >>>>>>> REPLACE
        ```
        """
    )
    partial = render(edit.split(">>>>>>> REPLACE")[0])
    assert "=======" in partial
    assert partial.count("```bash") == 2

    output = render(edit + "\n**Done** with the example.")
    assert output.count("```bash") == 2
    assert ">>>>>>> REPLACE" in output
    assert "Done with the example." in output


def test_edit_fences_with_filename_outside_and_ordinary_markdown():
    text = dedent(
        """\
        README.md
        ```md
        <<<<<<< SEARCH
        ````
        =======
        ```
        >>>>>>> REPLACE
        ```

        ```python
        print(1)
        ```

        **Finished**
        """
    )
    output = render(text)
    assert "````" in output
    assert ">>>>>>> REPLACE" in output
    assert "```python" not in output
    assert "Finished" in output and "**Finished**" not in output
