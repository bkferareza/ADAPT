"""Generic context lifecycle regression, with synthetic authority only.

The existing bootstrap fixture enacts documented scaffold/promotion/context
stages. Later pack preparation below is explicit synthetic fixture setup, not a
production writer or a policy engine. Observable enforcement is the distributed
read-only operator preview's freshness, authority, STOP and handoff checks.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from fixtures import FRAMEWORK


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


legacy = load("context_legacy_fixture", FRAMEWORK / "EXPERIMENTS/OPERATOR_TOOLKIT/tests/test_toolkit.py")
bootstrap = load("context_bootstrap_fixture", FRAMEWORK / "VALIDATION/bootstrap_case.py")


class ContextLifecycleTests(unittest.TestCase):
    def fixture(self):
        case = legacy.ToolkitTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def later_context(self, case):
        """Seed a completed HO-0002 and a new lawful HO-0005/CP-0002 fixture.

        Scope/decision/source bindings are separately supplied by the existing
        canonical-derived fixture. This setup neither authorizes real work nor
        asserts general automatic context generation.
        """
        old_handoff = case.read(case.values["ActiveHandoff"])
        terminal = old_handoff.replace("HO-0001", "HO-0002").replace("STATUS: ACTIVE", "STATUS: CONSUMED", 1)
        case.write("06_HANDOFFS/CONSUMED/HO-0002.md", terminal)
        case.write("02_DIRECTOR_LANE/INITIAL_AUTHORIZATION_HISTORY.md",
                   "# Synthetic retained initialization evidence\nSTATUS: CONSUMED\n"
                   "Original action completed; no reuse or standing authority.\n")
        delta_ref = "10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-0002.md"
        case.write(delta_ref, "# Synthetic completion delta\nCONTEXT_DELTA_ID: CD-0002\n"
                   "Completed HO-0002; its evidence and authorization remain terminal.\n"
                   "A separately supplied later action requires fresh context.\n")
        new_handoff = old_handoff.replace("HO-0001", "HO-0005").replace("CP-0001", "CP-0002")
        case.write("06_HANDOFFS/ACTIVE/HO-0005.md", new_handoff)
        (case.instance / case.values["ActiveHandoff"]).unlink()
        case.values.update(ActiveHandoff="06_HANDOFFS/ACTIVE/HO-0005.md", LastContextDelta="CD-0002")
        case.write_state()
        old_pack = case.read("10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0001.md")
        pack = old_pack.replace("HO-0001", "HO-0005").replace("CP-0001", "CP-0002")
        pack = pack.replace("SOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\n",
                            "SOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\nREVIEWED_CONTEXT_DELTA: CD-0002\n", 1)
        def current_hash(match):
            ref = match[1]
            return "| " + ref + " | " + hashlib.sha256((case.instance / ref).read_bytes()).hexdigest() + " |"
        pack = re.sub(r"^\| ([^|]+?) \| [a-f0-9]{64} \|$", current_hash, pack, flags=re.M)
        pack += "| " + delta_ref + " | " + hashlib.sha256((case.instance / delta_ref).read_bytes()).hexdigest() + " |\n"
        case.write("10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0002.md", pack)
        return delta_ref

    def test_initial_bootstrap_and_consumed_basis_are_observable(self):
        evidence = os.environ.get("ADAPT_CONTEXT_EVIDENCE_ROOT")
        for mode in ("MODE_A_EXISTING_SOLUTION", "MODE_B_REQUIREMENTS_ONLY"):
            with self.subTest(mode=mode):
                if evidence:
                    base = Path(evidence) / mode
                    base.mkdir(parents=True, exist_ok=False)
                else:
                    temp = tempfile.TemporaryDirectory()
                    self.addCleanup(temp.cleanup)
                    base = Path(temp.name)
                bootstrap.scaffold(base, mode)
                root = base / "acceptance/ADAPT"
                basis = json.loads((base / "basis.json").read_text())
                project_before = bootstrap.snapshot(base / "project")
                self.assertFalse((root / bootstrap.PACK).exists())
                bootstrap.promote(base, root, basis)
                self.assertFalse((root / bootstrap.PACK).exists())
                # No pre-existing ordinary pack is needed by the existing
                # fixture's Context Steward self-assembly action.
                bootstrap.context(base, root, basis)
                self.assertEqual(bootstrap.ordinary(root), "PASS_ORDINARY_CONTEXT")
                state = bootstrap.state(root)
                self.assertEqual(state["LastContextDelta"], "CD-0002")
                self.assertTrue((root / bootstrap.CONSUMED).is_file())
                self.assertFalse((root / bootstrap.HO).exists())
                self.assertTrue((root / bootstrap.CD).is_file())
                self.assertEqual([state[k] for k in ("ActiveWorkcell", "ActiveHandoff", "ActiveMilestone", "ActiveCycle")], ["NONE"] * 4)
                self.assertEqual(state["CurrentAuthority"], "Context Steward")
                self.assertEqual(state["ExecutionReadiness"], "NEEDS_CONTEXT")
                self.assertEqual(bootstrap.snapshot(base / "project"), project_before)
                replay = base / "consumed-basis-refusal"
                shutil.copytree(root, replay)
                bootstrap.set_state(replay, **basis["state"])
                before = bootstrap.snapshot(replay)
                with self.assertRaisesRegex(bootstrap.Stop, "PROMOTION_HISTORY|RECORDED_ATTEMPT|ACTIVE_ARTIFACT"):
                    bootstrap.fresh(replay, basis)
                self.assertEqual(bootstrap.snapshot(replay), before)

    def test_completed_action_later_fresh_context_progresses(self):
        case = self.fixture()
        self.later_context(case)
        before = case.snapshot()
        result = case.cli("prompt", "next")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["invocation"]["handoff"], "HO-0005")
        self.assertEqual(data["invocation"]["context_pack"], "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0002.md")
        self.assertFalse(data["execution_authorized"])
        self.assertTrue(data["preview_only"])
        self.assertEqual(case.snapshot(), before)

    def test_unreviewed_latest_delta_remains_blocked(self):
        case = self.fixture()
        self.later_context(case)
        case.values["LastContextDelta"] = "CD-0003"
        case.write_state()
        case.expect_fail("CONTEXT_DELTA_UNVERIFIED", "prompt", "next")

    def test_missing_review_header_remains_blocked(self):
        case = self.fixture()
        self.later_context(case)
        ref = "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0002.md"
        case.write(ref, case.read(ref).replace("REVIEWED_CONTEXT_DELTA: CD-0002\n", ""))
        case.expect_fail("CONTEXT_DELTA_UNVERIFIED", "prompt", "next")

    def test_mismatched_delta_artifact_identity_is_rejected(self):
        case = self.fixture()
        ref = self.later_context(case)
        case.write(ref, case.read(ref).replace("CONTEXT_DELTA_ID: CD-0002", "CONTEXT_DELTA_ID: CD-0099"))
        case.expect_fail("CONTEXT_DELTA_UNVERIFIED", "prompt", "next")

    def test_resetting_delta_to_none_cannot_hide_recorded_review(self):
        case = self.fixture()
        self.later_context(case)
        case.values["LastContextDelta"] = "NONE"
        case.write_state()
        case.expect_fail("CONTEXT_DELTA_UNVERIFIED", "prompt", "next")

    def test_duplicate_delta_review_header_is_rejected(self):
        case = self.fixture()
        self.later_context(case)
        ref = "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0002.md"
        case.write(ref, case.read(ref).replace("REVIEWED_CONTEXT_DELTA: CD-0002\n",
                   "REVIEWED_CONTEXT_DELTA: CD-0002\nREVIEWED_CONTEXT_DELTA: CD-0002\n"))
        case.expect_fail("CONTEXT_DELTA_UNVERIFIED", "prompt", "next")

    def test_lane_only_freshness_check_does_not_require_workcell(self):
        case = self.fixture()
        delta = self.later_context(case)
        request = "06_HANDOFFS/ACTIVE/HO-0005.md"
        handoff = case.read(request).replace("FROM_WORKCELL: Director Lane", "FROM_WORKCELL: Context Steward").replace("TO_WORKCELL / TO_LANE: BACKEND_TEST", "TO_WORKCELL / TO_LANE: Director Lane")
        case.write(request, handoff)
        case.values.update(CurrentAuthority="Director Lane", ActiveWorkcell="NONE", ActiveHandoff="NONE",
                           ActiveMilestone="NONE", ActiveCycle="NONE", CurrentPhase="SOURCE_TRUTH_READY",
                           ExecutionReadiness="NEEDS_CONTEXT")
        case.write_state()
        source = "01_SOURCE_TRUTH/FIXTURE_REQUIREMENTS.md"
        refs = [source, "01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md", request, delta]
        pack = "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0003.md"
        case.write(pack, "# Synthetic lane-only context\nSTATUS: ACTIVE\n"
                   "SOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\nREVIEWED_CONTEXT_DELTA: CD-0002\n"
                   "WORKCELL_ID: NONE\nLANE: Director Lane\nHANDOFF_ID: HO-0005\n"
                   "\n## File Integrity\n| Path | SHA256 |\n|---|---|\n" + "".join(
                       "| " + ref + " | " + hashlib.sha256((case.instance/ref).read_bytes()).hexdigest() + " |\n" for ref in refs))
        before = case.snapshot()
        bound = legacy.toolkit.verify_context_freshness(case.instance, pack, refs)
        self.assertEqual(bound["source_truth_version"], "SOURCE_TRUTH_V0.1")
        self.assertEqual(bound["reviewed_context_delta"], "CD-0002")
        self.assertFalse(bound["execution_authorized"])
        self.assertEqual(case.snapshot(), before)

    def test_reviewed_delta_without_integrity_binding_is_rejected(self):
        case = self.fixture()
        delta = self.later_context(case)
        ref = "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-0002.md"
        case.write(ref, re.sub(r"^\| " + re.escape(delta) + r" \| .*\n", "", case.read(ref), flags=re.M))
        case.expect_fail("CONTEXT_INTEGRITY", "prompt", "next")

    def test_changed_reviewed_delta_is_stale(self):
        case = self.fixture()
        ref = self.later_context(case)
        case.write(ref, case.read(ref) + "Changed after preparation.\n")
        case.expect_fail("CONTEXT_STALE", "prompt", "next")

    def test_changed_required_source_is_stale(self):
        case = self.fixture()
        self.later_context(case)
        ref = "01_SOURCE_TRUTH/FIXTURE_REQUIREMENTS.md"
        case.write(ref, case.read(ref) + "Changed after preparation.\n")
        case.expect_fail("CONTEXT_STALE", "prompt", "next")

    def test_consumed_identity_cannot_be_copied_back_to_active(self):
        case = self.fixture()
        document = case.read(case.values["ActiveHandoff"])
        case.write("06_HANDOFFS/CONSUMED/HO-0001.md", document.replace("STATUS: ACTIVE", "STATUS: CONSUMED"))
        before = case.snapshot()
        case.expect_fail("HANDOFF_TERMINAL", "prompt", "next")
        self.assertEqual(case.snapshot(), before)

    def test_archived_identity_stays_terminal_even_with_active_status(self):
        case = self.fixture()
        case.write("06_HANDOFFS/ARCHIVE/arbitrary-name.md", case.read(case.values["ActiveHandoff"]))
        case.expect_fail("HANDOFF_TERMINAL", "prompt", "next")

    def test_duplicate_active_identity_is_rejected(self):
        case = self.fixture()
        case.write("06_HANDOFFS/ACTIVE/other-name.md", case.read(case.values["ActiveHandoff"]).replace("TO_WORKCELL / TO_LANE: BACKEND_TEST", "TO_WORKCELL / TO_LANE: Director Lane"))
        case.expect_fail("HANDOFF_DUPLICATE", "prompt", "next")

    def test_fresh_context_does_not_mint_authority(self):
        case = self.fixture()
        self.later_context(case)
        case.values["CurrentAuthority"] = "Director Lane"
        case.write_state()
        before = case.snapshot()
        case.expect_fail("AUTHORITY_CONFLICT", "prompt", "next")
        self.assertEqual(case.snapshot(), before)

    def test_legitimate_blocker_still_stops_fresh_context(self):
        case = self.fixture()
        self.later_context(case)
        case.values.update(Blocked="YES", ActiveBlockers="BLK-001", ExecutionReadiness="BLOCKED")
        case.write_state()
        before = case.snapshot()
        result = case.cli("prompt", "next")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertNotIn("invocation", data)
        self.assertTrue(any(row["status"] == "FAIL" for row in data["diagnostics"]))
        self.assertEqual(case.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
