"""End-to-end regressions for the exported packet decision (python -m unittest)."""
import ast
import hashlib
import json
from pathlib import Path
from io import BytesIO
from pypdf import PdfReader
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
    def test_delay_correction_rows(self):
        from packet_diagnostics import delay_correction_rows
        ua = delay_correction_rows(80, 60, 20, True)
        self.assertEqual([v for _, v in ua], ["80 мс", "60 мс", "20 мс"])
        self.assertIn("P₀₅", ua[1][0])
        self.assertIn("L₉₅", ua[2][0])
        en = delay_correction_rows(60.5, 60, 1, False)
        self.assertEqual([v for _, v in en], ["60.5 ms", "60 ms", "1 ms"])
        self.assertEqual(delay_correction_rows(60.5, 60, 1, True)[0][1], "60,5 мс")

    def test_delay_extremes(self):
        from packet_diagnostics import delay_extremes
        values = [1] * 286 + [3000] * 15
        summary = delay_extremes(values, range(301), 600 + np.arange(301) * 400)
        self.assertEqual(summary, dict(l_p95_ms=1, l_p99_ms=3000, max_delay_ms=3000,
                                       first_max_seq=286, first_max_elapsed_s=114.4, max_count=15))
        self.assertEqual(delay_extremes([1, 101], [3, 4], [5, 6])["l_p99_ms"], 100)

    def test_easa_sail_matrix(self):
        from mission import calculate_sail
        expected = ["I II IV VI", "I II IV VI", "II II IV VI", "III III IV VI",
                    "IV IV IV VI", "V V V VI", "VI VI VI VI"]
        for grc, row in enumerate(expected, 1):
            self.assertEqual([calculate_sail(grc, "ARC-" + arc) for arc in "abcd"], row.split())
        self.assertIsNone(calculate_sail(8, "ARC-c"))

    def test_command_limit_equality(self):
        from command_timing import command_rows
        frame = pd.DataFrame(dict(command_id=["A"], command_sent_ms=[0], command_executed_ms=[500]))
        for bound, strict, inclusive in [(0, "FAIL", "PASS"), (1, "Indeterminate", "Indeterminate"),
                                          (None, "Outside limit by timestamps", "Within limit by timestamps")]:
            rows = command_rows(frame, False, True, "Test", 500, 500, error_ms=bound, doc_sign="<")
            values = {en: value for _, en, value in rows}
            self.assertIn("< 500 ms · " + strict, values["Document limit"])
            self.assertIn("≤ 500 ms · " + inclusive, values["Operator comparison limit"])

    def test_ground_wait_example_settings_and_glossary(self):
        folder = ROOT / "examples/reviewer"
        csv = folder / "ground_wait_buffered.csv"
        card = (folder / "ground_wait_mission.json").read_bytes()
        fields = json.loads(card)["fields"]
        self.assertEqual(fields["custom_delay_ms"], 1000)
        self.assertEqual(fields["custom_rate_hz"], 2.5)
        output = analyse(csv.name, csv.read_bytes(), card)
        report = output["report"]
        self.assertEqual(report["inputs"]["l_threshold_ms"], fields["custom_delay_ms"])
        self.assertEqual(report["excess_delay_events"]["count"], 7)
        self.assertEqual(report["max_reception_gap_s"], 4)
        pages = PdfReader(BytesIO(output["pdf"])).pages
        self.assertEqual([v for _, v in report["delay_rows"]], ["60 мс", "60 мс", "1 мс"])
        text = " ".join(" ".join(p.extract_text().split()) for p in pages)
        for label, value in report["delay_rows"]:
            self.assertIn(f"{label} {value}", text)
        self.assertIn("програма віднімає від кожної різниці часових міток", text)
        terms = pages[-1].extract_text()
        self.assertIn("Позначення та скорочення", terms)
        self.assertIn("L₉₉", terms)
        self.assertNotIn("TMZ", terms)
        self.assertIn("Усі критерії виконано", pages[0].extract_text())

    def test_reviewer_examples(self):
        for case, verdict, observed in (
            ("01_delivery", "У межах за мітками", "4 / 4"),
            ("02_delivery_slow", "Поза межею за мітками", "4 / 4"),
            ("04_delivery_uncertain", "Невизначено через похибку", "4 / 4"),
            ("03_delivery_partial", "Бракує даних", "4 / 3"),
        ):
            with self.subTest(case=case):
                base = ROOT / "examples/reviewer" / case
                csv = base.with_suffix(".csv")
                output = analyse(csv.name, csv.read_bytes(), base.with_suffix(".json").read_bytes())
                cover = " ".join(PdfReader(BytesIO(output["pdf"])).pages[0].extract_text().split())
                stream, mission = cover.split("Відповідь на запитання оператора")
                self.assertIn("Перевірка телеметрії", stream)
                self.assertIn("20 мс", stream)
                self.assertIn("750 мс", stream)
                self.assertIn("Усі критерії виконано", stream)
                self.assertIn("Критерій виконано", stream)
                self.assertEqual(output["report"]["status"], "PASS")
                pdf_text = " ".join(page.extract_text() for page in PdfReader(BytesIO(output["pdf"])).pages)
                self.assertIn("Позначення та скорочення", pdf_text)
                self.assertNotRegex(pdf_text, r"(?i)журнал|застосун|—")
                self.assertIn(verdict, mission)
                self.assertIn("600 мс", mission)
                if case == "04_delivery_uncertain":
                    self.assertIn("585–625", mission)
                    self.assertIn("900 мс", mission)
                if case == "03_delivery_partial":
                    self.assertIn("для M3", mission)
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
                    self.assertIn("У межах за мітками", decision["Порівняльна межа оператора"])
                    self.assertIn("M3", decision["Перша дія"])
                if case == "04_delivery_uncertain":
                    self.assertIn("585–625", decision["Інтервал часу найповільнішої команди"])
                    self.assertIn("148000", decision["Мітки команди й виконання"])
                    self.assertIn("148605", decision["Мітки команди й виконання"])
                    self.assertIn("Критерій виконано", decision["Порівняльна межа оператора"])
                if case == "03_delivery_partial":
                    self.assertIn("M3", decision["Перша дія"])

    def test_exceedance_runs_and_boundaries(self):
        from packet_diagnostics import exceedances
        ids = [9, 10, 11, 14, 15, 16]
        delays = [1000, 1200, 1200, 1200, 1200, 250]
        item = exceedances(delays, ids, 1000, True)
        self.assertEqual((item["count"], item["longest_run"], item["first_seq"], item["last_seq"]), (4, 2, 10, 11))
        self.assertEqual(item["fraction"], 4 / 6)
        self.assertIsNone(exceedances(delays, ids, 1000, False)["longest_run"])
        self.assertEqual(exceedances([1000], [12], 1000, True)["longest_run"], 0)

    def test_export_compares_two_windows_from_mission_card(self):
        ids = np.arange(301)
        board = ids * 400
        csv = pd.DataFrame(dict(seq_id=ids, timestamp_board_ms=board,
                                timestamp_server_ms=board + 60 + np.where((ids >= 80) & (ids < 130), 1200, 0))).to_csv(index=False).encode()
        digest = hashlib.sha256(csv).hexdigest()
        prefix = "phase_" + digest + "_"
        fields = {prefix + k: v for k, v in dict(enabled=True, reference_start=12., reference_end=32.,
                                                   phase_start=32., phase_end=52.).items()}
        fields["recording_" + digest + "_sequence"] = "single"
        mission = json.dumps(dict(format="uspace-c2-mission", version=1, fields=fields)).encode()
        report = analyse("phase_shift.csv", csv, mission)["report"]
        self.assertEqual(report["excess_delay_events"]["count"], 50)
        phase = report["phase_comparison"]
        self.assertEqual((phase["local"]["p95_ms"], phase["reference"]["p95_ms"]), (1, 1200))
        self.assertEqual(phase["reference"]["longest_run"], 50)
        self.assertEqual(report["status"], "FAIL")

    def test_phase_baselines_and_half_open_bounds(self):
        from packet_diagnostics import compare_phases
        ids = np.arange(301)
        board = ids * 400
        frame = pd.DataFrame(dict(seq_id=ids, timestamp_board_ms=board + 100000,
                                  timestamp_server_ms=board + 100060 + np.where((ids >= 80) & (ids < 130), 1200, 0)))
        windows = dict(reference_start=12, reference_end=32, phase_start=32, phase_end=52)
        result = compare_phases(frame, windows, 1000, True)
        self.assertEqual((result["reference_n"], result["phase_n"]), (50, 50))
        self.assertEqual((result["local"]["p95_ms"], result["reference"]["p95_ms"]), (1, 1200))
        self.assertEqual((result["reference"]["count"], result["reference"]["first_seq"], result["reference"]["last_seq"]), (50, 80, 129))
        for update, error in [({"phase_start": 31}, "overlap"), ({"phase_start": 52}, "bounds"),
                              ({"phase_end": 150}, "bounds"), ({"phase_end": None}, "bounds"),
                              ({"phase_end": 32.1}, "sample")]:
            self.assertEqual(compare_phases(frame, windows | update, 1000, True)["error"], error)

    def test_radio_pdf_charts_use_recorded_time(self):
        from pdf_report import radio_chart
        from radio_report import radio_plot_data
        frame = pd.DataFrame({"time": pd.to_datetime([0, 1000, 3000, 4000], unit="ms"),
                              "airLinkStatus": ["init", "track", "track", "init"],
                              "groundLinkStatus": ["track", "init", "track", "track"]})
        data = radio_plot_data(frame["time"], frame)
        self.assertEqual((data["different_runs"], data["different_seconds"]), (1, 3))
        self.assertAlmostEqual(np.dot(np.diff(data["edges_s"]), data["different_pct"]) / 100, 3)
        self.assertEqual(max(v for v in data["max_gap_s"] if v is not None), 2)
        for duration, expected in ((4, 2), (80, 3)):
            frame["time"] = pd.to_datetime(np.array([0, 1, 3, 4]) * duration / 4, unit="s")
            with self.subTest(duration=duration), patch("pdf_report.radio_chart", wraps=radio_chart) as charts:
                exported = analyse("states.csv", frame.to_csv(index=False).encode())
                self.assertEqual(charts.call_count, expected)
                self.assertEqual(exported["report"]["radio_monte_carlo"]["samples"], 1000 if duration > 60 else 0)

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

    def test_packet_settings_apply_to_the_same_recording(self):
        ids = np.delete(np.arange(301), [50, 51, 52])
        frame = pd.DataFrame(dict(seq_id=ids, timestamp_board_ms=400 * ids,
                                  timestamp_server_ms=400 * ids + 60))
        csv = frame.to_csv(index=False).encode()
        for rate, cutoff, expected_count, gap_time in [(2.5, 2.0, 301, 0), (5.0, 1.0, 601, 1.6),
                                                        (3.25, 1.6, 391, 0)]:
            with self.subTest(rate=rate, cutoff=cutoff):
                fields = {"custom_rate_hz": rate, "recording_gap_s": cutoff,
                          "recording_gap_reference": "Protocol A, section 2", "custom_delay_ms": 750}
                mission = json.dumps(dict(format="uspace-c2-mission", version=1, fields=fields)).encode()
                exported = analyse("single_stream.csv", csv, mission, confirmed=True)
                report = exported["report"]
                self.assertAlmostEqual(report["metrics"]["availability"], len(ids) / expected_count)
                self.assertAlmostEqual(report["metrics"]["continuity"], 1 - gap_time / 120)
                self.assertEqual(report["inputs"]["recording_gap_s"], cutoff)
                self.assertEqual(report["metrics"]["l_p95_ms"], 1)
                self.assertEqual(report["max_reception_gap_s"], 1.6)
                self.assertAlmostEqual(report["monte_carlo"]["baseline_pct"], report["metrics"]["R_linear_pct"])
                from mission_summary import report_sections
                rows = next(rows for key, _, rows, _ in report_sections(report, False) if key == "recording")
                self.assertIn(("Підстава межі інтервалу", "Interval threshold basis", fields["recording_gap_reference"]), rows)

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
        paired = next(row for row in mc["scenarios"] if row["delayed"] == 15)
        self.assertEqual((paired["tail_gap_s"], paired["spaced_gap_s"]), (3.4, 0.8))
        self.assertEqual((paired["p95_ms"], paired["spaced_p95_ms"]), (1, 1))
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
        from packet_diagnostics import corrected_delays
        namespace = dict(np=np, pd=pd, config=config, warnings=[], corrected_delays=corrected_delays)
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

    def test_language_switch_sends_translated_selections_to_browser(self):
        fields = {"sail_data_origin": "operation", "sail_input_mode": "manual",
                  "operation_sail": "III", "zone_kinds": ["service"], "mission_conditions": "Pier 17"}
        card = json.dumps(dict(format="uspace-c2-mission", version=1, fields=fields)).encode()
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
        app.file_uploader[0].upload("mission.json", card).run()
        for language, origin, mode, zone in (
            ("English", "Operational inputs as reported by the operator", "Enter my own value", "U-space service performance"),
            ("Українська", "Дані операції за заявою оператора", "Власне значення", "Характеристики сервісу U-space"),
        ):
            app.selectbox(key="lang_select").select(language).run()
            self.assertFalse(app.exception)
            for key, label in (("sail_data_origin", origin), ("sail_input_mode", mode)):
                proto = app.selectbox(key=key).proto
                self.assertTrue(proto.set_value)
                self.assertEqual(proto.raw_value, label)
            multi = app.multiselect(key="zone_kinds").proto
            self.assertTrue(multi.set_value)
            self.assertEqual(list(multi.raw_values), [zone])
            for key, value in fields.items():
                self.assertEqual(app.session_state[key], value)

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
        self.assertIsNone(report["excess_delay_events"]["longest_run"])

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
                self.assertIsNone(report["excess_delay_events"])
