"""Exercise capture modes and fatal-log filtering without a game disc."""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from profile_nsmbw_linux import CAPTURE_MODES, DIAGNOSTICS, filtered_log, profile
from summarize_present_trace import GUEST, PRESENT, RETRACE, summarize_observation


FATAL = (
    "[nsmbw] crash: missing_target - guest address 0x0 was called but is not translated "
    "or registered (caller LR=0x8015fba8) (guest target 0x0)\n"
)


class HardwareCaptureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.log = self.root / "nsmbw_data/NSMBWCompiled.log"
        self.log.parent.mkdir()

    def capture(self, program, mode, environment=None, exit_status=1):
        output = self.root / f"{mode}.zip"
        command = [sys.executable, "-c", program, str(self.log)]
        with patch.dict(os.environ, environment or {}, clear=True), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(profile(output, self.root, command, mode), exit_status)
        return ZipFile(output)

    def test_crash_uses_bounded_events_and_guest_fields(self):
        self.log.write_text(
            ''.join(f"[nsmbw][guest-frame] t_ns={i} scene=3\n" for i in range(31))
            + "[nsmbw][interp] read /home/somebody/private\n"
            + FATAL,
            encoding="utf-8",
        )
        lines, _, crash = filtered_log(self.log)
        self.assertEqual(len(lines), 31)
        self.assertEqual(crash["last_observed_scene"], 3)
        self.assertEqual(crash["guest_target"], "0x0")
        self.assertEqual(crash["guest_caller_lr"], "0x8015fba8")
        self.assertEqual(crash["recent_events"], lines[-24:])

    def test_handled_fatal_creates_capture_and_preserves_exit_status(self):
        program = f"from pathlib import Path; import sys; Path(sys.argv[1]).write_text({FATAL!r}); sys.exit(1)"
        with self.capture(program, "crash") as archive:
            metadata = json.loads(archive.read("hardware-and-settings.json"))
            self.assertCountEqual(metadata["metrics_enabled"], CAPTURE_MODES["crash"])
            self.assertEqual(metadata["game_exit_status"], 1)
            crash = json.loads(archive.read("crash-report.json"))
            self.assertEqual(crash["reason"], "missing_target")
            self.assertEqual(crash["guest_caller_lr"], "0x8015fba8")

    def test_stale_crash_is_excluded_from_light_capture(self):
        self.log.write_text(FATAL, encoding="utf-8")
        with self.capture("raise SystemExit(1)", "light") as archive:
            metadata = json.loads(archive.read("hardware-and-settings.json"))
            self.assertEqual(metadata["metrics_enabled"], ["NSMBW_LOG_INTERP"])
            self.assertEqual(json.loads(archive.read("crash-report.json")), {"game_exit_status": 1})
            self.assertEqual(json.loads(archive.read("timing-summary.json")), {"present_timing_collected": False})

    def test_each_mode_replaces_inherited_diagnostics_and_keeps_experiment(self):
        environment = {**dict.fromkeys(DIAGNOSTICS, "exported"), "NSMBW_FRAME_WAIT_TIMING": "1"}
        for mode, enabled in CAPTURE_MODES.items():
            with self.subTest(mode=mode):
                program = (f"import os; assert {{k for k in {DIAGNOSTICS!r} if k in os.environ}} == {set(enabled)!r}; "
                           "assert os.environ['NSMBW_FRAME_WAIT_TIMING'] == '1'; raise SystemExit(37)")
                with self.capture(program, mode, environment, exit_status=37) as archive:
                    metadata = json.loads(archive.read("hardware-and-settings.json"))
                    self.assertCountEqual(metadata["metrics_enabled"], enabled)
                    self.assertTrue(metadata["frame_wait_timing_requested"])

    def test_bounded_observation_accounts_for_stall_before_first_present(self):
        phase_times = {f"{phase}_ns": 1 for phase in ("acquire", "encode", "finish", "submit", "present", "total", "late")}
        timings = {
            PRESENT: [
                {"t_ns": 3_000_000_000, "interval_ns": 3_000_000_000, "duplicate": 0, **phase_times},
                {"t_ns": 3_500_000_000, "interval_ns": 500_000_000, "duplicate": 1, **phase_times},
            ],
            GUEST: [{"t_ns": 2_250_000_000, "scene": 3}, {"t_ns": 4_000_000_000, "scene": 3}],
            RETRACE: [],
        }
        result = summarize_observation(timings, 1_000_000_000, 5_000_000_000)
        self.assertEqual(result["presents"], 1)
        self.assertEqual(result["interval"]["max_ms"], 500)
        self.assertEqual(result["observation"]["fps"], 0.5)
        self.assertEqual(result["observation"]["effective_fps"], 0.25)
        self.assertEqual(result["observation"]["guest_updates_per_second"], 0.5)
        self.assertEqual(result["observation"]["leading_present_gap_ms"], 2000)
        self.assertEqual(result["observation"]["trailing_present_gap_ms"], 1500)

    def test_bounded_observation_can_report_no_presents(self):
        timings = {PRESENT: [], GUEST: [{"t_ns": 2_250_000_000, "scene": 3}], RETRACE: []}
        result = summarize_observation(timings, 1_000_000_000, 5_000_000_000)
        self.assertEqual(result["presents"], 0)
        self.assertEqual(result["observation"]["fps"], 0)
        self.assertEqual(result["observation"]["guest_updates_per_second"], 0.25)


if __name__ == "__main__":
    unittest.main()
