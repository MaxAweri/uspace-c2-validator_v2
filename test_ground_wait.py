import hashlib
import json
from io import BytesIO
from unittest import TestCase

import numpy as np
import pandas as pd
from pypdf import PdfReader
from ground_wait import ground_wait
from test_recording_report import analyse


class GroundWaitingTests(TestCase):
    def measure(self, times, *, limit=1., window=None, fresh=False, **fields):
        frame = pd.DataFrame(dict(timestamp_server_ms=times, **fields))
        return ground_wait(frame, dict(limit_s=limit, window=window, fresh=fresh, basis="manual"), False)

    def test_cutoffs_and_clipping(self):
        data=[0,400,4400,4800]
        full=self.measure(data)
        self.assertEqual((full["count"],full["excess_s"],full["longest_excess_s"]),(1,3,3))
        self.assertEqual(full["episodes"],[(1.4,4.4)])
        self.assertAlmostEqual(full["percent"],62.5)
        cut=self.measure(data,window=[2,4])
        self.assertEqual((cut["episodes"],cut["excess_s"],cut["peak_s"]),([(2.,4.)],2,3.6))
        self.assertEqual(self.measure([0,1000,2000])["count"],0)
        self.assertIsNone(self.measure(data,limit=None)["count"])
        self.assertEqual(self.measure(data,limit=None)["peak_at_s"],4.4)

    def test_missing_coverage(self):
        item=self.measure([1000,2000,7000,9000],window=[-1,9],ground_segment_id=[1,1,2,2])
        self.assertEqual((item["unknown_s"],item["covered_s"],item["excess_s"]),(7,3,1))
        self.assertAlmostEqual(item["percent"],100/3)
        self.assertIsNone(self.measure([0,500],window=[1,4])["count"])
        self.assertIn("error",self.measure([0,np.nan,2]))

    def test_stale_and_duplicate_messages(self):
        fields=dict(seq_id=[8,10,9,10,11])
        times=[0,400,800,1200,2000]
        self.assertEqual(self.measure(times,**fields)["count"],0)
        item=self.measure(times,fresh=True,**fields)
        self.assertEqual((item["ignored_in_file"],item["count"],item["peak_s"]),(2,1,1.6))
        self.assertAlmostEqual(item["excess_s"],0.6)

    def test_retired_assumptions_in_saved_missions(self):
        from mission_file import read_mission
        key = "gw_" + "a" * 64 + "_basis"
        fields = {"sail_data_origin": "training", key: "demo", "zone_gap_mode_operating": "demo",
                  "radio_interval_mode": "overview", "mission_objective": "survey"}
        restored, _ = read_mission(json.dumps(dict(format="uspace-c2-mission", version=1, fields=fields)).encode())
        self.assertEqual(restored, {**fields, "sail_data_origin": "unknown", key: "unknown",
                                    "zone_gap_mode_operating": "unknown", "radio_interval_mode": "off"})

    def test_receiver_only_export(self):
        csv=b"timestamp_server_ms\n1000\n1400\n5400\n5800\n"
        digest=hashlib.sha256(csv).hexdigest()
        fields={"lang_select":"English","gw_"+digest+"_basis":"manual", "gw_"+digest+"_limit":1.0,
                "gw_"+digest+"_scope":"segment","gw_"+digest+"_start":2.,"gw_"+digest+"_end":4.}
        mission=json.dumps(dict(format="uspace-c2-mission",version=1,fields=fields)).encode()
        result=analyse("ground.csv",csv,mission)
        wait=result["report"]["ground_wait"]
        self.assertEqual((wait["percent"], wait["excess_s"], wait["peak_s"]),(100,2.,3.6))
        self.assertNotIn("metrics", result["report"])
        pdf=PdfReader(BytesIO(result["pdf"]))
        pages = [(" ".join(page.extract_text().split()), bool(page.images)) for page in pdf.pages]
        self.assertTrue(any("Waiting for ground updates" in text for text, _ in pages))
        self.assertTrue(any("Blue shows elapsed time" in text and has_image for text, has_image in pages))

    def test_packet_export(self):
        frame=pd.DataFrame(dict(seq_id=np.arange(301),timestamp_board_ms=np.arange(301)*400))
        for buffered in (False,True):
            arrivals=np.arange(301)*400+60
            if buffered:
                arrivals[100:110]=arrivals[109]+np.arange(10)
            frame["timestamp_server_ms"]=arrivals
            frame["data_origin"]="synthetic"
            csv=frame.to_csv(index=False).encode()
            digest=hashlib.sha256(csv).hexdigest()
            mission=json.dumps(dict(format="uspace-c2-mission",version=1,fields={
                "gw_"+digest+"_basis":"manual", "gw_"+digest+"_limit":1.0})).encode()
            result=analyse("synthetic_wait.csv",csv,mission,True)
            report=result["report"]
            wait=report["ground_wait"]
            self.assertEqual((wait["covered_s"],wait["count"],wait["excess_s"],wait["percent"]),
                             (120,1,3,2.5) if buffered else (120,0,0,0))
            self.assertEqual(report["metrics"]["l_p95_ms"],1)
            pdf=PdfReader(BytesIO(result["pdf"]))
            pages = [(" ".join(page.extract_text().split()), bool(page.images)) for page in pdf.pages]
            self.assertIn("Перевірка телеметрії", pages[0][0])
            self.assertIn("Час понад межу " + ("3 с" if buffered else "0 с"), pages[0][0])
            self.assertTrue(any("Очікування оновлень на землі" in text for text, _ in pages))
            self.assertTrue(any("Синя лінія" in text and has_image for text, has_image in pages))
