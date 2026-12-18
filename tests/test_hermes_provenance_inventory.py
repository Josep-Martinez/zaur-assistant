from __future__ import annotations

import sys
import unittest
import hashlib
import http.client
import io
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from generate_python_lock_sbom import build_sbom
from verify_hermes_vendor import (
    VerificationError,
    _read_json,
    _compare_local_inventory,
    _git_blob_sha1,
    _is_excluded,
    _checkout_eol_attributes,
    _normalize_checkout_eol,
    _validate_delta_path,
)


ROOT = Path(__file__).resolve().parents[1]


class HermesProvenanceInventoryTests(unittest.TestCase):
    def test_github_api_json_read_retries_an_incomplete_response(self) -> None:
        with (
            patch(
                "verify_hermes_vendor.urllib.request.urlopen",
                side_effect=[
                    http.client.IncompleteRead(b"{"),
                    io.BytesIO(b'{"ok":true}'),
                ],
            ),
            patch("verify_hermes_vendor.time.sleep") as sleep,
        ):
            self.assertEqual(_read_json("https://api.github.test/tree"), {"ok": True})
        sleep.assert_called_once_with(1)

    def test_git_blob_hash_uses_git_object_header(self) -> None:
        self.assertEqual(
            _git_blob_sha1(b"hello\n"),
            "ce013625030ba8dba906f756967f9e9ca394464a",
        )

    def test_checkout_eol_normalization_uses_effective_git_attribute(self) -> None:
        self.assertEqual(
            _normalize_checkout_eol(b"first\r\nsecond\r\n", "crlf"), b"first\nsecond\n"
        )
        self.assertEqual(_normalize_checkout_eol(b"first\r\n", "lf"), b"first\n")
        self.assertEqual(_normalize_checkout_eol(b"first\r\n", None), b"first\r\n")

    def test_inventory_accepts_only_git_attribute_normalized_crlf_checkout(
        self,
    ) -> None:
        import tempfile

        canonical = b"first\nsecond\n"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "activate.ps1").write_bytes(b"first\r\nsecond\r\n")
            upstream = {"activate.ps1": self._tree_entry(canonical)}
            with patch(
                "verify_hermes_vendor._checkout_eol_attributes",
                return_value={"activate.ps1": "crlf"},
            ):
                result = _compare_local_inventory(upstream, root, [], [])
            self.assertEqual(result["checkout_eol_normalized_files"], 1)

            with patch(
                "verify_hermes_vendor._checkout_eol_attributes", return_value={}
            ):
                with self.assertRaisesRegex(VerificationError, "content mismatch"):
                    _compare_local_inventory(upstream, root, [], [])

    def test_reads_effective_checkout_eol_from_git_attributes(self) -> None:
        self.assertEqual(
            _checkout_eol_attributes(["activate.ps1"]),
            {"activate.ps1": "crlf"},
        )

    def test_only_declared_vendor_exclusions_match(self) -> None:
        exclusions = [".coderabbit.yaml", ".github/**"]
        self.assertTrue(_is_excluded(".coderabbit.yaml", exclusions))
        self.assertTrue(_is_excluded(".github/workflows/ci.yml", exclusions))
        self.assertFalse(_is_excluded(".github-archive/ci.yml", exclusions))
        self.assertFalse(_is_excluded("gateway/server.py", exclusions))

    def test_local_delta_paths_must_be_normalized_relative_git_paths(self) -> None:
        for path in (
            "",
            "../outside.py",
            "a/../outside.py",
            "./module.py",
            "C:/outside.py",
        ):
            with self.subTest(path=path):
                with self.assertRaises(VerificationError):
                    _validate_delta_path(path)
        self.assertEqual(
            _validate_delta_path("hermes_cli/zaur_policy.py"),
            "hermes_cli/zaur_policy.py",
        )

    @staticmethod
    def _tree_entry(content: bytes, mode: str = "100644") -> dict[str, str]:
        return {"sha": _git_blob_sha1(content), "mode": mode, "type": "blob"}

    @staticmethod
    def _delta(
        path: str, content: bytes, *, upstream_sha: str | None, mode: str = "100644"
    ) -> dict[str, str | None]:
        return {
            "path": path,
            "upstream_git_blob_sha1": upstream_sha,
            "local_sha256": hashlib.sha256(content).hexdigest(),
            "mode": mode,
            "reason": "synthetic regression fixture",
        }

    def test_local_delta_allowlist_preserves_full_upstream_comparison(self) -> None:
        original = b"before\n"
        changed = b"after\n"
        kept = b"still upstream\n"
        added = b"ZAUR addition\n"
        with self.subTest("modified upstream file and explicit addition are accepted"):
            import tempfile

            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "modified.py").write_bytes(changed)
                (root / "unchanged.py").write_bytes(kept)
                (root / "added.py").write_bytes(added)
                upstream = {
                    "modified.py": self._tree_entry(original),
                    "unchanged.py": self._tree_entry(kept),
                }
                declarations = [
                    self._delta(
                        "modified.py",
                        changed,
                        upstream_sha=upstream["modified.py"]["sha"],
                    ),
                    self._delta("added.py", added, upstream_sha=None),
                ]
                with patch(
                    "verify_hermes_vendor._checkout_eol_attributes", return_value={}
                ):
                    result = _compare_local_inventory(upstream, root, [], declarations)
                self.assertEqual(result["verified_files"], 3)
                self.assertEqual(result["verified_local_deltas"], 2)
                self.assertEqual(result["authorized_local_additions"], 1)

    def test_unlisted_change_and_addition_are_rejected(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "changed.py").write_bytes(b"not upstream")
            upstream = {"changed.py": self._tree_entry(b"upstream")}
            with patch(
                "verify_hermes_vendor._checkout_eol_attributes", return_value={}
            ):
                with self.assertRaisesRegex(VerificationError, "content mismatch"):
                    _compare_local_inventory(upstream, root, [], [])
                (root / "added.py").write_bytes(b"unapproved")
                with self.assertRaisesRegex(VerificationError, r"extra \(1\)"):
                    _compare_local_inventory(upstream, root, [], [])

    def test_declared_local_delta_rejects_stale_hash_wrong_mode_and_wrong_upstream(
        self,
    ) -> None:
        import tempfile

        original = b"upstream\n"
        changed = b"local\n"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "module.py"
            path.write_bytes(changed)
            upstream = {"module.py": self._tree_entry(original)}
            valid = self._delta(
                "module.py", changed, upstream_sha=upstream["module.py"]["sha"]
            )
            bad_hash = {**valid, "local_sha256": "0" * 64}
            bad_mode = {**valid, "mode": "100755"}
            bad_upstream = {**valid, "upstream_git_blob_sha1": "0" * 40}
            with patch(
                "verify_hermes_vendor._checkout_eol_attributes", return_value={}
            ):
                for declaration, message in (
                    (bad_hash, "content or mode mismatch"),
                    (bad_mode, "content or mode mismatch"),
                    (bad_upstream, "upstream blob differs from the pin"),
                ):
                    with self.subTest(message=message):
                        with self.assertRaisesRegex(VerificationError, message):
                            _compare_local_inventory(upstream, root, [], [declaration])

    def test_stale_delta_and_authorized_deletion_are_rejected(self) -> None:
        import tempfile

        content = b"unchanged upstream\n"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "module.py").write_bytes(content)
            upstream = {"module.py": self._tree_entry(content)}
            stale = self._delta(
                "module.py", content, upstream_sha=upstream["module.py"]["sha"]
            )
            with patch(
                "verify_hermes_vendor._checkout_eol_attributes", return_value={}
            ):
                with self.assertRaisesRegex(
                    VerificationError, "stale local Hermes delta"
                ):
                    _compare_local_inventory(upstream, root, [], [stale])
                (root / "module.py").unlink()
                with self.assertRaisesRegex(
                    VerificationError, "declared local Hermes delta is missing"
                ):
                    _compare_local_inventory(upstream, root, [], [stale])
                with self.assertRaisesRegex(VerificationError, r"missing \(1\)"):
                    _compare_local_inventory(upstream, root, [], [])

    def test_python_lock_sbom_lists_locked_entries_without_inventing_licenses(
        self,
    ) -> None:
        document = build_sbom(ROOT / "engine/uv.lock", "Hermes Python lock inventory")
        self.assertEqual(document["spdxVersion"], "SPDX-2.3")
        self.assertEqual(len(document["packages"]), 339)
        self.assertEqual(document["packages"][0]["licenseDeclared"], "MIT")
        self.assertTrue(
            all(
                package["licenseDeclared"] == "NOASSERTION"
                for package in document["packages"][1:]
            )
        )
        misaki = next(
            package for package in document["packages"] if package["name"] == "misaki"
        )
        self.assertIn(
            "pkg:github/NousResearch/misaki@f03fd2be7346952a83d3d4845c217fc7667f322d",
            {ref["referenceLocator"] for ref in misaki["externalRefs"]},
        )


if __name__ == "__main__":
    unittest.main()
