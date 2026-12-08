"""Synthetic declared gap intake and premature-publication recovery cases."""
import copy
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from fixtures import FRAMEWORK
import test_guarded_promotion as promotion_cases

sys.path.insert(0, str(FRAMEWORK / "TOOLS"))
from supporting_modules import guarded_operations as tx
from supporting_modules import intake_transition as intake
from supporting_modules import operation_guard as guard
from supporting_modules import source_promotion as source


class IntakeIntegrityTests(unittest.TestCase):
    def setUp(self):
        # Reuse the source fixture builder, not its test cases or assertions.
        self.fixture = promotion_cases.PromotionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.fixture.execute()
        (self.root / tx.CP).write_bytes(source.update_control_plane(self.root, {"CurrentAuthority": "Director Lane"}))
        (self.root / intake.GAP_TABLE[0]).write_bytes((FRAMEWORK / "CANONICAL_STARTERS" / intake.GAP_TABLE[0]).read_bytes())
        context = self.root / "10_CONTEXT_ECONOMY/CONTEXT_PACKS/CP-950.md"
        context.parent.mkdir()
        references = ["01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md", "01_SOURCE_TRUTH/SOURCE_TRUTH_V0.1/source.md",
                      "10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-901.md"]
        context.write_text("SOURCE_TRUTH_VERSION: SOURCE_TRUTH_V0.1\nREVIEWED_CONTEXT_DELTA: CD-901\n"
                           "\n## File Integrity\n\n| Path | SHA256 |\n|---|---|\n" +
                           "".join(f"| {ref} | {tx.observed(self.root, ref)} |\n" for ref in references), encoding="utf-8")
        self.request = {
            "schemaVersion": 1, "operationId": "OP-INTAKE-950", "timestamp": "2026-12-08T16:00:00+08:00",
            "approvalReference": "SYNTHETIC_DIRECTOR_SCOPED_INTAKE", "sourceVersion": "SOURCE_TRUTH_V0.1",
            "sourceSha256": tx.observed(self.root, references[1]), "contextRef": context.relative_to(self.root).as_posix(),
            "intake": {"id": "INT-950", "source": "SYNTHETIC OWNER", "summary": "Route three synthetic unresolved gaps"},
            "decision": {"id": "DEC-950", "summary": "Classify and route synthetic gaps", "rationale": "Explicit synthetic scope"},
            "evidence": {"id": "ER-950", "summary": "Synthetic intake classification and declared obligations"},
            "delta": {"id": "CD-950", "summary": "Record unresolved synthetic gap routing"},
            "gaps": [{"id": f"GAP-T14-{number}", "type": 14, "severity": "HIGH", "title": f"Synthetic gap {number}",
                      "description": f"Unresolved synthetic framework contract {number}", "blockingItem": f"SYNTHETIC-ARTIFACT-{number}",
                      "routedTo": "Framework Maintainer"} for number in [950, 951, 952]],
            "handoffs": [{"id": "HO-950", "toLane": "Context Steward", "summary": "Prepare fresh context for intake review"},
                         {"id": "HO-951", "toLane": "Framework Maintainer", "summary": "Review synthetic framework gap escalation"}],
            "nextExpectedAction": "Prepare fresh context for intake review"}

    def prepare(self):
        plan = intake.plan_transition(self.root, self.request)
        approval = self.fixture.approval(plan)
        approval.update(gate="DIRECTOR_SCOPE", approvalReference=self.request["approvalReference"])
        return plan, approval, tx.prepare(self.root, plan, approval)

    def recovery(self, prepared, reference="SYNTHETIC_INTAKE_RECOVERY"):
        return self.fixture.recovery(prepared, reference=reference)

    def inventory(self):
        return {path.relative_to(self.root).as_posix(): (tx.digest(path.read_bytes()), path.stat().st_mtime_ns)
                for path in self.root.rglob("*") if path.is_file() and guard.META_DIR not in path.parts}

    def partial(self):
        plan, approval, prepared = self.prepare()
        completed = [source.TABLES["decisions"][0], source.TABLES["intake"][0],
                     "02_DIRECTOR_LANE/EVIDENCE/ER-950.md", "10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-950.md",
                     "06_HANDOFFS/ACTIVE/HO-950.md", tx.CP]
        # Prepared obligations exist, but an interrupted synthetic writer has
        # advanced CP before the gap rows and second handoff were persisted.
        for ref in completed:
            target = self.root / ref
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(plan["afterimages"][ref])
        return plan, approval, prepared, completed

    def test_complete_transition_preserves_prior_rows_and_unrelated_state(self):
        before = self.inventory()
        prior_decisions = source.rows(self.root, "decisions")
        prior_intakes = source.rows(self.root, "intake")
        plan, approval, prepared = self.prepare()
        self.assertEqual(len(plan["payload"]["requiredPaths"]), 8)
        self.assertEqual(plan["payload"]["writes"][-1]["path"], tx.CP)
        self.assertEqual(tx.commit(self.root, prepared["operationId"], prepared["manifestSha256"], approval)["status"], "COMMITTED")
        self.assertEqual(source.rows(self.root, "decisions")[:-1], prior_decisions)
        self.assertEqual(source.rows(self.root, "intake")[:-1], prior_intakes)
        self.assertEqual([row["GAP-ID"] for row in source.rows(self.root, "gaps", intake.GAP_TABLE)],
                         ["GAP-T14-950", "GAP-T14-951", "GAP-T14-952"])
        state = source.op.reader.read_state(self.root)
        self.assertEqual(state["LastContextDelta"], "CD-950")
        self.assertEqual(state["ExecutionReadiness"], "NEEDS_CONTEXT")
        self.assertEqual(state["LastConsolidatedAt"], "UNCHANGED_LITERAL_2026-12-08")
        after = self.inventory()
        for ref, value in before.items():
            if ref not in plan["afterimages"]:
                self.assertEqual(after[ref], value)

    def test_separate_cli_previews_without_authority_then_executes_exact_intake_scope(self):
        request_file = self.fixture.base / "intake-request.json"
        request_file.write_bytes(tx.encoded(self.request))
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        environment.pop("PYTHONPATH", None)
        command = [sys.executable, "-B", str(FRAMEWORK / "TOOLS/governed_write.py")]
        common = ["--kind", "INTAKE_TRANSITION", "--instance", str(self.root), "--request", str(request_file), "--json"]
        before = self.inventory()
        preview = subprocess.run(command + ["preview"] + common, capture_output=True, text=True, env=environment, timeout=30)
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        observed = json.loads(preview.stdout)
        self.assertEqual(observed["status"], "PREVIEW_ONLY")
        self.assertFalse(observed["executionAuthorized"])
        self.assertEqual(self.inventory(), before)
        plan = intake.plan_transition(self.root, self.request)
        self.assertEqual(observed["planSha256"], plan["planSha256"])
        approval = self.fixture.approval(plan)
        approval.update(gate="DIRECTOR_SCOPE", approvalReference=self.request["approvalReference"])
        approval_file = self.fixture.base / "intake-approval.json"
        approval_file.write_bytes(tx.encoded(approval))
        executed = subprocess.run(command + ["execute"] + common + ["--approval", str(approval_file)],
                                  capture_output=True, text=True, env=environment, timeout=30)
        self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
        self.assertEqual(json.loads(executed.stdout)["status"], "COMMITTED")
        self.assertEqual(len(source.rows(self.root, "gaps", intake.GAP_TABLE)), 3)

    def test_premature_cp_missing_three_gaps_and_second_handoff_is_not_consumable(self):
        plan, approval, prepared, completed = self.partial()
        status = tx.inspect(self.root, prepared["operationId"], prepared["manifestSha256"])
        self.assertEqual(status["classification"], "PARTIAL")
        self.assertEqual(set(status["missingPaths"]), {intake.GAP_TABLE[0], "06_HANDOFFS/ACTIVE/HO-951.md"})
        self.assertEqual(len(source.rows(self.root, "gaps", intake.GAP_TABLE)), 0)
        self.assertEqual(source.op.reader.parse_state((self.root / tx.CP).read_text("utf-8"))["LastContextDelta"], "CD-950")
        for action in [source.op.reader.read_state, source.op.state, source.op.doctor, source.op.prompt_next]:
            with self.assertRaises(ValueError):
                action(self.root)
        with self.assertRaises(ValueError):
            tx.commit(self.root, prepared["operationId"], prepared["manifestSha256"], approval)

    def test_reconcile_exact_missing_records_preserves_completed_bytes_mtimes_and_is_idempotent(self):
        plan, approval, prepared, completed = self.partial()
        before = self.inventory()
        authority = self.recovery(prepared)
        with patch.object(tx, "_replace", wraps=tx._replace) as replacement:
            self.assertEqual(tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], authority)["status"], "COMMITTED")
        canonical = [call.args[2] for call in replacement.call_args_list if call.args[2] != guard.HEAD_PATH]
        self.assertEqual(set(canonical), {intake.GAP_TABLE[0], "06_HANDOFFS/ACTIVE/HO-951.md"})
        after = self.inventory()
        for ref, value in before.items():
            if ref in completed or ref not in plan["afterimages"]:
                self.assertEqual(after[ref], value)
        self.assertEqual(len(source.rows(self.root, "gaps", intake.GAP_TABLE)), 3)
        with patch.object(tx, "_replace", wraps=tx._replace) as replacement:
            result = tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], authority)
        self.assertEqual(result["status"], "ALREADY_COMMITTED")
        self.assertEqual(result["canonicalWrites"], 0)
        replacement.assert_not_called()
        self.assertEqual(self.inventory(), after)

    def test_conflicting_repairs_and_new_operations_are_refused_without_mutation(self):
        plan, approval, prepared, completed = self.partial()
        observed_instruction = self.recovery(prepared)
        (self.root / "06_HANDOFFS/ACTIVE/HO-951.md").write_bytes(b"CONFLICTING INDEPENDENT CONTENT")
        before = self.inventory()
        self.assertEqual(tx.inspect(self.root, prepared["operationId"], prepared["manifestSha256"])["classification"], "CONFLICT")
        with self.assertRaises(ValueError):
            tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], observed_instruction)
        with self.assertRaises(ValueError):
            intake.plan_transition(self.root, self.request)
        self.assertEqual(before, self.inventory())

    def test_recovery_instruction_is_exact_and_consumed_on_interruption(self):
        plan, approval, prepared, completed = self.partial()
        authority = self.recovery(prepared)
        for key, value in [("root", str(self.root.parent)), ("role", "Context Steward"), ("manifestSha256", "0" * 64),
                           ("observedSha256", "0" * 64), ("approvalReference", "NONE")]:
            altered = dict(authority, **{key: value})
            with self.assertRaises(ValueError):
                tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], altered)
        with patch.object(tx, "_checkpoint", side_effect=lambda event, ref=None: (_ for _ in ()).throw(RuntimeError("INTERRUPTED")) if event == "after_write" else None):
            with self.assertRaises(RuntimeError):
                tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], authority)
        with self.assertRaises(ValueError):
            tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], authority)
        fresh = self.recovery(prepared, "SYNTHETIC_RECOVERY_AFTER_INTERRUPTION")
        self.assertEqual(tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], fresh)["status"], "COMMITTED")

    def test_missing_obligations_duplicates_unsupported_scope_and_terminal_reactivation_refuse(self):
        cases = []
        for key in ["gaps", "handoffs"]:
            changed = copy.deepcopy(self.request); changed[key] = []; cases.append(changed)
        changed = copy.deepcopy(self.request); changed["gaps"].append(copy.deepcopy(changed["gaps"][0])); cases.append(changed)
        changed = copy.deepcopy(self.request); changed["handoffs"][1]["id"] = "HO-950"; cases.append(changed)
        changed = copy.deepcopy(self.request); changed["gaps"][0]["routedTo"] = "Director Lane"; cases.append(changed)
        changed = copy.deepcopy(self.request); changed["sourceSha256"] = "0" * 64; cases.append(changed)
        changed = copy.deepcopy(self.request); changed["evidence"]["id"] = "../../OUTSIDE"; cases.append(changed)
        changed = copy.deepcopy(self.request); changed["extra"] = "UNSUPPORTED"; cases.append(changed)
        before = self.inventory()
        for request in cases:
            with self.assertRaises(ValueError):
                intake.plan_transition(self.root, request)
            self.assertEqual(before, self.inventory())
        (self.root / "06_HANDOFFS/CONSUMED/renamed-terminal.md").write_text("HANDOFF_ID: HO-951\nSTATUS: CONSUMED\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            intake.plan_transition(self.root, self.request)

    def test_context_preparation_alone_and_changed_execution_inputs_refuse(self):
        plan = intake.plan_transition(self.root, self.request)
        with self.assertRaises(ValueError):
            tx.prepare(self.root, plan, self.fixture.approval(plan))  # Gate1 cannot authorize intake.
        plan, approval, prepared = self.prepare()
        (self.root / self.request["contextRef"]).write_text("CHANGED CONTEXT AFTER PREPARATION", encoding="utf-8")
        before = self.inventory()
        with self.assertRaises(ValueError):
            tx.commit(self.root, prepared["operationId"], prepared["manifestSha256"], approval)
        with self.assertRaises(ValueError):
            tx.recover(self.root, prepared["operationId"], prepared["manifestSha256"], self.recovery(prepared))
        self.assertEqual(before, self.inventory())

    def test_contradictory_stop_values_and_invalid_enums_refuse_before_owner(self):
        original = (self.root / tx.CP).read_bytes()
        for changes in [{'ActiveBlockers': 'BLK-999'}, {'ExecutionReadiness': 'BLOCKED'}, {'CurrentPhase': 'BLOCKED'},
                        {'Blocked': 'YES'}, {'ExecutionReadiness': 'READY'}, {'RoutingMode': 'UNRECOGNIZED'},
                        {'ProjectName': '{{UNRESOLVED}}'}]:
            (self.root / tx.CP).write_bytes(source.update_control_plane(self.root, changes))
            before = self.inventory()
            with self.assertRaises(ValueError):
                intake.plan_transition(self.root, self.request)
            self.assertEqual(before, self.inventory())
            self.assertFalse((self.root / guard.OWNER_PATH).exists())
            (self.root / tx.CP).write_bytes(original)

    def test_existing_unrelated_gap_rows_are_preserved_and_current_cp_must_match(self):
        prior = {"GAP-ID": "GAP-T11-949", "Type": "GAP-T11 Context Gap", "Severity": "LOW", "Title": "Existing gap",
                 "Description": "Synthetic unrelated gap", "Raised By": "Director Lane", "Raised Date": "2026-12-07",
                 "Blocking Item": "OLD-ARTIFACT", "Routed To": "Context Steward", "Routed Date": "2026-12-07",
                 "Status": "OPEN", "Resolution": "NONE", "Resolved Date": "NONE"}
        (self.root / intake.GAP_TABLE[0]).write_bytes(source.append_rows(self.root, "gaps", [prior], intake.GAP_TABLE))
        with self.assertRaises(ValueError):
            intake.plan_transition(self.root, self.request)
        (self.root / tx.CP).write_bytes(source.update_control_plane(self.root, {"ActiveGaps": "GAP-T11-949"}))
        plan, approval, prepared = self.prepare()
        tx.commit(self.root, prepared["operationId"], prepared["manifestSha256"], approval)
        self.assertEqual(source.rows(self.root, "gaps", intake.GAP_TABLE)[0], prior)
        self.assertEqual(source.op.reader.read_state(self.root)["ActiveGaps"], "GAP-T11-949, GAP-T14-950, GAP-T14-951, GAP-T14-952")


if __name__ == "__main__":
    unittest.main()
