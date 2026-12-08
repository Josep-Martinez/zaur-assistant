from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import capture_dev_evidence as capture


class RedactionTests(unittest.TestCase):
    def test_redacts_common_secrets(self) -> None:
        text = (
            "api_key=abc123 Authorization: Bearer abc.xyz "
            "--password dontprint https://alice:pw@example.test/a"
        )
        redacted = capture.redact_text(text)
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("abc.xyz", redacted)
        self.assertNotIn("dontprint", redacted)
        self.assertNotIn("alice:pw", redacted)

    def test_redacts_private_key_block(self) -> None:
        begin = "-----BEGIN " + "PRIVATE KEY-----"
        end = "-----END " + "PRIVATE KEY-----"
        value = f"{begin}\nsecretmaterial\n{end}"
        self.assertNotIn("secretmaterial", capture.redact_text(value))


class CaptureTests(unittest.TestCase):
    def test_captures_metadata_redacted_output_and_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            evidence_root = Path(temp_dir) / "evidence"
            with mock.patch.object(capture, "EVIDENCE_ROOT", evidence_root):
                run_dir, exit_code = capture.capture(
                    name="unit test",
                    command=[
                        "python3",
                        "-c",
                        "import os,pathlib,sys; pathlib.Path(os.environ['HOME'],'ephemeral').write_text('fixture'); print('token=secret-value'); print('bad', file=sys.stderr); sys.exit(7)",
                    ],
                    timeout_seconds=5,
                    max_output_bytes=4096,
                    artifacts=[],
                )
            self.assertEqual(exit_code, 7)
            meta = json.loads((run_dir / "evidence.json").read_text())
            self.assertEqual(meta["exit_code"], 7)
            self.assertEqual(
                meta["branch"], capture.run_git("branch", "--show-current")
            )
            self.assertEqual(
                meta["head_tree"], capture.run_git("rev-parse", "HEAD^{tree}")
            )
            self.assertIn("[REDACTED]", (run_dir / "stdout.txt").read_text())
            self.assertNotIn("secret-value", (run_dir / "stdout.txt").read_text())
            self.assertIn("bad", (run_dir / "stderr.txt").read_text())
            self.assertTrue((run_dir / "stdout.txt").is_file())
            self.assertTrue((run_dir / "stderr.txt").is_file())
            self.assertTrue((run_dir / "evidence.json").is_file())
            self.assertFalse((run_dir / "home").exists())
            self.assertFalse((run_dir / "tmp").exists())
            self.assertEqual(
                meta["synthetic_directory_cleanup"],
                {"home": "removed", "tmp": "removed"},
            )

    def test_command_launch_error_cleans_only_home_and_tmp_and_keeps_evidence(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(
                capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
            ):
                run_dir, exit_code = capture.capture(
                    name="launch-error",
                    command=[str(Path(temp_dir) / "does-not-exist")],
                    timeout_seconds=5,
                    max_output_bytes=4096,
                    artifacts=[],
                )
            meta = json.loads((run_dir / "evidence.json").read_text())
            self.assertEqual(exit_code, 127)
            self.assertIn("FileNotFoundError", meta["launch_error"])
            self.assertTrue((run_dir / "stdout.txt").is_file())
            self.assertTrue((run_dir / "stderr.txt").is_file())
            self.assertTrue((run_dir / "evidence.json").is_file())
            self.assertFalse((run_dir / "home").exists())
            self.assertFalse((run_dir / "tmp").exists())
            self.assertTrue(run_dir.is_dir())

    def test_interruption_terminates_and_reaps_only_captured_process_group(
        self,
    ) -> None:
        for interruption_type in (KeyboardInterrupt, SystemExit):
            with self.subTest(interruption=interruption_type.__name__):
                real_popen = capture.subprocess.Popen
                real_wait = real_popen.wait
                processes = []
                interrupted = False

                def popen_factory(*args, **kwargs):
                    process = real_popen(*args, **kwargs)
                    processes.append(process)
                    return process

                def interrupt_first_wait(process, *args, **kwargs):
                    nonlocal interrupted
                    if processes and process is processes[0] and not interrupted:
                        interrupted = True
                        raise interruption_type
                    return real_wait(process, *args, **kwargs)

                with tempfile.TemporaryDirectory() as temp_dir:
                    with (
                        mock.patch.object(
                            capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
                        ),
                        mock.patch.object(
                            capture.subprocess, "Popen", side_effect=popen_factory
                        ),
                        mock.patch.object(real_popen, "wait", new=interrupt_first_wait),
                    ):
                        with self.assertRaises(interruption_type):
                            capture.capture(
                                name="interrupted",
                                command=[
                                    "python3",
                                    "-c",
                                    "import time; time.sleep(30)",
                                ],
                                timeout_seconds=30,
                                max_output_bytes=4096,
                                artifacts=[],
                            )
                    self.assertTrue(interrupted)
                    self.assertEqual(len(processes), 1)
                    self.assertIsNotNone(processes[0].poll())

    def test_refuses_to_write_results_if_command_replaces_run_dir_with_symlink(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            evidence_root = base / "evidence"
            outside = base / "outside"
            outside.mkdir()
            payload = (
                "import os,pathlib,shutil; "
                "run=pathlib.Path(os.environ['HOME']).parent; "
                "shutil.rmtree(run); run.symlink_to(pathlib.Path(%r), target_is_directory=True)"
                % str(outside)
            )
            with mock.patch.object(capture, "EVIDENCE_ROOT", evidence_root):
                with self.assertRaises(OSError):
                    capture.capture(
                        name="run-dir-symlink",
                        command=["python3", "-c", payload],
                        timeout_seconds=5,
                        max_output_bytes=4096,
                        artifacts=[],
                    )
            self.assertEqual(list(outside.iterdir()), [])
            run_dirs = list(evidence_root.iterdir())
            self.assertEqual(len(run_dirs), 1)
            self.assertTrue(run_dirs[0].is_symlink())
            run_dirs[0].unlink()

    def test_moved_evidence_root_replaced_by_symlink_is_not_cleaned_or_written(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            evidence_root = base / "evidence"
            moved_evidence = base / "moved-evidence"
            script = (
                "import os,pathlib; "
                "run=pathlib.Path(os.environ['HOME']).parent; "
                "(pathlib.Path(os.environ['HOME'])/'sentinel').write_text('keep'); "
                "evidence=run.parent; moved=pathlib.Path(%r); "
                "evidence.rename(moved); (moved/'outside-marker').write_text('leave intact'); "
                "evidence.symlink_to(moved, target_is_directory=True)"
                % str(moved_evidence)
            )
            with mock.patch.object(capture, "EVIDENCE_ROOT", evidence_root):
                with self.assertRaises(OSError):
                    capture.capture(
                        name="move-evidence-root",
                        command=["python3", "-c", script],
                        timeout_seconds=5,
                        max_output_bytes=4096,
                        artifacts=[],
                    )
            self.assertTrue(evidence_root.is_symlink())
            self.assertEqual(
                (moved_evidence / "outside-marker").read_text(), "leave intact"
            )
            moved_runs = [path for path in moved_evidence.iterdir() if path.is_dir()]
            self.assertEqual(len(moved_runs), 1)
            run_dir = moved_runs[0]
            self.assertEqual((run_dir / "home" / "sentinel").read_text(), "keep")
            self.assertTrue((run_dir / "tmp").is_dir())
            self.assertFalse((run_dir / "stdout.txt").exists())
            self.assertFalse((run_dir / "stderr.txt").exists())
            self.assertFalse((run_dir / "evidence.json").exists())

    def test_output_and_metadata_symlinks_never_modify_external_targets(self) -> None:
        for filename in ("stdout.txt", "stderr.txt", "evidence.json"):
            with (
                self.subTest(filename=filename),
                tempfile.TemporaryDirectory() as temp_dir,
            ):
                base = Path(temp_dir)
                evidence_root = base / "evidence"
                external_target = base / "external.txt"
                external_target.write_text("keep this exact content", encoding="utf-8")
                script = (
                    "import os,pathlib; "
                    "run=pathlib.Path(os.environ['HOME']).parent; "
                    "(run / %r).symlink_to(pathlib.Path(%r)); "
                    "print('synthetic stdout'); print('synthetic stderr', file=__import__('sys').stderr)"
                    % (filename, str(external_target))
                )
                with mock.patch.object(capture, "EVIDENCE_ROOT", evidence_root):
                    with self.assertRaises(OSError):
                        capture.capture(
                            name=f"symlink-{filename}",
                            command=["python3", "-c", script],
                            timeout_seconds=5,
                            max_output_bytes=4096,
                            artifacts=[],
                        )
                self.assertEqual(
                    external_target.read_text(encoding="utf-8"),
                    "keep this exact content",
                )
                run_dirs = list(evidence_root.iterdir())
                self.assertEqual(len(run_dirs), 1)
                self.assertTrue((run_dirs[0] / filename).is_symlink())

    def test_cleanup_failure_is_recorded_and_does_not_remove_other_run_evidence(
        self,
    ) -> None:
        real_remove = capture._remove_synthetic_dir

        def fail_home_only(run_dir_fd: int, child_name: str) -> None:
            if child_name == "home":
                raise PermissionError("synthetic cleanup blocked")
            real_remove(run_dir_fd, child_name)

        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                mock.patch.object(
                    capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
                ),
                mock.patch.object(
                    capture, "_remove_synthetic_dir", side_effect=fail_home_only
                ),
            ):
                run_dir, exit_code = capture.capture(
                    name="cleanup-failure",
                    command=[
                        "python3",
                        "-c",
                        "import os,pathlib; pathlib.Path(os.environ['HOME'],'fixture').write_text('synthetic')",
                    ],
                    timeout_seconds=5,
                    max_output_bytes=4096,
                    artifacts=[],
                )
            meta = json.loads((run_dir / "evidence.json").read_text())
            self.assertEqual(exit_code, 126)
            self.assertEqual(meta["process_exit_code"], 0)
            self.assertEqual(meta["exit_code"], 126)
            self.assertTrue(meta["cleanup_failed"])
            self.assertEqual(
                meta["synthetic_directory_cleanup"]["home"], "failed (PermissionError)"
            )
            self.assertEqual(meta["synthetic_directory_cleanup"]["tmp"], "removed")
            self.assertEqual((run_dir / "home" / "fixture").read_text(), "synthetic")
            self.assertFalse((run_dir / "tmp").exists())
            self.assertTrue((run_dir / "stdout.txt").is_file())
            self.assertTrue((run_dir / "stderr.txt").is_file())
            self.assertTrue((run_dir / "evidence.json").is_file())

    def test_tool_version_output_is_bounded_and_command_is_terminated(self) -> None:
        versions = capture._tool_versions(
            ["noisy=python3 -c 'print(\"v\" * 1000000, flush=True)'"]
        )
        version = versions["noisy"]
        self.assertLessEqual(len(version), 1020)
        self.assertIn("output limited", version)

    def test_timeout_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(
                capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
            ):
                run_dir, exit_code = capture.capture(
                    name="timeout",
                    command=["python3", "-c", "import time; time.sleep(2)"],
                    timeout_seconds=1,
                    max_output_bytes=4096,
                    artifacts=[],
                )
            self.assertEqual(exit_code, 124)
            self.assertTrue(
                json.loads((run_dir / "evidence.json").read_text())["timed_out"]
            )

    def test_timeout_with_continuous_output_does_not_race_pipe_readers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(
                capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
            ):
                run_dir, exit_code = capture.capture(
                    name="timeout-output",
                    command=[
                        "python3",
                        "-c",
                        "import time; exec(\"while True:\\n print('x' * 128, flush=True)\\n time.sleep(.02)\")",
                    ],
                    timeout_seconds=1,
                    max_output_bytes=1_000_000,
                    artifacts=[],
                )
            meta = json.loads((run_dir / "evidence.json").read_text())
            self.assertEqual(exit_code, 124)
            self.assertTrue(meta["timed_out"])
            self.assertGreater(meta["outputs"]["stdout"]["total_bytes"], 0)
            self.assertLessEqual(meta["outputs"]["stdout"]["stored_bytes"], 1_000_000)

    def test_rejects_symlinked_zaur_parent_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            outside = base / "outside"
            outside.mkdir()
            fake_root = base / "repo"
            fake_root.mkdir()
            (fake_root / ".zaur").symlink_to(outside, target_is_directory=True)
            with (
                mock.patch.object(capture, "ROOT", fake_root),
                mock.patch.object(capture, "ZAUR_STATE_ROOT", fake_root / ".zaur"),
                mock.patch.object(
                    capture, "EVIDENCE_ROOT", fake_root / ".zaur" / "dev-evidence"
                ),
            ):
                with self.assertRaisesRegex(ValueError, "must not be a symlink"):
                    capture.capture(
                        name="symlink-parent",
                        command=["python3", "-c", "print('never run')"],
                        timeout_seconds=5,
                        max_output_bytes=4096,
                        artifacts=[],
                    )
            self.assertEqual(list(outside.iterdir()), [])

    def test_output_limit_terminates_command_and_bounds_saved_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(
                capture, "EVIDENCE_ROOT", Path(temp_dir) / "evidence"
            ):
                run_dir, exit_code = capture.capture(
                    name="output-limit",
                    command=["python3", "-c", "print('x' * 200000)"],
                    timeout_seconds=5,
                    max_output_bytes=1024,
                    artifacts=[],
                )
            meta = json.loads((run_dir / "evidence.json").read_text())
            self.assertEqual(exit_code, 125)
            self.assertTrue(meta["output_limit_exceeded"])
            self.assertLessEqual(
                meta["outputs"]["stdout"]["captured_bytes_before_redaction"], 1024
            )
            self.assertTrue(meta["outputs"]["stdout"]["truncated"])

    def test_artifacts_must_be_inside_repository(self) -> None:
        outside = str(Path(capture.ROOT).parent / "outside-artifact")
        with self.assertRaises(ValueError):
            capture._safe_artifact(outside)


if __name__ == "__main__":
    unittest.main()
