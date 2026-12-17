"""Printable operator summary built from the same evidence as the JSON report."""
from report_language import glossary, typography, verdict_text
from io import BytesIO
from pathlib import Path
import json
import hashlib
from pypdf import PdfWriter
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image, ImageDraw
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Flowable
import config
from packet_diagnostics import delay_advice, diagnostic_rows, event_note, phase_rows
from packet_simulation import histogram_axes, histogram_markers, histogram_range, simulation_caption, placement_caption
import streamlit as st
from mission_summary import ROW_COLOURS, ROW_NAMES, report_row_role, criterion_rows, radio_state_rows, report_sections, review_rows
from radio_report import radio_scope, sampling_check_text
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


from ground_wait import wait_rows, chart_note
from zone_conditions import compare_gap


def assessment_overview(report, ua):
    """Keep the technical checks and the evidence for the operator's question separate."""
    def tr(uk, en):
        return uk if ua else en

    def number(value):
        text = f"{value:.3f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") if ua else text

    mission = report["evidence_context"]["mission"]
    commands = mission.get("command_rows")
    requirements = mission["sora"].get("mission_requirements", [])
    topic = requirements[0]["id"] if requirements else None
    question = mission.get("c2_question")
    waiting = report.get("ground_wait") or {}
    gates = [item for item in report.get("requirements", []) if item["role"] == "gate"]
    data, answer = [], []
    title = tr("Перевірка телеметрії", "Telemetry checks")
    if gates:
        passed = sum(item["verdict"] == "PASS" for item in gates)
        data.append((tr("Критерії для запису", "Recording criteria"),
                     f"{verdict_text(report['status'], ua, summary=True)} · " + tr(f"{passed} із {len(gates)}", f"{passed} of {len(gates)} met")))
        for item in gates:
            latency = item["id"] == "C2-LAT-001"
            if not latency and item["verdict"] == "PASS":
                continue
            _, (_, value, limit, verdict) = criterion_rows([item], ua)
            label = tr("L₉₅ додаткової затримки", "L₉₅ excess delay") if latency else item["measurement"]
            data.append((label, tr(f"{value} · допустиме значення {limit} · {verdict}", f"{value}, limit {limit} · {verdict}")))
        events = report.get("excess_delay_events") or {}
        if "max_delay_ms" in events:
            unit = tr("мс", "ms")
            data.append((tr("L₉₉ і максимум", "L₉₉ and maximum"),
                         f"{number(events['l_p99_ms'])} {unit} / {number(events['max_delay_ms'])} {unit} · "
                         + tr("понад межу", "above limit") + f" {events['count']}/{events['n']}"))
        data.append((tr("Підстава", "Basis"), tr(
            "Для телеметрії використано межі з параметрів перевірки. Підставу вибору кожної межі наведено у звіті.",
            "The calculation settings define these thresholds. Sources are listed with each indicator.")))
        for reason in report.get("quality_reasons", []):
            data.append((tr("Обмеження", "Limitation"), reason))
    else:
        title = tr("Дані для перевірки", "Evidence available")
        if report.get("report_type") == "ground":
            evidence = tr("Час приймання повідомлень на землі", "Ground reception timestamps")
        elif "states" in report:
            evidence = tr("Позначки станів борту й наземної станції", "Recorded airborne and ground states")
        elif report.get("receiver_rows"):
            evidence = tr("Стан приймача за бортовим записом", "Receiver state from the onboard recording")
        else:
            evidence = tr("Картка місії без файлу даних", "Mission card only")
        data.append((tr("Джерело", "Source"), evidence))
        data.append((tr("Телеметрія", "Telemetry"), tr(
            "Чотири показники потоку за цими даними не розраховано.",
            "The four packet indicators were not calculated from this evidence.")))

    if commands:
        answer.extend((uk if ua else en, value) for uk, en, value in commands
                      if en != "Issue and execution timestamps")
    elif topic in (None, "updates") and waiting.get("limit_s") is not None and waiting.get("peak_s") is not None:
        unit = tr(" с", " s")
        answer.append((tr("Найдовше очікування", "Longest wait"), number(waiting["peak_s"]) + unit))
        answer.append((tr("Допустимий час", "Waiting limit"),
                       number(waiting["limit_s"]) + unit + " · " + str(waiting.get("basis") or tr("джерело не вказано", "source unspecified"))))
        if waiting.get("excess_s") is not None:
            answer.append((tr("Час понад межу", "Time over limit"), number(waiting["excess_s"]) + unit))
        if waiting.get("unknown_s"):
            answer.append((tr("Поза спостереженням", "Unobserved time"), number(waiting["unknown_s"]) + unit))
        answer.append((tr("Що перевірити", "Next check"), tr(
            "Зіставте час очікування з етапом польоту, для якого обрано межу.",
            "Match the observed wait to the flight phase covered by the limit.")))
    elif not topic and report.get("excess_delay_events"):
        events = report["excess_delay_events"]
        count, total, limit = events["count"], events["n"], number(events["threshold_ms"])
        answer.append((tr("Окремі повідомлення", "Individual messages"),
                       tr(f"Затримка понад {limit} мс у {count} із {total}.",
                          f"{count} of {total} exceeded {limit} ms.")))
        if count:
            answer.append((tr("Найдовша серія", "Longest run"),
                           tr("Повідомлень поспіль", "Consecutive messages") + f" · {events['longest_run']}"))
        if report.get("max_reception_gap_s") is not None:
            answer.append((tr("Найдовша пауза на землі", "Longest arrival gap"),
                           number(report["max_reception_gap_s"]) + tr(" с", " s")))
        phase = report.get("phase_comparison") or {}
        if "local" in phase and "reference" in phase:
            local, ref = (number(phase[k]["p95_ms"]) for k in ("local", "reference"))
            answer.append((tr("L₉₅ для вибраних повідомлень", "Selected messages, L₉₅"), tr(
                f"{local} мс за базовим рівнем цієї ділянки, {ref} мс за рівнем контрольної ділянки.",
                f"{local} ms with the local baseline, {ref} ms with the reference baseline.")))
        answer.append((tr("Що перевірити", "Next check"), tr(
            "Звірте інтервали між надходженнями з часом дії пілота. Для перевірки команди або попередження потрібні окремі мітки.",
            "Relate the gaps to the pilot’s task. Commands and alerts require separate event timestamps.")))
    else:
        # Reuse the full report's decision, including any missing evidence and next step.
        details = operator_summary_groups(report, ua)[0][1]
        keep = {tr(*pair) for pair in [
            ("Пріоритетна властивість", "Priority property"), ("Що відомо", "What is known"),
            ("Чого бракує", "Missing information"), ("Перша дія", "First action"),
            ("Що відомо про приймач", "What is known about the receiver"),
            ("За записом реєстратора", "Recorder observations")]}
        answer = [(label, value) for label, value in details if label in keep]
        if not answer and waiting:
            answer = [(tr("Очікування", "Waiting time"), waiting.get("error") or
                       tr("Задайте межу очікування для цієї ділянки.", "Set a waiting limit for this segment."))]
    if not topic and not commands and gates:
        answer.append((tr("Межі висновку", "Scope"), tr("Результат стосується завантаженого запису та заданих умов перевірки.", "The result applies to this recording and the selected test settings.")))
    if not question:
        question = tr("Запитання у картці місії не зазначено.", "No question specified in the mission card.")
    return question, [(title, data), (tr("Відповідь на запитання оператора", "Answer to the operator’s question"), answer)]


