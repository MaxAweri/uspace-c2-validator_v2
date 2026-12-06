"""End-to-end regressions for the exported packet decision (python -m unittest)."""
import ast
import hashlib
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

import config
ROOT = Path(__file__).resolve().parent


def analyse(name, csv, mission=None, confirmed=False):
    exported = {}
    download = st.download_button

    def capture(*args, **kwargs):
        mime = kwargs.get("mime")
        if mime == "application/pdf":
            exported["pdf"] = kwargs["data"]
        elif mime == "application/json" and kwargs.get("file_name", "").startswith(("c2_evidence_report_", "radio_session_")):
            exported["report"] = json.loads(kwargs["data"])
        return download(*args, **kwargs)

    with patch.object(st, "download_button", capture):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
        if mission:
            app.file_uploader[0].upload("mission.json", mission).run()
            assert not app.session_state.get("project_error")
        app.file_uploader[1].upload(name, csv).run()
        if confirmed:
            key = "recording_" + hashlib.sha256(csv).hexdigest() + "_sequence"
            app.selectbox(key=key).select("single").run()
        app.session_state["active_block"] = "analysis"
        app.run()
        app.button(key="run_analysis").click().run()
        assert not app.exception, list(app.exception)
    assert exported["pdf"].startswith(b"%PDF")
    assert exported["report"]["dataset_hash"] == hashlib.sha256(csv).hexdigest()
    return exported


