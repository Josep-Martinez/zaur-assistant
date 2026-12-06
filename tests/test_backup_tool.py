from __future__ import annotations

import io
import sys
import tarfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backup_tool import ROOT_NAMES, safe_member_path, validate_archive


class BackupPathTests(unittest.TestCase):
    def test_relative_path_inside_allowed_root_is_accepted(self) -> None:
        self.assertEqual(
            safe_member_path("data/nested/session.db").parts,
            ("data", "nested", "session.db"),
        )

    def test_absolute_traversal_and_unknown_roots_are_rejected(self) -> None:
        for path in ("/etc/passwd", "data/../../etc/passwd", "other/file"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_member_path(path)

    def validate(
        self, entries: list[tuple[str, bytes | str | None, str]]
    ) -> tarfile.TarFile:
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w") as archive:
            for name, body, kind in entries:
                member = tarfile.TarInfo(name)
                if kind == "dir":
                    member.type = tarfile.DIRTYPE
                    archive.addfile(member)
                elif kind == "symlink":
                    member.type = tarfile.SYMTYPE
                    member.linkname = str(body)
                    archive.addfile(member)
                elif kind == "hardlink":
                    member.type = tarfile.LNKTYPE
                    member.linkname = str(body)
                    archive.addfile(member)
                else:
                    content = body if isinstance(body, bytes) else b"fixture"
                    member.size = len(content)
                    archive.addfile(member, io.BytesIO(content))
        stream.seek(0)
        return tarfile.open(fileobj=stream, mode="r:")

    def roots(self) -> list[tuple[str, bytes | str | None, str]]:
        return [(root, None, "dir") for root in ROOT_NAMES]

    def test_valid_archive_and_expected_config_symlinks_pass(self) -> None:
        entries = self.roots() + [
            ("data/config.yaml", "../config/config.yaml", "symlink"),
            ("data/.env", "../credentials/.env", "symlink"),
            ("data/session.db", b"fixture", "file"),
        ]
        archive = self.validate(entries)
        with archive:
            self.assertEqual(len(validate_archive(archive)), len(entries))

    def test_symlink_escape_and_cross_volume_link_are_rejected(self) -> None:
        for link in ("../../etc/passwd", "../credentials/.env"):
            entries = self.roots() + [("data/evil", link, "symlink")]
            archive = self.validate(entries)
            with archive, self.subTest(link=link), self.assertRaises(ValueError):
                validate_archive(archive)

    def test_symlink_parent_is_rejected_regardless_of_tar_order(self) -> None:
        entries = self.roots() + [
            ("data/link/child", b"fixture", "file"),
            ("data/link", "inside", "symlink"),
        ]
        archive = self.validate(entries)
        with archive, self.assertRaises(ValueError):
            validate_archive(archive)

    def test_hard_links_and_duplicate_paths_are_rejected(self) -> None:
        entries = self.roots() + [("data/link", "data/file", "hardlink")]
        archive = self.validate(entries)
        with archive, self.assertRaises(ValueError):
            validate_archive(archive)
        entries = self.roots() + [
            ("data/file", b"one", "file"),
            ("data/file", b"two", "file"),
        ]
        archive = self.validate(entries)
        with archive, self.assertRaises(ValueError):
            validate_archive(archive)


if __name__ == "__main__":
    unittest.main()