def operator_summary_groups(report, ua):
    def tr(uk, en):
        return uk if ua else en

    mission = report["evidence_context"]["mission"]
    sora = mission["sora"]
    groups = []
    def group(uk, en):
        rows = []
        groups.append((tr(uk, en), rows))
        return rows
    rows = group("Місія та питання оператора", "Mission and operator question")
    def add(uk, en, text):
        if text:
            rows.append((tr(uk, en), text))

    add("Мета операції", "Operation objective", mission.get("objective"))
    add("Питання оператора", "Operator question", mission.get("c2_question"))
    timing = report["evidence_context"].get("pilot_timing")
    requirements = sora.get("mission_requirements", [])
    if mission.get("command_rows"):
        add("Пріоритетна властивість", "Priority property",
            tr("Час від команди пілота до виконання на борту", "Pilot command to onboard execution time"))
        rows.extend((tr(uk, en), value) for uk, en, value in mission["command_rows"])
    elif requirements:
        primary = requirements[0]
        topic = primary["id"]
        record = report["evidence_context"]["recording"]
        gap_text = None
        answer = primary.get("finding")
        action = next(iter(primary.get("actions", [])), None)
        if topic == "monitor":
            if record.get("alert_elapsed_ms") is None or not record.get("pilot_observation_reference"):
                answer = sora.get("pilot_indication")
                if answer:
                    answer = tr("Відомості оператора – ", "Description supplied by the operator: ") + answer
                gap_text = tr("За цими даними не можна визначити, коли на пульті з’явилося попередження. Потрібні мітки контрольної події та появи індикації.", "Timely indication during this session has not been established. The event and controller alert times are needed.")
                if sora.get("alert_limit_ms") is None or not sora.get("alert_limit_source"):
                    gap_text += tr(" Для оцінки своєчасності бракує також обґрунтованої межі часу.", " A documented time limit is also needed to assess timeliness.")
                action = tr("Зіставте контрольну подію з появою попередження на записі пульта за спільною часовою шкалою.", "Match the reference event to the alert on the controller recording using a common time base.")
            elif timing:
                answer = timing["evidence"]
                action = timing["next_action"]
        elif topic == "receiver" and report.get("receiver_rows"):
            observations = dict(report["receiver_rows"])
            answer = observations.get(tr("Спостереження RX", "RX observation"))
            action = observations.get(tr("Наступна дія", "Next action"))
        elif topic == "receiver":
            answer = None
            gap_text = tr("Для оцінки приймання на борту потрібні бортові спостереження RX.", "Onboard RX observations are needed to assess command reception.")
            action = tr("Збережіть запис контролера з індикаторами приймача та мітками часу потрібного проходу.", "Obtain the controller recording with receiver indicators and timestamps for the relevant pass.")
        elif topic == "updates" and report.get("ground_wait"):
            info = report["ground_wait"]
            if info.get("peak_s") is not None:
                answer = tr(f"Найдовше очікування на оціненій ділянці – {info['peak_s']:g} с.",
                            f"Maximum wait in the assessed window: {info['peak_s']:g} s.")
                if info["limit_s"] is None:
                    gap_text = tr("Межу очікування ще не вказано.","Waiting-time limit missing.")
                    action = tr("Укажіть межу з методики цієї ділянки.","Supply the limit from this segment’s test procedure.")
                else:
                    gap_text = None
                    action = tr("Звірте межу й охоплення з методикою цієї ділянки.","Check coverage and threshold against the segment test procedure.")
            else:
                answer = None
                gap_text = info.get("error") or tr("Оцінене вікно не охоплено записом.","No observed coverage in this window.")
                action = tr("Перевірте часові мітки та межі запису.","Check the timestamps and recording boundaries.")
        elif topic == "updates" and report.get("max_reception_gap_s") is None:
            answer = None
            gap_text = tr("Інтервал між наземними прийманнями для цього потоку невідомий.", "The ground arrival interval is unknown for this stream.")
            action = tr("Збережіть запис наземної станції з часом приймання повідомлень одного типу й джерела.", "Obtain a ground recording with arrival times for one message type and source.")
        elif topic == "updates":
            gap = report["max_reception_gap_s"]
            answer = tr(f"Найдовший інтервал між прийманнями у записі – {gap:g} с.", f"Longest recorded arrival interval: {gap:g} s.")
            gap_text = tr("У перевірці інтервалу відсутнє порівняння з межею, обґрунтованою для цієї ділянки.", "This interval has yet to be compared with a justified limit for this segment.")
            action = tr("Зіставте інтервал із допустимою паузою для цього етапу. Для оцінки відображення позиції додайте запис наземної станції.", "Compare it with the allowable gap for this phase. For displayed position updates, also supply a station screen recording.")
            local = compare_gap(mission.get("zone_conditions", {}), gap, ua)
            if local:
                answer += " " + " ".join(value for _, value in local)
                gap_text = None
                action = tr("Звірте джерело та охоплення запису.", "Verify the source and recording scope.")
        add("Пріоритетна властивість", "Priority property", primary.get("title"))
        add("Що відомо", "What is known", answer)
        add("Чого бракує", "Missing information", gap_text)
        add("Перша дія", "First action", action)
    elif report.get("report_type") == "ground":
        for name,value in wait_rows(report["ground_wait"], ua)[:3]:
            rows.append((name,value))
    elif (report.get("ground_wait") or {}).get("limit_s") is not None:
        add("Наступна перевірка", "Next check", tr("Звірте час перевищення з подіями на вибраній ділянці.", "Match the excess wait to the events on this segment."))
    elif report.get("receiver_rows"):
        observations = dict(report["receiver_rows"])
        add("Що відомо про приймач", "What is known about the receiver", observations.get(tr("Спостереження RX", "RX observation")))
        add("Перша дія", "First action", observations.get(tr("Наступна дія", "Next action")))
    else:
        add("Чого бракує", "Missing information", tr("У картці не вказано, яку характеристику зв’язку потрібно перевірити.", "A C2 property has yet to be selected for this mission."))
        add("Перша дія", "First action", tr("Оберіть у картці вимогу, яка відповідає питанню оператора.", "Select the requirement that addresses the operator’s question."))
    delay_gate = next((item for item in report.get("requirements", []) if item["id"] == "C2-LAT-001"), None)
    if delay_gate:
        _, (_, measured, limit, verdict) = criterion_rows([delay_gate], ua)
        add("L₉₅ додаткової затримки", "L₉₅ excess delay", f"{measured} · {limit} · {verdict}")
        add("Результат перевірки даних", "Recording check result", verdict_text(report.get("status"), ua, summary=True))
    if check := report.get("sampling_check"):
        add("Найдовший інтервал реєстрації станів", "Longest status sampling interval", sampling_check_text(check, ua))
    timing_plot = report.get("radio_plot")
    if timing_plot:
        mc = report.get("radio_monte_carlo", {})
        value = (f"{timing_plot['different_runs']} періодів різних позначок, разом {timing_plot['different_seconds']:.3f} с. "
                 f"Найдовша пауза реєстратора {report['max_sampling_interval_s']:g} с."
                 if ua else f"{timing_plot['different_runs']} periods with different labels, totalling {timing_plot['different_seconds']:.3f} s. "
                 f"Longest recorder gap {report['max_sampling_interval_s']:g} s.")
        if mc.get("samples"):
            value += (f" Медіанна частка track/track у {mc['window_s']}-секундних вікнах: {mc['median_pct']:.1f} %."
                      if ua else f" Median track/track share in {mc['window_s']}-second windows: {mc['median_pct']:.1f}%.")
        add("За записом реєстратора", "Recorder observations", value)
    phase = report.get("phase_comparison")
    if phase and "local" in phase:
        unit = tr("мс", "ms")
        add("L₉₅ на оцінюваній ділянці", "L₉₅ on the assessed segment",
            tr("Місцева база", "Local baseline") + f" · {phase['local']['p95_ms']:g} {unit}. " +
            tr("Контрольна база", "Reference baseline") + f" · {phase['reference']['p95_ms']:g} {unit}.")
    if report.get("longest_missing_sequence_run") is not None:
        add("Найдовша серія пропущених номерів", "Longest run of missing sequence numbers",
            str(report["longest_missing_sequence_run"]))
    waiting = report.get("ground_wait", {})
    if waiting.get("count") is not None:
        add("Очікування понад межу","Time waiting over limit",
            (f"{waiting['excess_s']:g} с · {waiting['count']} епіз. · межа {waiting['limit_s']:g} с" if ua else
             f"{waiting['excess_s']:g} s · {waiting['count']} episodes · limit {waiting['limit_s']:g} s"))
    rows = group("Що встановлено за записаними даними", "What the recording shows")
    if report.get("report_type") == "blackbox":
        rows.extend(report["receiver_rows"])
    elif report.get("report_type") == "mission_documents":
        add("Дані зв’язку", "Link recording", tr("Файл даних не завантажено. Висновок сформовано за даними картки та наведеними посиланнями.", "No recording uploaded. This summary uses mission inputs and cited references."))
    elif report.get("report_type") == "ground":
        add("Запис приймання","Ground recording",report["dataset_name"])
    elif "states" in report:
        add("Дані зв’язку", "Link recording", report["dataset_name"] + " · " + radio_scope(report, ua))
    else:
        gates = [r for r in report["requirements"] if r["role"] == "gate"]
        passed = sum(r["verdict"] == "PASS" for r in gates)
        add("Обчислено за даними файла CSV", "Measured by the app from CSV", f"{verdict_text(report['status'], ua, summary=True)} · {passed}/{len(gates)}")
        add("Запис", "Recording", (report.get("recording_summary") or [report["dataset_name"]])[0])
        for row in gates:
            if row["id"] == "C2-LAT-001" or row["verdict"] != "PASS":
                _, (_, value, limit, verdict) = criterion_rows([row], ua)
                text = f"{value} · " + tr("поріг ", "threshold ") + limit + f" · {verdict}"
                if row["id"] == "C2-LAT-001" and row["verdict"] == "FAIL":
                    delta = row["value"] - row["limit"]
                    text += tr(f" · перевищення {delta:g} мс", f" · exceeds limit by {delta:g} ms")
                add(row["measurement"], row["measurement"], text)
        for reason in report.get("quality_reasons", []):
            add("Обмеження оцінки", "Assessment limitation", reason)
        add("Перерва у записі", "Recording gap", report.get("gap_summary"))
    local_gap = compare_gap(mission.get("zone_conditions", {}), report.get("max_reception_gap_s"), ua)
    if local_gap:
        rows = group("Максимальна пауза · умови зони за даними оператора","Maximum gap · operator-sourced zone conditions")
        rows.extend(local_gap)
    for requirement in requirements:
        topic = requirement["title"] or tr("Власна вимога", "Operator requirement")
        rows = group(topic, topic)
        add("Наявні матеріали", "Available evidence",
            "\n".join(requirement.get("evidence", [])) or tr("Матеріали ще не вказано.", "No evidence cited yet."))
        add("Наступні дії", "Next actions", "\n".join("• " + action for action in requirement.get("actions", [])))
    if not requirements:
        add("Наступна дія", "Next action", tr("Вкажіть, яку вимогу до C2 потрібно обґрунтувати для операції.", "Identify the C2 requirement to substantiate for this operation."))
    if timing:
        rows = group("Індикація на пульті", "Controller indication")
        add("Дані для порівняння", "Comparison evidence", timing["evidence"])
        if timing["next_action"].startswith(("Для порівняння додайте", "For a comparison, add")):
            add("Чого бракує", "Missing information", timing["next_action"])
        else:
            add("Перевірка часу", "Timing check", timing["next_action"])
    rows = group("Основа оцінки місії", "Mission assessment basis")
    add("Основа оцінки", "Assessment basis", " · ".join(sora.get("basis_notes", [])[:2]))
    if sora.get("sail"):
        origin = tr("введено оператором", "operator entry") if sora["input_mode"] == "manual" else tr("за розрахунком", "calculated")
        add("Рівень для C2", "Level used for C2", f"SAIL {sora['sail']} ({origin}) · OSO №06 · {sora['oso06_required_robustness']}")
    if sora.get("sail") and sora.get("operator_sail") and sora.get("calculated_sail") and sora["operator_sail"] != sora["calculated_sail"] and sora["input_mode"] == "manual":
        add("Розбіжність SAIL", "SAIL discrepancy",
            tr("Розраховано", "Calculated") + " SAIL " + sora["calculated_sail"] + " · " +
            tr("оператор обрав", "operator selected") + " SAIL " + sora["operator_sail"])
        add("Підстава зі слів оператора", "Operator-stated basis", sora.get("override_reason") or tr("Звірте оцінку операції та вкажіть документ і пункт.", "Check the operational assessment and cite its document and section."))
    for step in sora.get("calculation_steps", []):
        add("Для розрахунку SAIL", "For calculated SAIL", step["text"])
    return [(title, entries) for title, entries in groups if entries]


