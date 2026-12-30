"""Validate the byte-exact L24 package and exercise the assembled L27 source."""
import hashlib
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent
RELEASE = ROOT / "release"
HASHES = {
    "C3D_Core_1_85_1_L24.lsp": "40a6e80a171a6f3a42b6b33d3110568652ff26e3d3484c2279f30fb0183dea65",
    "C3D_Load_1_85_1_L24.lsp": "fdbd5141761035bdac9da2c55beed0d2048a3d2271992d3bc8694dc1b950ba5b",
}


def verify_release():
    for name, digest in HASHES.items():
        if hashlib.sha256((RELEASE / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Release checksum mismatch: {name}")
    data = (RELEASE / "C3D_Core_1_85_1_L24.lsp").read_bytes()
    lines = data.decode("utf-8-sig").splitlines()
    if (len(data), len(lines), lines[1], lines[-1]) != (
        2004950, 29864, ";;; C3D-PACKAGE 1.85.1-PREVIEWMOVE LOADER=24 INPUT-ABI=9",
        ";;; C3D-PACKAGE-END 1.85.1-PREVIEWMOVE LOADER=24",
    ):
        raise ValueError("Unexpected L24 package dimensions or markers")
    required = set("c:cmate c:cmove c:c3dmate c:c3dmates c:c3dmanage c:c3dmove "
                   "c:c3dresult c:c3djogstatus c3d-jb-check c3d-jb-dispatch".split())
    defined = set(re.findall(r"^\(defun\s+([^\s()]+)", "\n".join(lines).lower(), re.M))
    if required - defined:
        raise ValueError(f"Missing definitions: {sorted(required - defined)}")


if __name__ == "__main__":
    verify_release()
    sys.path.insert(0, str(ROOT / "headless"))
    suites = [unittest.defaultTestLoader.loadTestsFromName(name) for name in
              ("test_solver", "test_pose_ik", "test_closest", "test_collision_geometry",
               "test_collision", "test_package", "test_motion_demo", "test_move_prep", "test_cancel_recovery", "test_orbit",
               "test_jog_loader", "test_alert_geometry", "test_alerts", "test_alert_demo",
               "test_slider_intent", "test_arrow_loop", "test_bisect_demo", "test_boundary",
               "test_boundary_loop", "test_push_demo", "test_push_loop", "test_push_commit",
               "test_push_prep", "test_push_package",
               "test_chain_demo", "test_chain_loop", "test_chain_commit",
               "test_chain_prep", "test_chain_package", "test_chain_guards",
               "test_wedge_demo", "test_wedge_loop", "test_wedge_commit",
               "test_wedge_prep", "test_wedge_package", "test_wedge_compat",
               "test_outline_package", "test_outline_motion",
               "test_relay_demo", "test_relay_loop", "test_relay_commit",
               "test_relay_prep", "test_relay_package", "test_relay_guards",
               "test_branch_demo", "test_branch_loop", "test_branch_commit",
               "test_branch_prep", "test_branch_package", "test_branch_guards",
               "test_branch_hotfix", "test_branch_fix_package",
               "test_merge_geometry", "test_merge_demo", "test_merge_guards",
               "test_merge_loop", "test_merge_commit", "test_merge_prep", "test_merge_package",
               "test_rotary_geometry", "test_rotary_demo", "test_rotary_loop", "test_rotary_commit",
               "test_rotary_prep", "test_rotary_set", "test_rotary_package",
               "test_mixed_geometry", "test_mixed_layout", "test_mixed_demo", "test_mixed_loop",
               "test_mixed_commit", "test_mixed_prep", "test_mixed_package",
               "test_lever_geometry", "test_lever_layout", "test_lever_demo", "test_lever_loop",
               "test_lever_commit", "test_lever_prep", "test_lever_package",
               "test_cam_geometry", "test_cam_demo", "test_cam_loop", "test_cam_commit",
               "test_cam_prep", "test_cam_package",
               "test_spring_geometry", "test_spring_demo", "test_spring_loop", "test_spring_commit",
               "test_spring_prep", "test_spring_package",
               "test_profile_demo", "test_profile_loop", "test_profile_commit",
               "test_profile_prep", "test_profile_package",
               "test_profile_fix", "test_profile_fix_package",
               "test_profile_perf", "test_profile_perf_package",
               "test_profile_perf_regression", "test_perf_io",
               "test_profile_fast", "test_profile_fast_recovery", "test_profile_fast_reads",
               "test_profile_fast_regression", "test_profile_fast_package",
               "test_profile_quick", "test_profile_quick_ledger", "test_profile_quick_drawing",
               "test_profile_quick_regression", "test_profile_quick_package",
               "test_profile_steady", "test_profile_steady_drawing",
               "test_profile_steady_regression", "test_profile_steady_package",
               "test_profile_once", "test_profile_once_drawing",
               "test_profile_once_regression", "test_profile_once_package",
               "test_profile_start", "test_profile_start_drawing",
               "test_profile_start_regression", "test_profile_start_package",
               "test_profile_click", "test_profile_click_drawing",
               "test_profile_click_regression", "test_profile_click_package",
               "test_profile_cancel", "test_profile_cancel_drawing",
               "test_profile_cancel_regression", "test_profile_cancel_package",
               "test_profile_every", "test_profile_every_commit", "test_profile_every_drawing",
               "test_profile_every_profile", "test_profile_every_regression", "test_profile_every_package",
               "test_profile_first", "test_profile_first_undo", "test_profile_first_drawing",
               "test_profile_first_regression", "test_profile_first_package",
               "test_profile_report", "test_profile_report_escape", "test_profile_report_drawing",
               "test_profile_report_regression", "test_profile_report_package",
               "test_profile_match", "test_profile_match_undo", "test_profile_match_drawing",
               "test_profile_match_regression", "test_profile_match_package",
               "test_profile_typed", "test_profile_typed_undo", "test_profile_typed_drawing",
               "test_profile_typed_regression", "test_profile_typed_package",
               "test_profile_lean", "test_profile_lean_drawing", "test_profile_lean_every", "test_profile_lean_undo",
               "test_profile_lean_regression", "test_profile_lean_package",
               "test_timing")]
    if any(suite.countTestCases() == 0 for suite in suites):
        raise SystemExit("An expected algorithm test module is empty")
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(suites))
    sys.exit(0 if result.wasSuccessful() and not result.skipped else 1)
