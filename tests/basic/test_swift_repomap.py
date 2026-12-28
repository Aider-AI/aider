from aider.io import InputOutput
from aider.repomap import RepoMap


def test_swift_properties_exclude_local_bindings(tmp_path):
    source = tmp_path / "Music.swift"
    source.write_text(
        """let defaultWidth = 26
struct Music {
    var width: Int
    func adjustVisualAppearance() {
        var margins = defaultWidth
        margins += width
        let adjusted = margins
        print(adjusted)
    }
}
enum Layout {
    static let spacing = 8
}
"""
    )
    repo_map = RepoMap(root=str(tmp_path), io=InputOutput())
    tags = repo_map.get_tags_raw(str(source), source.name)
    definitions = {tag.name for tag in tags if tag.kind == "def"}

    assert {"defaultWidth", "width", "adjustVisualAppearance", "spacing"} <= definitions
    assert "margins" not in definitions
    assert "adjusted" not in definitions