def operator_summary(report, ua):
    return [(f"{title} · {label}" if label in ("Наявні матеріали", "Наступні дії", "Available evidence", "Next actions") else label, value)
            for title, rows in operator_summary_groups(report, ua) for label, value in rows]


def weight_chart(scores, ua):
    chart = Drawing(508, 120)
    for i, (label, score) in enumerate(zip(("A", "C", "f_L", "I"), scores)):
        y = 91 - 23*i
        chart.add(String(16,y,label,fontName="ReportText",fontSize=10))
        chart.add(Rect(46,y-1,370,10,fillColor=colors.HexColor("#EBF0F4"),strokeColor=None))
        chart.add(Rect(46,y-1,3.7*score,10,fillColor=colors.HexColor("#355F86"),strokeColor=None))
        chart.add(String(428,y,f"{score:.2f}",fontName="ReportText",fontSize=10))
    chart.add(String(46,4,"R_C2, бали (0–100)" if ua else "R_C2, points (0-100)",fontName="ReportText",fontSize=9))
    return chart


def position_chart(positions, ua):
    left, bottom, w, h = 67, 29, 382, 112
    drawing = Drawing(508, 166)
    coords = np.asarray(positions)
    lat, lon = coords[:, 0], coords[:, 1]
    mask = np.isfinite(lat) & np.isfinite(lon) & (abs(lat) <= 90) & (abs(lon) <= 180)
    if not mask.any():
        return None
    lat, lon = lat[mask], lon[mask]
    def scale(v, size):
        lo, hi = v.min(), v.max()
        return np.full(len(v), size/2) if lo == hi else (v-lo)/(hi-lo)*(size-1)
    bitmap = Image.new("RGB", (w*3, h*3), "white")
    pen = ImageDraw.Draw(bitmap)
    for x, y in zip(scale(lon, w*3), h*3-1-scale(lat, h*3)):
        pen.ellipse((x-1,y-1,x+1,y+1),fill="#355F86")
    from reportlab.graphics.shapes import Image as VectorImage
    drawing.add(VectorImage(left, bottom, w, h, bitmap))
    drawing.add(Rect(left,bottom,w,h,fillColor=None,strokeColor=colors.grey,strokeWidth=.4))
    for x,y,txt,anchor in [(left,bottom-12,f"{lon.min():.6f}","start"),
                           (left+w,bottom-12,f"{lon.max():.6f}","end"),
                           (left-3,bottom,f"{lat.min():.6f}","end"),
                           (left-3,bottom+h-5,f"{lat.max():.6f}","end"),
                           (left+w/2,2,"Довгота, °" if ua else "Longitude (°)","middle"),
                           (left,bottom+h+8,"Широта, °" if ua else "Latitude (°)","start")]:
        drawing.add(String(x,y,txt,fontName="ReportText",fontSize=9,textAnchor=anchor))
    return drawing


