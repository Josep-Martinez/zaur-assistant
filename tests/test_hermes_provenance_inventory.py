from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from generate_python_lock_sbom import build_sbom
from verify_hermes_vendor import (
    _git_blob_sha1,
    _is_excluded,
    _checkout_eol_attributes,
    _normalize_checkout_eol,
)


ROOT = Path(__file__).resolve().parents[1]


class HermesProvenanceInventoryTests(unittest.TestCase):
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
