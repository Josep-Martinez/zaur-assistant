from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stage_hermes_payload import (  # noqa: E402
    MANIFEST_NAME,
    MARKER_NAME,
    PayloadError,
    create_payload,
    verify_payload,
)


VERSION = "v0.23.6"
COMMIT = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"


class HermesRuntimePayloadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "engine"
        self.destination = self.root / "install"
        self.source.mkdir()
        self.destination.mkdir()
        self._write_source("LICENSE", "MIT\n")
        self._write_source("pyproject.toml", "[project]\nname = 'hermes-agent'\n")
        self._write_source("uv.lock", "version = 1\n")
        self._write_source("pm/lock.json", "{}\n")
        self._write_source("scripts/install.sh", "#!/bin/bash\n")
        self._write_source("scripts/write_install_stamp.py", "print('stamp')\n")
        self._write_source("hermes_cli/_launchers.py", "print('launchers')\n")
        self._write_source("hermes_cli/main.py", "print('runtime')\n", mode=0o751)
        self._write_source("plugins/web/ddgs/provider.py", "def register(): pass\n")
        self._write_source("plugins/example/plugin.py", "def register(): pass\n")
        self._write_source("plugins/platforms/photon/adapter.py", "optional = True\n")
        self._write_source("scripts/whatsapp-bridge/index.js", "optional = true\n")
        self._write_source("tests/test_example.py", "def test_fixture(): pass\n")
        self._write_source("tests-js/example.test.ts", "test('fixture', () => {})\n")
        self._write_source("pm/__pycache__/stale.cpython-312.pyc", "stale cache\n")
        self._write_source(".pytest_cache/v/cache/nodeids", "[]\n")

        self.node_manifests = [
            "package.json",
            "pnpm-lock.yaml",
            "pnpm-workspace.yaml",
            "apps/desktop/package.json",
            "apps/desktop/electron/native-fixture/package.json",
            "apps/shared/package.json",
            "tests/package.json",
            "tests-js/package.json",
            "ui-tui/package.json",
            "web/package.json",
            "website/package.json",
            "website/package-lock.json",
            "plugins/example/package.json",
            "plugins/example/package-lock.json",
            "plugins/platforms/example/sidecar/package.json",
            "plugins/platforms/photon/package.json",
            "scripts/whatsapp-bridge/package.json",
        ]
        for path in self.node_manifests:
            self._write_source(path, '{"name":"fixture"}\n')
        self._write_source("apps/desktop/src/main.ts", "desktop\n")
        self._write_source("apps/shared/src/types.ts", "export type T = string;\n")
        self._write_source("ui-tui/src/main.ts", "tui\n")
        self._write_source("web/src/main.tsx", "dashboard\n")
        self._write_source("website/src/index.tsx", "website\n")

    def _write_source(self, relative: str, contents: str, mode: int = 0o644) -> Path:
        path = self.source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        os.chmod(path, mode)
        return path

    def _source_snapshot(self) -> dict[str, tuple[bytes, int]]:
        snapshot: dict[str, tuple[bytes, int]] = {}
        for path in sorted(self.source.rglob("*")):
            if path.is_file():
                snapshot[path.relative_to(self.source).as_posix()] = (
                    path.read_bytes(),
                    path.stat().st_mode & 0o777,
                )
        return snapshot

    def _create_and_mark(self) -> dict[str, object]:
        manifest_sha256 = create_payload(
            self.source,
            self.destination,
            version=VERSION,
            commit=COMMIT,
        )
        (self.destination / MARKER_NAME).write_text(
            json.dumps(
                {
                    "schemaVersion": 2,
                    "version": VERSION,
                    "commit": COMMIT,
                    "payloadManifest": MANIFEST_NAME,
                    "payloadManifestSha256": manifest_sha256,
                },
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        return json.loads(
            (self.destination / MANIFEST_NAME).read_text(encoding="utf-8")
        )

    def test_filters_frontends_and_node_manifests_but_retains_python_runtime(
        self,
    ) -> None:
        before = self._source_snapshot()
        manifest = self._create_and_mark()

        for excluded in (
            "apps/desktop",
            "apps/shared",
            "plugins/platforms/photon",
            "scripts/whatsapp-bridge",
            "tests",
            "tests-js",
            "ui-tui",
            "web",
            "website",
        ):
            self.assertFalse((self.destination / excluded).exists(), excluded)
        for excluded in (
            "plugins/platforms/photon/adapter.py",
            "scripts/whatsapp-bridge/index.js",
        ):
            self.assertFalse((self.destination / excluded).exists(), excluded)
        for relative in self.node_manifests:
            self.assertFalse((self.destination / relative).exists(), relative)
        for relative in (
            "LICENSE",
            "pyproject.toml",
            "uv.lock",
            "pm/lock.json",
            "scripts/install.sh",
            "scripts/write_install_stamp.py",
            "hermes_cli/_launchers.py",
            "hermes_cli/main.py",
            "plugins/example/plugin.py",
            "plugins/web/ddgs/provider.py",
        ):
            self.assertTrue((self.destination / relative).is_file(), relative)
        self.assertEqual(
            (self.destination / "hermes_cli/main.py").stat().st_mode & 0o777, 0o751
        )
        self.assertEqual(
            manifest["policy"]["excludedDirectories"],
            [
                "apps/desktop",
                "apps/shared",
                "plugins/platforms/photon",
                "scripts/whatsapp-bridge",
                "tests",
                "tests-js",
                "ui-tui",
                "web",
                "website",
            ],
        )
        self.assertEqual(
            manifest["policy"]["excludedNodeManifestPaths"], sorted(self.node_manifests)
        )
        self.assertEqual(
            manifest["policy"]["excludedGeneratedDirectoryBasenames"],
            [".pytest_cache", "__pycache__"],
        )
        self.assertFalse((self.destination / "pm/__pycache__").exists())
        self.assertFalse((self.destination / ".pytest_cache").exists())
        self.assertEqual(
            self._source_snapshot(), before, "staging must not modify engine source"
        )
        self.assertEqual(
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            ),
            10,
        )

    def test_manifest_records_source_file_modes_and_hashes(self) -> None:
        manifest = self._create_and_mark()
        entry = next(
            item for item in manifest["files"] if item["path"] == "hermes_cli/main.py"
        )
        self.assertEqual(entry["mode"], "0751")
        self.assertEqual(
            entry["sha256"],
            hashlib.sha256(
                (self.destination / "hermes_cli/main.py").read_bytes()
            ).hexdigest(),
        )
        self.assertEqual(manifest["source"], {"version": VERSION, "commit": COMMIT})

    def test_verifier_rejects_modified_file_and_unexpected_file(self) -> None:
        self._create_and_mark()
        runtime_file = self.destination / "plugins/web/ddgs/provider.py"
        runtime_file.write_text("tampered\n", encoding="utf-8")
        with self.assertRaisesRegex(PayloadError, "content or mode mismatch"):
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            )

        runtime_file.write_text("def register(): pass\n", encoding="utf-8")
        (self.destination / "unexpected.py").write_text(
            "unexpected\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(PayloadError, "inventory mismatch"):
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            )

    def test_verifier_allows_only_declared_generated_runtime_paths(self) -> None:
        self._create_and_mark()
        generated = {
            ".hermes/bin/hermes": "#!/bin/sh\n",
            "install-stamp.json": "{}\n",
            "pm/__pycache__/runtime.cpython-312.pyc": "runtime cache\n",
            ".pytest_cache/v/cache/lastfailed": "{}\n",
        }
        for relative, contents in generated.items():
            path = self.destination / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents, encoding="utf-8")
        self.assertEqual(
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            ),
            10,
        )

    def test_verifier_rejects_stale_marker_and_tampered_exclusion_record(self) -> None:
        manifest = self._create_and_mark()
        with self.assertRaisesRegex(
            PayloadError, "predates the filtered runtime payload"
        ):
            marker = json.loads(
                (self.destination / MARKER_NAME).read_text(encoding="utf-8")
            )
            marker["schemaVersion"] = 1
            (self.destination / MARKER_NAME).write_text(
                json.dumps(marker), encoding="utf-8"
            )
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            )

        manifest["policy"]["excludedNodeManifestPaths"].remove(
            "apps/desktop/package.json"
        )
        manifest_bytes = (
            json.dumps(
                manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            + "\n"
        ).encode("utf-8")
        (self.destination / MANIFEST_NAME).write_bytes(manifest_bytes)
        marker = {
            "schemaVersion": 2,
            "version": VERSION,
            "commit": COMMIT,
            "payloadManifest": MANIFEST_NAME,
            "payloadManifestSha256": hashlib.sha256(manifest_bytes).hexdigest(),
        }
        (self.destination / MARKER_NAME).write_text(
            json.dumps(marker), encoding="utf-8"
        )
        with self.assertRaisesRegex(
            PayloadError, "differ from the current pinned source tree"
        ):
            verify_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            )

    def test_source_symlink_is_rejected_without_following_it(self) -> None:
        target = self.root / "outside.py"
        target.write_text("outside\n", encoding="utf-8")
        (self.source / "plugins/web/escape.py").symlink_to(target)
        with self.assertRaisesRegex(PayloadError, "contains a symlink"):
            create_payload(
                self.source, self.destination, version=VERSION, commit=COMMIT
            )
        self.assertEqual(list(self.destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