def radio_chart(edges, values, x_title, y_title, colour, top=None, marker=None):
    """Draw adjacent numeric bins on a linear scale using printable vector shapes."""
    left, bottom, width, height = 38, 30, 442, 70
    chart = Drawing(508, 121)
    ink, grid = colors.HexColor("#243747"), colors.HexColor("#D1DAE1")
    ymax = top or max((v for v in values if v is not None), default=0) or 1
    def label(x, y, text, align="start"):
        chart.add(String(x, y, text, fontName="ReportText", fontSize=9, fillColor=ink, textAnchor=align))
    def xpos(v):
        return left + width * (v - edges[0]) / (edges[-1] - edges[0])
    for f in (0, .5, 1):
        y = bottom + height*f
        chart.add(Line(left, y, left+width, y, strokeColor=grid, strokeWidth=.6))
        label(left-4, y-3, f"{f*ymax:.3g}", "end")
    for a, b, v in zip(edges, edges[1:], values):
        if v is not None and v > 0:
            chart.add(Rect(xpos(a), bottom, max(.01, xpos(b)-xpos(a)-.25), height*v/ymax,
                           fillColor=colors.HexColor(colour), strokeColor=None))
    for f in (0, .25, .5, .75, 1):
        x=edges[0]+f*(edges[-1]-edges[0])
        label(xpos(x), bottom-12, f"{x:.4g}", "middle")
    label(left, bottom+height+8, y_title)
    label(left+width/2, 3, x_title, "middle")
    if marker is not None:
        chart.add(Line(xpos(marker), bottom, xpos(marker), bottom+height,
                       strokeColor=colors.HexColor("#A13736"), strokeWidth=1, strokeDashArray=[3,2]))
    return chart


class PacketDelayPlot(Flowable):
    """Fixed print resolution for observations, selectable vector text for axes."""
    def __init__(self, seconds, delay, threshold, ua, gap_indices):
        self.gap_indices = gap_indices
        super().__init__()
        self.width, self.height = 497, 151
        self.seconds, self.delay, self.threshold, self.ua = seconds, delay, threshold, ua

    def draw(self):
        canvas = self.canv
        left, bottom, width, height = 38, 34, 449, 96
        duration = self.seconds[-1]
        maximum = max(self.threshold, float(np.max(self.delay))) * 1.08
        canvas.setFont("ReportText", 9)
        canvas.setFillColor(colors.HexColor("#000000"))
        canvas.drawString(left, bottom + height + 8, "Додаткова затримка, мс" if self.ua else "Additional delay, ms")
        canvas.drawCentredString(left + width / 2, 5, "Час від початку запису за бортовим годинником, с" if self.ua else "Elapsed time on aircraft clock, s")
        # Intervals without observations are kept separate from the latency samples.
        scale = 3
        w, h = width * scale, height * scale
        bitmap = Image.new("RGB", (w, h), "white")
        pen = ImageDraw.Draw(bitmap)
        xs = np.rint(self.seconds / duration * (w - 1)).astype(int)
        ys = np.rint((1 - self.delay / maximum) * (h - 1)).astype(int)
        for i in self.gap_indices:
            pen.rectangle((int(xs[i]), 0, int(xs[i+1]), h-1), fill="#D9D9D9")
        for fraction in (0, 0.5, 1):
            y = round((1 - fraction) * (h - 1))
            pen.line((0, y, w-1, y), fill="#A6A6A6")
            canvas.drawRightString(left - 4, bottom + height * fraction - 3, f"{fraction*maximum:.4g}")
        for fraction in (0, 0.25, 0.5, 0.75, 1):
            canvas.drawCentredString(left + width * fraction, bottom - 13, f"{fraction*duration:.4g}")
        limit_y = round((1 - self.threshold / maximum) * (h - 1))
        for x in range(0, w, 24):
            pen.line((x, limit_y, min(x+13, w-1), limit_y), fill="#AD3030", width=3)
        for level in np.unique(np.percentile(self.delay, [95, 99])):
            if level != self.threshold:
                y = round((1 - level / maximum) * (h - 1))
                pen.line((0, y, w-1, y), fill="#6997C4", width=2)
        for x, y in zip(xs, ys):
            pen.ellipse((int(x)-2, int(y)-2, int(x)+2, int(y)+2), fill="#385D8A")
        peak = int(self.delay.argmax())
        x, y = int(xs[peak]), int(ys[peak])
        pen.ellipse((x-6, y-6, x+6, y+6), fill="#BC5800")
        canvas.drawImage(ImageReader(bitmap), left, bottom, width, height)


