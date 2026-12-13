import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import streamlit as st
from jsonschema import Draft202012Validator
from streamlit.testing.v1 import AppTest

from mission_file import FORMAT, read_mission
from mission_json_guide import field_catalog, mission_schema


class TestMissionGuide(TestCase):
    def test_schema_matches_importer(self):
        schema = mission_schema(list(field_catalog()))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for folder in ("examples", "tests/fixtures"):
            for file in Path(folder).rglob("*.json"):
                card = json.loads(file.read_text(encoding="utf-8-sig"))
                if isinstance(card, dict) and card.get("format") == FORMAT:
                    fields, _ = read_mission(file.read_bytes())
                    with self.subTest(file=file):
                        validator.validate(dict(card, fields=fields))
        for key, value, expected in (
            ("mission_distance_km", -1, False), ("foo", 1, False),
            ("mission_visual_contact", "Yes", False), ("mc_seed", None, False),
            ("alert_evidence_types", ["limit", "limit"], False),
            ("mission_kit_DJI Mini 4 Pro_DJI Mini 4 Pro_configuration", "rc_n2", True),
            ("mission_kit_other_custom_antennas", "antenna description", True),
            ("phase_" + "a" * 64 + "_phase_end", 1.5, True),
        ):
            with self.subTest(key=key):
                card = {"format": FORMAT, "version": 1, "fields": {key: value}}
                self.assertEqual(validator.is_valid(card), expected)
                raw = json.dumps(card).encode()
                if expected:
                    read_mission(raw)
                else:
                    with self.assertRaises(ValueError):
                        read_mission(raw)

    def test_guide_downloads_and_example_import(self):
        for language in ("Українська", "English"):
            files = {}
            download = st.download_button

            def capture(*args, **kwargs):
                if len(args) > 2:
                    files[args[2]] = args[1]
                return download(*args, **kwargs)

            with self.subTest(language=language), patch.object(st, "download_button", capture):
                app = AppTest.from_file("app.py", default_timeout=45).run()
                app.selectbox(key="lang_select").select(language).run()
                app.button(key="mission_json_guide").click().run()
                self.assertFalse(app.exception, list(app.exception))
                raw = files["mission-example.json"].encode()
                Draft202012Validator(json.loads(files["mission-v1.schema.json"])).validate(json.loads(raw))
                app.file_uploader[0].upload("mission.json", raw).run()
                self.assertFalse(app.exception, list(app.exception))
                self.assertFalse(app.session_state.get("project_error"))
                self.assertEqual(app.session_state["mission_distance_km"], 0.15)
