"""The opt-in local install records authorization and defers qualification without weakening qualify."""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOL = Path(__file__).resolve().parents[1] / "30_SCRIPTS" / "jarvis_release.py"
spec = importlib.util.spec_from_file_location("jarvis_release", TOOL)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ExpeditedLocalStage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "core.autocrlf", "false"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Local Test"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "local@example.invalid"], check=True)
        (self.repo / "tracked.txt").write_text("committed\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "tracked.txt"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "fixture"], check=True)
        self.commit = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        self.root = Path(self.tmp.name) / "deploy"
        (self.root / "releases").mkdir(parents=True)
        preconditions = mock.patch.object(release, "local_release_preconditions", return_value={
            "current": "v1.2.2", "rollback_commit": self.commit, "database_schema": 40, "database_integrity": "ok"})
        preconditions.start()
        self.addCleanup(preconditions.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_stage_records_class_and_deferred_evidence_for_rapid(self):
        authorization = "CJ authorized local install; suite and audit deferred."
        with mock.patch.object(release, "local_impact_paths", return_value=["20_SRC/jarvis_gui/static/panel.js"]), \
             mock.patch.object(release, "stage", return_value="staged") as stage:
            plan_id = release.classify_local(str(self.repo), str(self.root), "Rapid", "isolated panel display",
                                             focused_tests=["test_panel.py"], identity="v1.2.3")["plan_id"]
            result = release.stage_local(str(self.repo), "v1.2.3", str(self.root), self.commit, authorization,
                                         "Rapid", "isolated panel display", ["test_panel.py"], plan_id=plan_id)
        self.assertEqual(result, "staged")
        facts = stage.call_args.kwargs["facts"]
        self.assertEqual(facts["authorization"], authorization)
        self.assertEqual(facts["install_mode"], "ExpeditedLocalInstall")
        self.assertFalse(facts["qualified"])
        self.assertEqual(facts["release_class"], "Rapid")
        self.assertEqual(facts["release_class_justification"], "isolated panel display")
        self.assertEqual(facts["focused_tests"], ["test_panel.py"])
        self.assertEqual(facts["full_suite"], "DEFERRED_BY_RELEASE_CLASS")
        self.assertEqual(facts["final_audit"], "DEFERRED_BY_RELEASE_CLASS")
        self.assertEqual(facts["signature"], "NOT_CLAIMED")
        self.assertEqual(facts["oauth_consent"], "NOT_COMPLETED")

    def test_stage_refuses_full_class_and_unqualified_missing_class_defaults_full(self):
        with mock.patch.object(release, "local_impact_paths", return_value=["20_SRC/jarvis_engine/db.py"]):
            plan_id = release.classify_local(str(self.repo), str(self.root), "Standard", "small change",
                                             focused_tests=["test_db.py", "test_schema.py"], identity="v1.2.3")["plan_id"]
            with self.assertRaisesRegex(release.Refused, "Full release class"):
                release.stage_local(str(self.repo), "v1.2.3", str(self.root), self.commit, "CJ authorized",
                                    "Standard", "small change", ["test_db.py", "test_schema.py"], plan_id=plan_id)

    def test_d93_scoped_full_deferral_is_exact_and_records_pending_suite(self):
        with mock.patch.object(release, "local_release_preconditions", return_value={
                "current": "v1.1.17", "rollback_commit": self.commit, "database_schema": 40,
                "database_integrity": "ok"}), \
             mock.patch.object(release, "local_impact_paths", return_value=["20_SRC/jarvis_engine/db.py"]), \
             mock.patch.object(release, "stage", return_value="staged") as stage:
            tests=["test_db.py","test_schema.py"]
            plan=release.classify_local(str(self.repo),str(self.root),"Full","D93 exact candidate",
                focused_tests=tests,identity="v1.1.18")["plan_id"]
            with self.assertRaisesRegex(release.Refused,"Full release class"):
                release.stage_local(str(self.repo),"v1.1.18",str(self.root),self.commit,"D93 authorized",
                    "Full","D93 exact candidate",tests,plan_id=plan)
            with self.assertRaisesRegex(release.Refused,"Full release class"):
                release.stage_local(str(self.repo),"v1.1.18",str(self.root),self.commit,"CJ authorized",
                    "Full","D93 exact candidate",tests,plan_id=plan,scoped_full_deferral=True)
            self.assertEqual(release.stage_local(str(self.repo),"v1.1.18",str(self.root),self.commit,
                "D93 CJ authorized", "Full","D93 exact candidate",tests,plan_id=plan,
                scoped_full_deferral=True),"staged")
            facts=stage.call_args.kwargs["facts"]
            self.assertEqual(facts["release_class"],"Full")
            self.assertEqual(facts["install_mode"],"ScopedFullDeferralD93")
            self.assertEqual(facts["full_suite"],"PENDING_2026-11-12_D93")
            self.assertEqual(facts["qualification_label"],"UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE PENDING")

    def test_standard_requires_two_distinct_focused_modules(self):
        with mock.patch.object(release, "local_impact_paths", return_value=["20_SRC/jarvis_engine/situation.py"]):
            plan_id = release.classify_local(str(self.repo), str(self.root), "Standard", "bounded behavior",
                                             focused_tests=["test_situation.py"], identity="v1.2.3")["plan_id"]
            with self.assertRaisesRegex(release.Refused, "at least 2 distinct"):
                release.stage_local(str(self.repo), "v1.2.3", str(self.root), self.commit, "CJ authorized",
                                    "Standard", "bounded behavior", ["test_situation.py"], plan_id=plan_id)

    def test_class_mapping_is_conservative_and_escalates(self):
        rapid = release.decide_release_class(str(self.root), "Rapid", "small UI", ["20_SRC/jarvis_gui/static/panel.js"])
        self.assertEqual(rapid["release_class"], "Rapid")
        self.assertEqual(release.decide_release_class(str(self.root), "Rapid", "bounded feature",
                         ["20_SRC/jarvis_engine/situation.py"])["release_class"], "Standard")
        self.assertEqual(release.decide_release_class(str(self.root), "Standard", "unknown area",
                         ["20_SRC/unmapped/runtime.py"])["release_class"], "Full")
        self.assertEqual(release.decide_release_class(str(self.root), "Rapid", "release machinery",
                         ["30_SCRIPTS/jarvis_release.py"])["release_class"], "Full")
        self.assertEqual(release.decide_release_class(str(self.root), "Rapid", "public",
                         ["20_SRC/jarvis_gui/static/panel.js"], public=True)["release_class"], "Full")

    def test_missing_or_invalid_class_defaults_full_and_nonfull_needs_justification(self):
        self.assertEqual(release.decide_release_class(str(self.root), None, "", ["20_SRC/jarvis_gui/static/a.js"])["release_class"], "Full")
        self.assertEqual(release.decide_release_class(str(self.root), "invalid", "", ["20_SRC/jarvis_gui/static/a.js"])["release_class"], "Full")
        with self.assertRaisesRegex(release.Refused, "justification"):
            release.decide_release_class(str(self.root), "Rapid", "", ["20_SRC/jarvis_gui/static/a.js"])

    def test_cumulative_full_trigger_uses_persisted_install_classes(self):
        history = [dict(tag="v1.2.%d" % n, event="switch", release_class="Rapid") for n in range(3)]
        (self.root / "releases" / "history.json").write_text(__import__("json").dumps(history), encoding="utf-8")
        result = release.decide_release_class(str(self.root), "Rapid", "small UI", ["20_SRC/jarvis_gui/static/a.js"])
        self.assertEqual(result["release_class"], "Full")
        self.assertIn("Full", result["release_class"])
        self.assertTrue("cumulative Full checkpoint" in result["release_class_reason"] or
                        "workflow acceptance is pending" in result["release_class_reason"])

    def test_rollback_does_not_reset_cumulative_full_window(self):
        history = [dict(tag="v1.2.1", event="switch", release_class="Rapid"),
                   dict(tag="v1.2.1", event="workflow_acceptance", accepted=True),
                   dict(tag="v1.2.0", event="switch", operation="rollback")]
        (self.root / "releases" / "history.json").write_text(__import__("json").dumps(history), encoding="utf-8")
        self.assertEqual(release.nonfull_installations_since_full(str(self.root), 3), 1)

    def test_release_control_tests_are_full_while_feature_tests_can_be_rapid(self):
        policy = release.release_class_policy()
        for path in ("40_TESTS/test_deploy.py", "40_TESTS/test_install_scripts.ps1",
                     "40_TESTS/test_expedited_local_install.py", "40_TESTS/test_backup.py",
                     "40_TESTS/test_manager_release.py", "40_TESTS/test_engine_db.py",
                     "40_TESTS/test_private_access.py", "40_TESTS/test_idea_execution.py",
                     "40_TESTS/test_account_boundaries.py", "40_TESTS/test_engine_dataroot.py",
                     "40_TESTS/test_engine_keys.py", "40_TESTS/test_engine_keystore.py",
                     "40_TESTS/test_project_document_security.py", "40_TESTS/test_engine_injection.py",
                     "40_TESTS/test_runtime_killswitch.py"):
            self.assertEqual(release.minimum_release_class([path], policy)[0], "Full", path)
        self.assertEqual(release.minimum_release_class(["40_TESTS/test_useful_now.py"], policy)[0], "Standard")
        self.assertEqual(release.minimum_release_class(["40_TESTS/test_future_security.py"], policy)[0], "Full")

    def test_malformed_release_mapping_fails_closed(self):
        import json
        policy_path = Path(release.__file__).with_name("release-class-policy.json")
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        del policy["full_path_prefixes"]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as f:
            json.dump(policy, f)
            path = f.name
        try:
            with self.assertRaisesRegex(release.Refused, "mapping full_path_prefixes is missing or invalid"):
                release.release_class_policy(path)
        finally:
            Path(path).unlink(missing_ok=True)

    def test_legacy_history_switch_is_a_full_checkpoint(self):
        history = [dict(tag="v1.2.1", event="switch", release_class="Rapid"), dict(tag="v1.2.2", event="switch")]
        (self.root / "releases" / "history.json").write_text(__import__("json").dumps(history), encoding="utf-8")
        self.assertEqual(release.nonfull_installations_since_full(str(self.root)), 0)

    def test_pending_workflow_acceptance_forces_full(self):
        history = [dict(tag="v1.2.3", event="switch", release_class="Standard")]
        (self.root / "releases" / "history.json").write_text(__import__("json").dumps(history), encoding="utf-8")
        (self.root / "current").mkdir()
        result = release.decide_release_class(str(self.root), "Rapid", "small UI", ["20_SRC/jarvis_gui/static/a.js"])
        self.assertEqual(result["release_class"], "Full")
        self.assertIn("workflow acceptance is pending", result["release_class_reason"])

    def test_invalid_history_fails_closed_and_policy_threshold_is_configurable(self):
        (self.root / "current").mkdir()
        (self.root / "releases" / "history.json").write_text("not json", encoding="utf-8")
        with self.assertRaisesRegex(release.Refused, "unreadable or invalid; require Full"):
            release.nonfull_installations_since_full(str(self.root))
        import json
        custom = Path(self.tmp.name) / "custom-policy.json"
        policy = release.release_class_policy()
        policy["max_nonfull_installs"] = 2
        custom.write_text(json.dumps(policy), encoding="utf-8")
        self.assertEqual(release.release_class_policy(str(custom))["max_nonfull_installs"], 2)

    def test_dry_run_plan_id_binds_class_tests_and_install_identity(self):
        with mock.patch.object(release, "local_impact_paths", return_value=["20_SRC/jarvis_gui/static/panel.js"]):
            first = release.classify_local(str(self.repo), str(self.root), "Rapid", "panel", focused_tests=["test_panel.py"], identity="v1.2.3")
            changed_test = release.classify_local(str(self.repo), str(self.root), "Rapid", "panel", focused_tests=["test_other.py"], identity="v1.2.3")
            changed_identity = release.classify_local(str(self.repo), str(self.root), "Rapid", "panel", focused_tests=["test_panel.py"], identity="v1.2.4")
        self.assertNotEqual(first["plan_id"], changed_test["plan_id"])
        self.assertNotEqual(first["plan_id"], changed_identity["plan_id"])

    def test_release_manifest_and_release_record_must_agree_on_class(self):
        import hashlib
        import json
        folder = Path(self.tmp.name) / "release"
        for rel in ("20_SRC/jarvis_engine", "40_TESTS"):
            (folder / rel).mkdir(parents=True)
        source = folder / "20_SRC/jarvis_engine" / "a.py"
        test = folder / "40_TESTS" / "test_a.py"
        source.write_text("VALUE = 1\n", encoding="utf-8")
        test.write_text("# fixture\n", encoding="utf-8")
        facts = {"release_class": "Rapid", "release_class_justification": "isolated UI", "requested_release_class": "Rapid",
                 "release_class_reason": "single mapped reversible component", "policy_version": 1, "nonfull_since_full": 0,
                 "full_trigger_after": 3, "required_checks": ["focused"], "full_suite": "DEFERRED_BY_RELEASE_CLASS",
                 "final_audit": "DEFERRED_BY_RELEASE_CLASS", "plan_id": "abc123"}
        files = {str(p.relative_to(folder)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (source, test)}
        manifest = dict(tag="v1.2.3", commit=self.commit, files=files, **facts)
        (folder / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        (folder / "RELEASE.json").write_text(json.dumps(facts), encoding="utf-8")
        self.assertEqual(release.verify(str(folder)), [])
        facts["release_class"] = "Standard"
        (folder / "RELEASE.json").write_text(json.dumps(facts), encoding="utf-8")
        self.assertTrue(any("release class differs" in p for p in release.verify(str(folder))))

    def test_refuses_uncommitted_tracked_source(self):
        (self.repo / "tracked.txt").write_text("edited\n", encoding="utf-8")
        with self.assertRaisesRegex(release.Refused, "tracked source changes"):
            release.stage_local(str(self.repo), "v1.2.3", "C:\\deploy", self.commit, "CJ authorized")

    def test_refuses_wrong_commit_and_missing_authorization(self):
        with self.assertRaisesRegex(release.Refused, "not repository HEAD"):
            release.stage_local(str(self.repo), "v1.2.3", "C:\\deploy", "0" * 40, "CJ authorized")
        with self.assertRaisesRegex(release.Refused, "authorization record"):
            release.stage_local(str(self.repo), "v1.2.3", "C:\\deploy", self.commit, "")


if __name__ == "__main__":
    unittest.main()