class SimulationHistogram(Flowable):
    def __init__(self, mc, ua):
        super().__init__()
        self.width, self.height = 497, 214
        self.mc, self.ua = mc, ua

    def draw(self):
        c, mc, ua = self.canv, self.mc, self.ua
        counts, edges = mc["bin_counts"], mc["bin_edges"]
        xticks, dy, ymax = histogram_axes(mc)
        x, y, w, h = 34, 62, 447, 95
        lo, hi = histogram_range(mc)
        def position(value):
            return x + w * (value - lo) / (hi - lo)

        c.setFont("ReportText", 9)
        c.setFillColor(colors.HexColor("#000000"))
        c.drawString(x, y+h+18, "Кількість симуляцій" if ua else "Simulation count")
        c.setStrokeColor(colors.HexColor("#D9D9D9"))
        c.setLineWidth(0.5)
        for tick in range(0, ymax+1, dy):
            height = y + h*tick/ymax
            c.line(x, height, x+w, height)
            c.drawRightString(x-4, height-3, str(tick))
        sparse = sum(n > 0 for n in counts) <= 5
        for i, count in enumerate(counts):
            if count:
                left, right = position(edges[i]), position(edges[i+1])
                height = h*count/ymax
                c.setFillColor(colors.HexColor("#B8CCE4"))
                c.rect(left, y, right-left, height, stroke=0, fill=1)
                if sparse:
                    c.setFillColor(colors.HexColor("#000000"))
                    c.drawCentredString((left+right)/2, y+height+4, str(count))
        c.setFillColor(colors.HexColor("#000000"))
        for tick in xticks:
            c.drawCentredString(position(tick), y-12, f"{tick:g}")
        c.drawCentredString(x+w/2, y-24, "R_C2, бали" if ua else "R_C2, points")
        for idx, (label, value, colour, dash, bottom, top) in enumerate(histogram_markers(mc, ua)):
            c.setStrokeColor(colors.HexColor(colour))
            c.setLineWidth(1.2)
            c.setDash({"dot": [1, 2], "dash": [4, 2], "solid": []}[dash])
            pos = position(value)
            c.line(pos, y+h*bottom, pos, y+h*top)
            legend_x, legend_y = x + idx*w/5, y+h+37
            c.line(legend_x, legend_y, legend_x+12, legend_y)
            c.setFillColor(colors.HexColor("#000000"))
            c.drawString(legend_x+15, legend_y-3, f"{label} {value:.2f}")
        c.setDash()
        labels = (("Середнє моделі", "Медіана моделі", "Центральні 95 % симуляцій") if ua else
                  ("Model mean", "Model median", "Central 95% of simulations"))
        values = (f"{mc['mean_pct']:.2f}", f"{mc['median_pct']:.2f}", f"{mc['p025_pct']:.2f}–{mc['p975_pct']:.2f}")
        for i, (label, value) in enumerate(zip(labels, values)):
            c.setFont("ReportText", 9)
            c.drawString(x+i*147, 23, label)
            c.setFont("ReportBold", 13)
            c.drawString(x+i*147, 6, value)


