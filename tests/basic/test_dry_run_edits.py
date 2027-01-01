import tempfile
import unittest
from pathlib import Path

from aider.coders.editblock_coder import do_replace as editblock_do_replace
from aider.coders.patch_coder import ActionType, Chunk, PatchAction, PatchCoder
from aider.coders.udiff_coder import UnifiedDiffCoder
from aider.io import InputOutput


def make_coder(cls, root, dry_run, io_dry_run=None):
    coder = object.__new__(cls)
    coder.root = str(root)
    coder.abs_root_path_cache = {}
    coder.dry_run = dry_run
    coder.io = InputOutput(
        pretty=False,
        yes=True,
        dry_run=dry_run if io_dry_run is None else io_dry_run,
    )
    return coder


def patch_edits():
    return [
        ("del.py", PatchAction(type=ActionType.DELETE, path="del.py")),
        (
            "move.py",
            PatchAction(
                type=ActionType.UPDATE,
                path="move.py",
                move_path="sub/moved.py",
                chunks=[Chunk(orig_index=0, del_lines=["y = 2"], ins_lines=["y = 3"])],
            ),
        ),
        (
            "newdir/add.py",
            PatchAction(type=ActionType.ADD, path="newdir/add.py", new_content="z = 3"),
        ),
    ]


class TestDryRunEdits(unittest.TestCase):
    def test_patch_dry_run_does_not_mutate_filesystem(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "del.py").write_text("x = 1\n")
            (root / "move.py").write_text("y = 2\n")

            coder = make_coder(PatchCoder, root, dry_run=True)
            coder.apply_edits(patch_edits())

            self.assertEqual((root / "del.py").read_text(), "x = 1\n")
            self.assertEqual((root / "move.py").read_text(), "y = 2\n")
            self.assertFalse((root / "sub").exists())
            self.assertFalse((root / "newdir").exists())

    def test_patch_non_dry_run_still_applies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "del.py").write_text("x = 1\n")
            (root / "move.py").write_text("y = 2\n")

            coder = make_coder(PatchCoder, root, dry_run=False)
            coder.apply_edits(patch_edits())

            self.assertFalse((root / "del.py").exists())
            self.assertFalse((root / "move.py").exists())
            self.assertEqual((root / "sub/moved.py").read_text(), "y = 3\n")
            self.assertEqual((root / "newdir/add.py").read_text(), "z = 3\n")

    def test_patch_dry_run_still_validates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "move.py").write_text("y = 2\n")
            coder = make_coder(PatchCoder, root, dry_run=True)

            bad_update = PatchAction(
                type=ActionType.UPDATE,
                path="move.py",
                chunks=[Chunk(orig_index=0, del_lines=["nope"], ins_lines=["y = 3"])],
            )
            with self.assertRaises(ValueError):
                coder.apply_edits([("move.py", bad_update)])
            self.assertEqual((root / "move.py").read_text(), "y = 2\n")

            add_existing = PatchAction(type=ActionType.ADD, path="move.py", new_content="z = 3")
            with self.assertRaises(ValueError):
                coder.apply_edits([("move.py", add_existing)])

            # Deleting a missing file remains a warning, not an error.
            coder.apply_edits(
                [("missing.py", PatchAction(type=ActionType.DELETE, path="missing.py"))]
            )

    def test_patch_coder_dry_run_flag_alone_prevents_delete(self):
        # Even if io.dry_run were not set, the coder flag must protect files.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "del.py").write_text("x = 1\n")
            coder = make_coder(PatchCoder, root, dry_run=True, io_dry_run=False)
            coder.apply_edits([("del.py", PatchAction(type=ActionType.DELETE, path="del.py"))])
            self.assertTrue((root / "del.py").exists())

    def test_udiff_dry_run_does_not_create_new_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            coder = make_coder(UnifiedDiffCoder, root, dry_run=True)
            coder.apply_edits([("created.py", ["+a = 1\n"])])
            self.assertFalse((root / "created.py").exists())

    def test_udiff_non_dry_run_creates_new_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            coder = make_coder(UnifiedDiffCoder, root, dry_run=False)
            coder.apply_edits([("created.py", ["+a = 1\n"])])
            self.assertEqual((root / "created.py").read_text(), "a = 1\n")

    def test_editblock_do_replace_dry_run_does_not_create_new_file(self):
        with tempfile.TemporaryDirectory() as td:
            fname = Path(td) / "created.py"
            res = editblock_do_replace(
                str(fname), None, "", "a = 1\n", fence=("```", "```"), dry_run=True
            )
            self.assertEqual(res, "a = 1\n")
            self.assertFalse(fname.exists())

            res = editblock_do_replace(str(fname), None, "", "a = 1\n", fence=("```", "```"))
            self.assertEqual(res, "a = 1\n")
            self.assertTrue(fname.exists())


if __name__ == "__main__":
    unittest.main()