class TestRecordingReport(TestCase):
    def test_reviewer_examples(self):
        for case, verdict, observed in (
            ("01_delivery", "PASS", "4 / 4"),
            ("02_delivery_slow", "FAIL", "4 / 4"),
            ("04_delivery_uncertain", "Невизначено через похибку", "4 / 4"),
            ("03_delivery_partial", "Бракує даних", "4 / 3"),
        ):
            with self.subTest(case=case):
                base = ROOT / "examples/reviewer" / case
                csv = base.with_suffix(".csv")
                output = analyse(csv.name, csv.read_bytes(), base.with_suffix(".json").read_bytes())
                rows = output["report"]["evidence_context"]["mission"]["command_rows"]
                values = {en: value for _, en, value in rows}
                self.assertIn(verdict, values["Document limit"])
                self.assertEqual(values["Issued / execution recorded"], observed)
                from pdf_report import operator_summary_groups
                decision = dict(operator_summary_groups(output["report"], True)[0][1])
                self.assertEqual(decision["Пріоритетна властивість"], "Час від команди пілота до виконання на борту")
                self.assertIn(verdict, decision["Межа документа"])
                if case == "02_delivery_slow":
                    self.assertIn("M3 · 880 мс", decision["Найдовший виміряний час"])
                    self.assertIn("M3 на 280 мс", decision["Межа документа"])
                    self.assertIn("PASS", decision["Порівняльна межа оператора"])
                    self.assertIn("M3", decision["Перша дія"])
                if case == "04_delivery_uncertain":
                    self.assertIn("585–625", decision["Інтервал часу найповільнішої команди"])
                    self.assertIn("148000", decision["Мітки команди й виконання"])
                    self.assertIn("148605", decision["Мітки команди й виконання"])
                    self.assertIn("PASS", decision["Порівняльна межа оператора"])
                if case == "03_delivery_partial":
                    self.assertIn("M3", decision["Перша дія"])

    def test_receiver_pause_with_regular_transmission(self):
        board = np.arange(301) * 400
        for buffered, expected_gap in ((False, 0.4), (True, 4.0)):
            with self.subTest(buffered=buffered):
                arrival = board + 60
                if buffered:
                    arrival[100:110] = arrival[109] + np.arange(10)
                frame = pd.DataFrame(dict(seq_id=np.arange(301), timestamp_board_ms=board,
                                          timestamp_server_ms=arrival))
                exported = analyse("synthetic.csv", frame.to_csv(index=False).encode(), confirmed=True)
                self.assertEqual(exported["report"]["max_reception_gap_s"], expected_gap)
                self.assertEqual(exported["report"]["longest_missing_sequence_run"], 0)
                self.assertEqual(exported["report"]["metrics"]["l_p95_ms"], 1)
                self.assertIsNone(exported["report"]["longest_gap"])

    def test_constant_shift_and_delay_baseline(self):
        source = ROOT / "tests/fixtures/synthetic_c2_stable.csv"
        for shift in (0, 1000):
            with self.subTest(shift=shift):
                frame = pd.read_csv(source)
                frame["timestamp_server_ms"] += shift
                report = analyse(source.name, frame.to_csv(index=False).encode(), confirmed=True)["report"]
                metrics = report["metrics"]
                self.assertEqual(metrics["raw_p95_ms"], 80 + shift)
                self.assertEqual(metrics["baseline_p05_ms"], 60 + shift)
                self.assertEqual(metrics["l_p95_ms"], 20)

    def test_packet_delay_simulation_crosses_p95_boundary(self):
        ids = np.arange(301)
        frame = pd.DataFrame(dict(seq_id=ids, timestamp_board_ms=400 * ids,
                                  timestamp_server_ms=400 * ids + 60, data_origin="synthetic"))
        result = analyse("synthetic_boundary.csv", frame.to_csv(index=False).encode(), confirmed=True)["report"]
        mc = result["monte_carlo"]
        self.assertEqual(mc["baseline_pct"], result["metrics"]["R_linear_pct"])
        self.assertEqual(sum(mc["bin_counts"]), 1000)
        self.assertEqual(sum(row["draws"] for row in mc["scenarios"]), 1000)
        for row in mc["scenarios"]:
            self.assertEqual(row["p95_ms"], 1 if row["delayed"] <= 15 else 3000)
            self.assertEqual(row["score"], 100 if row["delayed"] <= 15 else 87.5)

    def test_missing_sequence_runs(self):
        for missing, run, gap in ((range(20, 201, 20), 1, 0.8), (range(100, 110), 10, 4.4)):
            with self.subTest(run=run):
                ids = np.array([i for i in range(301) if i not in missing])
                frame = pd.DataFrame(dict(seq_id=ids, timestamp_board_ms=400 * ids,
                                          timestamp_server_ms=400 * ids + 60))
                report = analyse("synthetic.csv", frame.to_csv(index=False).encode(), confirmed=True)["report"]
                self.assertEqual(report["longest_missing_sequence_run"], run)
                self.assertEqual(report["max_reception_gap_s"], gap)

    def test_archived_deterministic_indicators(self):
        # Isolate the current arithmetic function from Streamlit's top-level UI.
        tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8-sig"))
        metrics = next(fn for fn in tree.body if isinstance(fn, ast.FunctionDef) and fn.name == "compute_metrics")
        namespace = dict(np=np, pd=pd, config=config, warnings=[])
        exec(compile(ast.Module(body=[metrics], type_ignores=[]), "app.py", "exec"), namespace)
        fields = {"A": "availability", "C": "continuity", "I": "c2_data_completeness", "f_L": "f_L",
                  "P95": "l_p95", "R_linear": "r_linear", "R_min": "r_min", "R_geom": "r_geom"}
        with ZipFile(ROOT / "tests/fixtures/packet_experiments.zip") as archive:
            expected = pd.read_csv(archive.open("results.csv"))
            self.assertEqual(len(expected), 80)
            for row in expected.to_dict("records"):
                filename = f"generated/{row['scenario']}_{row['seed']}.csv"
                with self.subTest(recording=filename):
                    data = pd.read_csv(archive.open(filename))
                    actual = namespace["compute_metrics"](data, 500, 2.5, "GNSS RTK (0.8 - 2.0 м)")
                    for field, key in fields.items():
                        scale = 100 if field in ("A", "C", "I", "f_L") else 1
                        self.assertAlmostEqual(row[field], actual[key] * scale, delta=1e-8, msg=field)

    def test_mission_examples(self):
        cases = ROOT / "tests/fixtures/Mission_cases"
        for case, status, count in (
            ("01_solar_inspection", "PASS", 601),
            ("02_water_delivery", "FAIL", 881),
            ("03_search_training", "NOT ASSESSABLE", 181),
        ):
            with self.subTest(case=case):
                csv = cases / case / (case + ".csv")
                settings = csv.with_suffix(".json").read_bytes()
                result = analyse(csv.name, csv.read_bytes(), settings)
                report = result["report"]
                self.assertEqual(report["status"], status)
                self.assertEqual(report["sample_count"], count)
                if case == "02_water_delivery":
                    self.assertEqual(report["metrics"]["l_p95_ms"], 1136)
                    self.assertEqual(report["longest_gap"]["duration_s"], 8.4)
                    self.assertEqual(report["longest_gap"]["start_board_ms"], 283600)
                    self.assertEqual(report["longest_gap"]["end_board_ms"], 292000)

    def test_language_switch_keeps_evidence_and_refreshes_report(self):
        from mission_file import input_rule
        case = ROOT / "tests/fixtures/Mission_cases/04_san_salvo_delivery/04_san_salvo_delivery"
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
        app.file_uploader[0].upload("mission.json", case.with_suffix(".json").read_bytes()).run()
        app.file_uploader[1].upload("synthetic.csv", case.with_suffix(".csv").read_bytes()).run()
        app.session_state["active_block"] = "analysis"
        app.run()
        app.button(key="run_analysis").click().run()
        def inputs():
            return {k: v for k, v in app.session_state["project_fields"].items()
                    if k != "lang_select" and input_rule(k) is not None}
        expected = inputs()
        first = app.session_state["last_results"]["mission_pdf_report"]
        app.session_state["active_block"] = "report"
        app.run()
        for language, code in (("English", "en"), ("Українська", "ua")):
            app.selectbox(key="lang_select").select(language).run()
            self.assertFalse(app.exception)
            self.assertEqual(inputs(), expected)
            result = app.session_state["last_results"]
            self.assertEqual(result["report_language"], code)
            current = result["mission_pdf_report"]
            for key in ("metrics", "dataset_hash", "status", "monte_carlo"):
                self.assertEqual(current[key], first[key])
            self.assertEqual(current["evidence_context"]["mission"]["sora"]["sail"], "III")
        app.text_input(key="mission_objective").set_value("Changed mission").run()
        self.assertIsNone(app.session_state["last_results"])

    def test_san_salvo_evidence_gaps(self):
        from pdf_report import operator_summary
        case = ROOT / "tests/fixtures/Mission_cases/04_san_salvo_delivery/04_san_salvo_delivery"
        card = json.loads(case.with_suffix(".json").read_bytes())
        for reason in (card["fields"]["sail_override_reason"], ""):
            with self.subTest(has_reason=bool(reason)):
                card["fields"]["sail_override_reason"] = reason
                output = analyse(case.with_suffix(".csv").name, case.with_suffix(".csv").read_bytes(), json.dumps(card).encode())
                report = output["report"]
                sora = report["evidence_context"]["mission"]["sora"]
                self.assertEqual(report["status"], "PASS")
                self.assertEqual((sora["calculated_sail"], sora["sail"]), ("IV", "III"))
                self.assertEqual(sora["override_reason"], reason)
                rows = dict(operator_summary(report, True))
                self.assertIn(reason or "Звірте", rows["Підстава зі слів оператора"])
                items = {item["id"]: item for item in sora["mission_requirements"]}
                self.assertFalse(items["availability"]["basis"])
                self.assertTrue(any("метод" in line for line in items["availability"]["actions"]))
                self.assertTrue(any("Фактичне налаштування" in line for line in items["lost_link"]["actions"]))
                self.assertTrue(any("наземний стенд" in line for line in items["lost_link"]["evidence"]))

    def test_short_recording_and_boundary(self):
        csv = (ROOT / "tests/fixtures/synthetic_c2_stable.csv").read_bytes().splitlines()
        for count, status in ((20, "NOT ASSESSABLE"), (26, "PASS")):
            with self.subTest(count=count):
                report = analyse("sample.csv", b"\n".join(csv[:count + 1]), confirmed=True)["report"]
                self.assertEqual(report["status"], status)
                self.assertAlmostEqual(report["duration_s"], (count - 1) * 0.4)
                self.assertEqual(bool(report["quality_reasons"]), count == 20)

    def test_unknown_sequence(self):
        csv = (ROOT / "tests/fixtures/synthetic_c2_stable.csv").read_bytes()
        report = analyse("stable.csv", csv)["report"]
        self.assertEqual(report["status"], "NOT ASSESSABLE")
        self.assertTrue(report["quality_reasons"])

    def test_out_of_order_and_duplicate(self):
        lines = (ROOT / "tests/fixtures/synthetic_c2_stable.csv").read_bytes().splitlines()[:40]
        swapped = lines.copy()
        swapped[4], swapped[5] = swapped[5], swapped[4]
        repeated = lines[:6] + [lines[5]] + lines[6:]
        for rows, failed_check in ((swapped, "CHK-001"), (repeated, "CHK-002")):
            with self.subTest(failed_check=failed_check):
                report = analyse("sample.csv", b"\n".join(rows), confirmed=True)["report"]
                self.assertEqual(report["status"], "NOT ASSESSABLE")
                self.assertTrue(any(item.startswith(failed_check) for item in report["quality_reasons"]))