class PacketRadar(Flowable):
    def __init__(self, results, ua):
        super().__init__()
        self.width, self.height = 497, 207
        self.values, self.targets = config.packet_radar_profile(results)
        self.labels = config.TRANSLATIONS["Українська" if ua else "English"]
        self.ua = ua

    def draw(self):
        c = self.canv
        x, y, radius = 158, 100, 78
        directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]
        def polygon(values):
            points = [(x + radius * dx * v / 100, y + radius * dy * v / 100)
                      for (dx, dy), v in zip(directions, values)]
            path = c.beginPath()
            path.moveTo(*points[0])
            for point in points[1:]:
                path.lineTo(*point)
            path.close()
            return path

        blue, red = colors.HexColor("#385D8A"), colors.HexColor("#FF0000")
        c.setFillColor(colors.HexColor("#DBE5F1"))
        c.drawPath(polygon(self.values), stroke=0, fill=1)
        c.setLineWidth(0.5)
        c.setStrokeColor(colors.HexColor("#808080"))
        for step in range(1, 6):
            c.circle(x, y, radius * step / 5)
        for dx, dy in directions:
            c.line(x, y, x + radius * dx, y + radius * dy)

        c.setLineWidth(1.4)
        for values, colour, dash, size, legend_y in (
            (self.values, blue, [], 2.6, 135),
            (self.targets, red, [4, 3], 1.6, 118),
        ):
            c.setStrokeColor(colour)
            c.setFillColor(colour)
            c.setDash(dash)
            c.drawPath(polygon(values))
            c.line(356, legend_y, 380, legend_y)
            c.setDash()
            c.circle(368, legend_y, size, stroke=0, fill=1)
            for (dx, dy), value in zip(directions, values):
                c.circle(x + radius * dx * value / 100, y + radius * dy * value / 100,
                         size, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#000000"))
        c.setFont("ReportText", 9)
        c.drawString(386, 132, self.labels["current_board"])
        c.drawString(386, 115, "Інженерні цілі" if self.ua else "Engineering targets")
        a, b, l, i = self.labels["radar_categories"]
        c.drawString(x + radius + 5, y, a)
        c.drawCentredString(x, y + radius + 7, b)
        c.drawRightString(x - radius - 5, y, l)
        c.drawCentredString(x, y - radius - 12, i)
        c.setFont("ReportText", 7)
        for tick in (0, 20, 40, 60, 80, 100):
            c.drawCentredString(x + radius * tick / 100, y - 9, str(tick))


def build_pdf(report, ua, packet_results=None, source_csv=None):
    def tr(uk, en):
        return uk if ua else en

    for folder, regular, bold in (
        ("C:/Windows/Fonts", "calibri.ttf", "calibrib.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf"),
    ):
        if all((Path(folder) / f).is_file() for f in (regular, bold)):
            pdfmetrics.registerFont(TTFont("ReportText", str(Path(folder) / regular)))
            pdfmetrics.registerFont(TTFont("ReportBold", str(Path(folder) / bold)))
            break
    else:
        raise FileNotFoundError("Calibri / Arial / DejaVu Sans")

    buf = BytesIO()
    title = tr("Перевірка каналу зв’язку для керування та обміну даними (C2)", "Command and control link assessment")
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=50, bottomMargin=40,
                            title=title, author="U-space C2 Validator")
    story = []
    unknown = tr("Поки невідомо", "Unknown")
    displayed = []
    def para(value, size=11, color="#000000", bold=False):
        if ua and value is not None:
            displayed.append(str(value))
        style = ParagraphStyle("body", fontName="ReportBold" if bold else "ReportText", fontSize=size, leading=size * 1.24, textColor=color, keepWithNext=size >= 12)
        return Paragraph(escape(typography(value if value is not None and value != "" else unknown)).replace("\n", "<br/>"), style)

    section_number = 0
    def section(label):
        nonlocal section_number
        section_number += 1
        heading = para(f"{section_number}.  {label}", 12, "#24476A", bold=True)
        story.extend([Spacer(1, 10), heading])

    def make_grid(rows, widths, header=False):
        verdicts = {"PASS", "FAIL", "NOT ASSESSABLE"}
        body = []
        for index, row in enumerate(rows):
            is_header = header and index == 0
            body.append([para(v, 11, "#FFFFFF" if is_header else "#000000",
                              bold=is_header or v in verdicts) for v in row])
        table = Table(body, colWidths=widths, repeatRows=int(header), splitInRow=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("VALIGN",(0,0),(-1,-1),"TOP"), ("BACKGROUND",(0,0),(0,-1),colors.HexColor("#DBE5F1")),
            ("BOX",(0,0),(-1,-1),0.7,colors.HexColor("#000000")),
            ("LINEBELOW",(0,0),(-1,-1),0.4,colors.HexColor("#808080")),
            ("TOPPADDING",(0,0),(-1,-1),3), ("BOTTOMPADDING",(0,0),(-1,-1),3)]))
        if len(widths) == 2 and not header:
            for index, (label, value) in enumerate(rows):
                role = report_row_role(label, value)
                table.setStyle(TableStyle([("BACKGROUND", (0,index), (0 if role == "known" else -1,index), colors.HexColor("#DBE5F1" if role == "known" else ROW_COLOURS[role]))]))
        if header:
            table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#385D8A"))]))
        return table

    def grid(rows, widths, header=False):
        story.append(make_grid(rows, widths, header))

    context = report["evidence_context"]
    mission, rec = context["mission"], context["recording"]
    sora = mission["sora"]
    radio = "states" in report
    documents_only = report.get("report_type") == "mission_documents"
    def fields(rows):
        grid([(tr(uk, en), v) for uk, en, v in rows], [166,342])

    story.append(para(tr("Звіт про перевірку каналу зв’язку для керування та обміну даними (C2)","C2 assessment report"), 14, "#000000", bold=True))
    story.append(para(tr("Матеріали оператора", "Operator evidence") + "  /  " + (tr("Картка місії", "Mission record") if documents_only else report["dataset_name"]), 10, "#000000"))
    if rec.get("data_origin") == "synthetic":
        story.append(para(tr("Синтетичні дані для перевірки програми","Synthetic recording for application testing"), 11, "#000000"))
    question, panels = assessment_overview(report, ua)
    if mission.get("objective"):
        story.extend([Spacer(1, 9), para(mission["objective"], 11, "#222222")])
    story.extend([Spacer(1, 10), para(question, 14, "#24476A", bold=True)])
    for (heading, rows), shade in zip(panels, ("#385D8A", "#385D8A")):
        bar = Table([[para(heading, 12, "#FFFFFF", bold=True)]], colWidths=[508], hAlign="LEFT")
        bar.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor(shade)),
                                 ("TOPPADDING",(0,0),(-1,-1),6), ("BOTTOMPADDING",(0,0),(-1,-1),6)]))
        bar.keepWithNext = True
        story.extend([Spacer(1, 14), bar])
        if rows:
            grid(rows, [158,350])
    story.extend([Spacer(1, 15), para(tr(
        "Оператор перевіряє, чи відповідають умови запису, обладнання та джерело критерію вибраній ділянці польоту. Результат перевірки потоку сам по собі не підтверджує виконання команди або появи попередження.",
        "Check the recording conditions, equipment and criterion source against the selected segment. Telemetry checks alone cannot establish command execution or alert timing."), 10, "#222222"), PageBreak()])
    grid([[tr(*ROW_NAMES[role]), tr("Внесено або виміряно", "Entered or measured") if role == "known" else
           tr("Потрібне уточнення", "Requires clarification") if role == "gap" else tr("Що зробити оператору", "What to do next")]
          for role in ROW_NAMES], [166,342])
    for key, label, rows, notes in report_sections(report, ua):
        if key == "grc":
            story.append(PageBreak())
        section(label)
        for note in notes:
            story.append(para(note))
        if rows:
            fields(rows)
    if not documents_only and report.get("report_type") not in ("blackbox","ground"):
        inputs = report.get("inputs", {})
        story.append(PageBreak())
        if radio:
            section(tr("Стани радіолінії","Radio link states"))
            rows = radio_state_rows(report, ua)
            grid(rows,[125,125,100,158],True)
            timing = report.get("radio_plot")
            seconds_axis = tr("Час від початку запису, с", "Elapsed recorder time (s)")
            def figure(title, chart, caption):
                story.append(KeepTogether([Spacer(1, 8), para(title, 11, bold=True), chart, para(caption, 9)]))
            if timing:
                edges = timing["edges_s"]
                bin_s = edges[1] - edges[0]
                figure(tr("Коли позначки борту й землі різнилися", "When airborne and ground labels differed"),
                       radio_chart(edges, timing["different_pct"], seconds_axis,
                                   tr("Частка часу з різними позначками, %", "Time with different labels (%)"),
                                   "#355F86", top=100),
                       (f"Суміжних періодів розбіжності: {timing['different_runs']}. Сумарно {timing['different_seconds']:.3f} с. "
                        f"Стовпчик – частка часу у відрізку {bin_s:.2f} с. Стан діє до наступної мітки."
                        if ua else f"{timing['different_runs']} periods of differing labels, totalling {timing['different_seconds']:.3f} s. "
                        f"Bars show the time share in each {bin_s:.2f} s bin. Each label is held until the next observation."))
                figure(tr("Інтервали між записами реєстратора", "Recorder sampling intervals"),
                       radio_chart(edges, timing["max_gap_s"], seconds_axis,
                                   tr("Найдовший інтервал у відрізку, с", "Longest interval per bin (s)"), "#446E79"),
                       (f"Найбільший інтервал {report['max_sampling_interval_s']:g} с, медіана {report['median_sampling_interval_s']:g} с. "
                        "Кожен інтервал віднесено до часу його завершення. Порожній відрізок не містить кінцевих міток."
                        if ua else f"Maximum {report['max_sampling_interval_s']:g} s, median {report['median_sampling_interval_s']:g} s. "
                        "Intervals are plotted at their end time. Empty bins contain no interval endpoints."))
            mc = report["radio_monte_carlo"]
            if mc["samples"]:
                figure(tr("Монте-Карло · стани track/track", "Monte Carlo · track/track labels"),
                       radio_chart(mc["bin_edges_pct"], mc["window_counts"],
                                   tr("Частка часу track/track у вікні, %", "Share of window time in track/track (%)"),
                                   tr("Кількість вікон", "Number of windows"), "#355F86", marker=mc["median_pct"]),
                       (f"Пунктир – медіана {mc['median_pct']:.1f} %. Вибрано {mc['samples']} вікон по {mc['window_s']} с "
                        f"з цього запису (seed {mc['seed']}). Вікна можуть перекриватися."
                        if ua else f"Dashed line: median {mc['median_pct']:.1f}%. Sample of {mc['samples']} windows of "
                        f"{mc['window_s']} s from this recording (seed {mc['seed']}). Windows may overlap."))
            story.extend([Spacer(1,10),para(tr("Інтервал віднесено до стану на його початку. Для оцінки затримки й повноти потрібен запис окремих повідомлень із часовими мітками та номерами.",
                                               "Intervals are attributed to their starting state. Assessing delay and completeness requires individual message timestamps and sequence numbers."))])
        else:
            if report.get("delay_rows"):
                labels = (tr("Показник", "Measure"), tr("Значення", "Value"))
                correction = make_grid([labels, *report["delay_rows"]], [356, 152], True)
                story.append(KeepTogether([correction, Spacer(1, 4), para(report["delay_note"], 9), Spacer(1, 5)]))
            elif report.get("delay_summary"):
                story.append(KeepTogether([para(report["delay_summary"]), para(report["delay_note"], 9)]))
            if report.get("reception_gap_summary"):
                story.append(para(report["reception_gap_summary"]))
            if report.get("missing_sequence_run_summary"):
                story.append(para(report["missing_sequence_run_summary"]))
            if report.get("gap_summary"):
                story.append(para(report["gap_summary"]))
            if report.get("excess_delay_events"):
                rows = diagnostic_rows(report["excess_delay_events"], report["max_reception_gap_s"], ua)
                grid([(tr("Додаткова затримка повідомлень", "Excess message delay"), tr("Значення", "Value")), *rows], [225, 283], True)
                events = report["excess_delay_events"]
                if "max_delay_ms" in events:
                    story.append(para(delay_advice(events, report["max_reception_gap_s"], ua), 10))
                story.append(para(event_note(ua), 9))
            if report.get("phase_comparison"):
                story.append(para(tr("Порівняння ділянок одного запису", "Comparison of phases within the recording"), 11, bold=True))
                grid(phase_rows(report["phase_comparison"], ua), [200, 308])
            groups = [(tr("Результати перевірки даних","Primary recording checks"), True),
                      (tr("Довідкові показники","Supplementary indicators"), False)]
            for label, primary in groups:
                items = [r for r in report["requirements"] if (r["role"] == "gate") == primary]
                if not items:
                    continue
                section(label)
                if primary:
                    story.append(para(tr("Тут наведено результати порівняння з межами, заданими для перевірки. Оператор окремо обґрунтовує застосовність цих меж до своєї місії.", "PASS and FAIL compare this recording with engineering test thresholds. C2 evidence for the operation is assessed separately.")))
                if primary and packet_results is not None:
                    board = np.asarray(packet_results["board_time_ms"], dtype=float)
                    delay = np.asarray(packet_results["latencies"], dtype=float)
                    if (len(board) >= 2 and len(board) == len(delay) and np.all(np.isfinite(board))
                            and np.all(np.isfinite(delay)) and np.all(np.diff(board) >= 0) and board[-1] > board[0]):
                        seconds = (board - board[0]) / 1000
                        gap_limit_s = inputs.get("recording_gap_s", config.MIN_OUTAGE_GAP_S)
                        gap_indices = np.flatnonzero(np.diff(board) / 1000 > gap_limit_s)
                        gaps = bool(gap_indices.size)
                        flat = np.all(delay == delay[0])
                        alternating = len(delay) >= 4 and np.array_equal(delay[2:], delay[:-2])
                        compact = not gaps and (flat or alternating) and not np.any(delay > inputs["l_threshold_ms"])
                        if compact:
                            values, counts = np.unique(delay, return_counts=True)
                            unit = tr("мс", "ms")
                            frequencies = ", ".join(f"{v:g} {unit} ({n}/{len(delay)})" for v, n in zip(values, counts))
                            caption = (tr("Постійне значення", "Constant value") if flat else
                                       tr("Два значення чергувалися впродовж запису", "Two values alternated throughout the recording"))
                            caption += f": {frequencies}. "
                            if values[0] == 1:
                                caption += tr("1 мс – нижня межа розрахунку. ", "1 ms is the calculation floor. ")
                        else:
                            caption = tr("Точки – повідомлення, пунктир – межа тесту. ", "Dots are messages; the dashed line marks the test limit. ")
                            if gaps:
                                caption += tr("Сіра смуга – немає записів", "Grey band – no records") + f" (Δt > {gap_limit_s:g} " + tr("с). ", "s). ")
                        caption += (tr("Унікальних номерів / очікуваних повідомлень", "Unique sequence numbers / expected messages") +
                                    f" · {packet_results['unique_count']} / {packet_results['expected_count']}. " +
                                    tr("Сині лінії позначають L₉₅ і L₉₉, помаранчева точка – перший максимум. ", "Blue lines mark L₉₅ and L₉₉, orange marks the first peak. ") +
                                    f"L₉₅ · {packet_results['l_p95']:g} " + tr("мс", "ms") +
                                    tr(". Тестовий поріг L₉₅", ". L₉₅ test threshold") + f" · {inputs['l_threshold_ms']:g} " + tr("мс.", "ms."))
                        story.append(KeepTogether([Spacer(1, 6), para(tr("Затримка повідомлень після корекції базового зсуву", "Message delay after baseline correction"), 11, "#000000", bold=True),
                                                   PacketDelayPlot(seconds, delay, inputs["l_threshold_ms"], ua, gap_indices),
                                                   para(caption, 9), Spacer(1, 7)]))
                    else:
                        story.append(para(tr("Для часового графіка потрібні скінченні значення та послідовні бортові мітки часу.", "The timeline requires finite measurements and ordered aircraft timestamps."), 9))
                if primary and packet_results is not None and all(row["verdict"] in ("PASS", "FAIL") for row in items):
                    labels = config.TRANSLATIONS["Українська" if ua else "English"]
                    story.append(KeepTogether([
                        para(labels["radar_title"], 11, "#000000", bold=True),
                        PacketRadar(packet_results, ua),
                        para(tr("Шкала 0–100. Вісь затримки показує нормовану оцінку f_L. Інженерні цілі стосуються цього тесту.",
                                "Scale 0-100. The delay axis shows the normalised score f_L. Engineering targets apply to this test."), 9),
                    ]))
                rows = criterion_rows(items, ua)
                grid(rows,[271,74,70,93],True)
    if report.get("latency_histogram"):
        hist = report["latency_histogram"]
        story.append(KeepTogether([para(tr("Розподіл додаткової затримки", "Excess delay distribution"), 12, bold=True),
            radio_chart(hist["edges"], hist["counts"], tr("Додаткова затримка, мс", "Excess delay (ms)"),
                        tr("Кількість повідомлень", "Messages"), "#355F86"),
            para(tr("Кількість спостережень у кожному інтервалі затримки.", "Observations per delay bin."), 9)]))
    if report.get("sensitivity"):
        values = report["sensitivity"]
        story.append(KeepTogether([para(tr("Чутливість до вагових коефіцієнтів", "Sensitivity to weighting factors"),12,bold=True),
            weight_chart(values, ua),
            para(tr("До вказаної ваги додано ", "Added to the indicated weight: ") +
                 f"{config.SENSITIVITY_DELTA:g}" + tr(". Ваги повторно нормовано.", ". Weights then renormalised."), 9)]))
        met = report["metrics"]
        grid([(tr("Зважена сума / геометричне середнє / мінімум", "Weighted sum / geometric mean / minimum"),
               " / ".join(f"{met[key]:.2f}" for key in ("R_linear_pct", "R_geom_pct", "R_min_pct")))], [240,268])
    if report.get("control_checks"):
        grid([(tr("Перевірка якості", "Quality check"),tr("Значення", "Value"),tr("Результат", "Result"))] +
             [(row["id"] + " · " + row["measurement"], f"{row['value']:.3g} {row['unit']}", verdict_text("PASS" if row["passed"] else "FAIL", ua)) for row in report["control_checks"]],
             [200,154,154],True)
    positions = (packet_results or {}).get("positions", report.get("positions", []))
    if len(positions):
        drawing = position_chart(positions, ua)
        if drawing is not None:
            story.append(KeepTogether([para(tr("Записані координати", "Recorded positions"), 12, bold=True), drawing,
                para(tr("Точки відповідають координатам із CSV. Пропущені позиції не відновлюються.",
                        "Dots represent positions from the CSV. Missing positions are not interpolated."), 9)]))
    mc = report.get("monte_carlo") or {}
    if mc.get("model") == "packet_tail_delay_v1":
        story.append(KeepTogether([
            para(config.TRANSLATIONS["Українська" if ua else "English"]["monte_carlo_title"], 12, "#000000", bold=True),
            SimulationHistogram(mc, ua), para(simulation_caption(mc, ua), 9),
            *([para(placement_caption(mc, ua), 9)] if "sample_count" in mc else []),
        ]))
    if report.get("reviewer_confirmations"):
        section(tr("Рецензування","Review"))
        rows = review_rows(report, ua)
        fields(rows)
    if waiting := report.get("ground_wait"):
        from base64 import b64decode
        from reportlab.platypus import Image as ReportImage
        section(tr("Очікування оновлень на землі","Waiting for ground updates"))
        grid(wait_rows(waiting, ua), [230,278])
        if "plot" in waiting:
            figure = ReportImage(BytesIO(b64decode(waiting["plot"])), width=495, height=157)
            story.append(KeepTogether([figure,para(chart_note(ua),9)]))
    summary = operator_summary_groups(report, ua)
    decision_title, decision_rows = summary[0]
    section(tr("Матеріали та відкриті питання", "Evidence and open questions"))
    for title, rows in summary[1:]:
        heading = para(title, 11, "#000000", bold=True)
        heading.keepWithNext = 1
        story.extend([Spacer(1, 6), heading])
        grid(rows, [133, 375])
    decision_start = len(story)
    section(tr("Висновок для оператора","Conclusion for the operator"))
    grid(decision_rows, [133, 375])
    story.extend([Spacer(1, 10), para(tr("Дозвіл на операцію розглядає компетентний орган.", "Operational authorisation is assessed by the competent authority."), 9)])
    story[decision_start:] = [KeepTogether(story[decision_start:])]
    if ua:
        terms = glossary("\n".join(displayed))
        if terms:
            story.append(PageBreak())
            story.append(para("Позначення та скорочення", 14, "#24476A", bold=True))
            story.append(Spacer(1, 8))
            grid([("Позначення", "Пояснення"), *terms], [85, 423], header=True)

    def footer(canvas, document):
        left, right = 46, A4[0] - 46
        canvas.setStrokeColor(colors.HexColor("#808080"))
        canvas.setLineWidth(0.6)
        canvas.line(left, A4[1]-38, right, A4[1]-38)
        canvas.line(left, 33, right, 33)
        canvas.setFillColor(colors.HexColor("#000000"))
        canvas.setFont("ReportBold", 9)
        canvas.drawString(left, A4[1]-30, "U-space C2 Validator")
        canvas.setFont("ReportText", 9)
        canvas.drawRightString(right, A4[1]-30, tr("Технічний звіт оператора", "Operator technical report"))
        canvas.drawString(left, 20, tr("Версія програмного забезпечення ", "Application version ") + str(report["tool_version"]))
        canvas.drawRightString(right, 20, tr("Сторінка ", "Page ") + str(document.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    writer = PdfWriter(clone_from=BytesIO(buf.getvalue()))
    writer.add_attachment("evidence.json", json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8"))
    if source_csv is not None and hashlib.sha256(source_csv).hexdigest() == report.get("dataset_hash"):
        writer.add_attachment(Path(report["dataset_name"]).name, source_csv)
    pdf = BytesIO()
    writer.write(pdf)
    return pdf.getvalue()


def pdf_download(report, ua, packet_results=None):
    try:
        uploaded = st.session_state.get(f"csv_uploader_{st.session_state.get('project_epoch', 0)}")
        data = build_pdf(report, ua, packet_results, uploaded.getvalue() if uploaded is not None else None)
    except FileNotFoundError:
        st.error("Для PDF потрібен шрифт Arial або DejaVu Sans." if ua else "PDF export requires Arial or DejaVu Sans.")
        return
    if report.get("dataset_hash") and uploaded is not None:
        st.caption("PDF містить вкладення з вихідним CSV і даними оцінки." if ua else "The PDF includes the original CSV and assessment data as attachments.")
    fingerprint = hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:10]
    limit = (report.get("inputs") or {}).get("l_threshold_ms")
    sampling = (report.get("sampling_check") or {}).get("limit_s")
    suffix = f"_L95-{limit:g}ms" if limit is not None else (f"_interval-{sampling:g}s" if sampling is not None else "")
    st.download_button("Завантажити звіт (PDF)" if ua else "Download report (PDF)", data=data,
                       file_name=f"{Path(report.get('dataset_name', 'mission')).stem}_C2{suffix}_{fingerprint}.pdf", mime="application/pdf",
                       key="download_c2_pdf")
