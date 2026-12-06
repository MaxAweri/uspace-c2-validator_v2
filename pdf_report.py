"""Printable operator summary built from the same evidence as the JSON report."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Flowable
import config
from packet_simulation import histogram_axes, histogram_markers, histogram_range, simulation_caption
import streamlit as st
from mission_summary import ROW_COLOURS, ROW_NAMES, report_row_role, criterion_rows, radio_state_rows, report_sections, review_rows
from radio_report import radio_scope
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


from zone_conditions import compare_gap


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
                    answer = tr("Опис, указаний оператором: ", "Description supplied by the operator: ") + answer
                gap_text = tr("Своєчасність індикації у цьому сеансі ще не встановлена. Потрібні момент події та момент появи попередження на пульті.", "Timely indication during this session has not been established. The event and controller alert times are needed.")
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
        elif topic == "updates" and report.get("max_reception_gap_s") is None:
            answer = None
            gap_text = tr("Інтервал між наземними прийманнями для цього потоку невідомий.", "The ground arrival interval is unknown for this stream.")
            action = tr("Збережіть наземний журнал з часом приймання повідомлень одного типу й джерела.", "Obtain a ground recording with arrival times for one message type and source.")
        elif topic == "updates":
            gap = report["max_reception_gap_s"]
            answer = tr(f"Найдовший інтервал між прийманнями у журналі — {gap:g} с.", f"Longest recorded arrival interval: {gap:g} s.")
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
    elif report.get("receiver_rows"):
        observations = dict(report["receiver_rows"])
        add("Що відомо про приймач", "What is known about the receiver", observations.get(tr("Спостереження RX", "RX observation")))
        add("Перша дія", "First action", observations.get(tr("Наступна дія", "Next action")))
    else:
        add("Чого бракує", "Missing information", tr("Властивість C2 для цієї місії ще не вибрана.", "A C2 property has yet to be selected for this mission."))
        add("Перша дія", "First action", tr("Оберіть у картці вимогу, яка відповідає питанню оператора.", "Select the requirement that addresses the operator’s question."))
    rows = group("Що показав журнал", "What the recording shows")
    if report.get("report_type") == "blackbox":
        rows.extend(report["receiver_rows"])
    elif report.get("report_type") == "mission_documents":
        add("Журнал зв’язку", "Link recording", tr("Журнал не завантажено. Підсумок складено за даними картки та наведеними посиланнями.", "No recording uploaded. This summary uses mission inputs and cited references."))
    elif "states" in report:
        add("Журнал зв’язку", "Link recording", report["dataset_name"] + " · " + radio_scope(report, ua))
    else:
        gates = [r for r in report["requirements"] if r["role"] == "gate"]
        passed = sum(r["verdict"] == "PASS" for r in gates)
        add("Виміряно застосунком за CSV", "Measured by the app from CSV", f"{report['status']} · {passed}/{len(gates)}")
        add("Запис", "Recording", (report.get("recording_summary") or [report["dataset_name"]])[0])
        for row in gates:
            if row["id"] == "C2-LAT-001" or row["verdict"] != "PASS":
                _, (_, value, limit, verdict) = criterion_rows([row], ua)
                text = f"{value} · " + tr("поріг ", "threshold ") + limit + f" · {verdict}"
                if row["id"] == "C2-LAT-001" and verdict == "FAIL":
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


class PacketDelayPlot(Flowable):
    """Fixed print resolution for observations, selectable vector text for axes."""
    def __init__(self, seconds, delay, ua):
        super().__init__()
        self.width, self.height = 497, 151
        self.seconds, self.delay, self.ua = seconds, delay, ua

    def draw(self):
        canvas = self.canv
        left, bottom, width, height = 38, 34, 449, 96
        duration = self.seconds[-1]
        maximum = max(1, float(np.max(self.delay)))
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
        for i in np.flatnonzero(np.diff(self.seconds) > config.MIN_OUTAGE_GAP_S):
            pen.rectangle((int(xs[i]), 0, int(xs[i+1]), h-1), fill="#D9D9D9")
        for fraction in (0, 0.5, 1):
            y = round((1 - fraction) * (h - 1))
            pen.line((0, y, w-1, y), fill="#A6A6A6")
            canvas.drawRightString(left - 4, bottom + height * fraction - 3, f"{fraction*maximum:.4g}")
        for fraction in (0, 0.25, 0.5, 0.75, 1):
            canvas.drawCentredString(left + width * fraction, bottom - 13, f"{fraction*duration:.4g}")
        for x, y in zip(xs, ys):
            pen.ellipse((int(x)-2, int(y)-2, int(x)+2, int(y)+2), fill="#385D8A")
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


def build_pdf(report, ua, packet_results=None):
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
    title = tr("Перевірка каналу керування (C2)", "Command and control link assessment")
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=50, bottomMargin=40,
                            title=title, author="U-space C2 Validator")
    story = []
    unknown = tr("Поки невідомо", "Unknown")
    def para(value, size=11, color="#000000", bold=False):
        style = ParagraphStyle("body", fontName="ReportBold" if bold else "ReportText", fontSize=size, leading=size * 1.24, textColor=color, keepWithNext=size >= 12)
        return Paragraph(escape(str(value if value is not None and value != "" else unknown)).replace("\n", "<br/>"), style)

    section_number = 0
    def section(label):
        nonlocal section_number
        section_number += 1
        heading = para(f"{section_number}.  {label}", 12, "#000000", bold=True)
        story.extend([Spacer(1, 10), heading])

    def grid(rows, widths, header=False):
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
                table.setStyle(TableStyle([("BACKGROUND", (0,index), (0 if role == "known" else -1,index), colors.HexColor(ROW_COLOURS[role]))]))
        if header:
            table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#385D8A"))]))
        story.append(table)

    context = report["evidence_context"]
    mission, rec = context["mission"], context["recording"]
    sora = mission["sora"]
    radio = "states" in report
    documents_only = report.get("report_type") == "mission_documents"
    def fields(rows):
        grid([(tr(uk, en), v) for uk, en, v in rows], [166,342])

    story.append(para(tr("Звіт про перевірку C2","C2 assessment report"), 14, "#000000", bold=True))
    story.append(para(tr("Матеріали оператора", "Operator evidence") + "  /  " + (tr("Картка місії", "Mission record") if documents_only else report["dataset_name"]), 10, "#000000"))
    grid([[tr(*ROW_NAMES[role]), tr("Внесено або виміряно", "Entered or measured") if role == "known" else
           tr("Потрібне уточнення", "Requires clarification") if role == "gap" else tr("Що зробити оператору", "What to do next")]
          for role in ROW_NAMES], [166,342])
    if rec.get("data_origin") == "synthetic":
        story.append(para(tr("Синтетичний журнал для перевірки застосунку","Synthetic recording for application testing"), 11, "#000000"))
    for key, label, rows, notes in report_sections(report, ua):
        if key == "grc":
            story.append(PageBreak())
        section(label)
        for note in notes:
            story.append(para(note))
        if rows:
            fields(rows)
    if not documents_only and report.get("report_type") != "blackbox":
        inputs = report.get("inputs", {})
        story.append(PageBreak())
        if radio:
            section(tr("Стани радіолінії","Radio link states"))
            rows = radio_state_rows(report, ua)
            grid(rows,[125,125,100,158],True)
            mc = report["radio_monte_carlo"]
            if mc["samples"]:
                story.append(para(tr("Монте-Карло · медіанна частка часу track/track", "Monte Carlo · median time in track/track")
                                  + f" · {mc['median_pct']:.1f}% ({mc['samples']} × {mc['window_s']} s, seed {mc['seed']})"))
            story.extend([Spacer(1,10),para(tr("Інтервал віднесено до стану на його початку. Для оцінки затримки й повноти потрібен журнал окремих повідомлень із часовими мітками та номерами.",
                                               "Intervals are attributed to their starting state. Assessing delay and completeness requires individual message timestamps and sequence numbers."))])
        else:
            if report.get("delay_summary"):
                story.append(KeepTogether([para(report["delay_summary"]), para(report["delay_note"], 9)]))
            if report.get("reception_gap_summary"):
                story.append(para(report["reception_gap_summary"]))
            if report.get("missing_sequence_run_summary"):
                story.append(para(report["missing_sequence_run_summary"]))
            if report.get("gap_summary"):
                story.append(para(report["gap_summary"]))
            groups = [(tr("Основні перевірки журналу","Primary recording checks"), True),
                      (tr("Довідкові показники","Supplementary indicators"), False)]
            for label, primary in groups:
                items = [r for r in report["requirements"] if (r["role"] == "gate") == primary]
                if not items:
                    continue
                section(label)
                if primary:
                    story.append(para(tr("PASS і FAIL показують результат порівняння запису з інженерними порогами тесту. Обґрунтування C2 для операції розглядається окремо.", "PASS and FAIL compare this recording with engineering test thresholds. C2 evidence for the operation is assessed separately.")))
                if primary and packet_results is not None:
                    board = np.asarray(packet_results["board_time_ms"], dtype=float)
                    delay = np.asarray(packet_results["latencies"], dtype=float)
                    if (len(board) >= 2 and len(board) == len(delay) and np.all(np.isfinite(board))
                            and np.all(np.isfinite(delay)) and np.all(np.diff(board) >= 0) and board[-1] > board[0]):
                        seconds = (board - board[0]) / 1000
                        gaps = np.any(np.diff(seconds) > config.MIN_OUTAGE_GAP_S)
                        flat = np.all(delay == delay[0])
                        alternating = len(delay) >= 4 and np.array_equal(delay[2:], delay[:-2])
                        compact = not gaps and (flat or alternating)
                        if compact:
                            values, counts = np.unique(delay, return_counts=True)
                            unit = tr("мс", "ms")
                            frequencies = ", ".join(f"{v:g} {unit} ({n}/{len(delay)})" for v, n in zip(values, counts))
                            caption = (tr("Постійне значення", "Constant value") if flat else
                                       tr("Два значення чергувалися впродовж запису", "Two values alternated throughout the recording"))
                            caption += f": {frequencies}. "
                            if values[0] == 1:
                                caption += tr("1 мс — нижня межа розрахунку. ", "1 ms is the calculation floor. ")
                        else:
                            caption = tr("Точки — повідомлення. ", "Dots represent messages. ")
                            if gaps:
                                caption += tr("Сіра смуга — немає записів", "Grey band — no records") + f" (Δt > {config.MIN_OUTAGE_GAP_S:g} " + tr("с). ", "s). ")
                        caption += (tr("Унікальних номерів / очікуваних повідомлень", "Unique sequence numbers / expected messages") +
                                    f" · {packet_results['unique_count']} / {packet_results['expected_count']}. " +
                                    f"P95 · {packet_results['l_p95']:g} " + tr("мс", "ms") +
                                    tr(". Тестовий поріг P95", ". P95 test threshold") + f" · {inputs['l_threshold_ms']:g} " + tr("мс.", "ms."))
                        story.append(KeepTogether([Spacer(1, 6), para(tr("Затримка повідомлень після корекції базового зсуву", "Message delay after baseline correction"), 11, "#000000", bold=True),
                                                   *([] if compact else [PacketDelayPlot(seconds, delay, ua)]),
                                                   para(caption, 9), Spacer(1, 7)]))
                    else:
                        story.append(para(tr("Для часового графіка потрібні скінченні значення та послідовні бортові мітки часу.", "The timeline requires finite measurements and ordered aircraft timestamps."), 9))
                if primary and packet_results is not None and all(row["verdict"] in ("PASS", "FAIL") for row in items):
                    labels = config.TRANSLATIONS["Українська" if ua else "English"]
                    story.append(KeepTogether([
                        para(labels["radar_title"], 11, "#000000", bold=True),
                        PacketRadar(packet_results, ua),
                        para(tr("Шкала 0–100. Вісь затримки показує нормовану оцінку f_L. Інженерні цілі стосуються цього тесту.",
                                "Scale 0–100. The delay axis shows the normalised score f_L. Engineering targets apply to this test."), 9),
                    ]))
                rows = criterion_rows(items, ua)
                grid(rows,[271,74,70,93],True)
    mc = report.get("monte_carlo") or {}
    if mc.get("model") == "packet_tail_delay_v1":
        story.append(KeepTogether([
            para(config.TRANSLATIONS["Українська" if ua else "English"]["monte_carlo_title"], 12, "#000000", bold=True),
            SimulationHistogram(mc, ua), para(simulation_caption(mc, ua), 9),
        ]))
    if report.get("reviewer_confirmations"):
        section(tr("Рецензування","Review"))
        rows = review_rows(report, ua)
        fields(rows)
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
        canvas.drawString(left, 20, tr("Версія застосунку ", "Application version ") + str(report["tool_version"]))
        canvas.drawRightString(right, 20, tr("Сторінка ", "Page ") + str(document.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()


def pdf_download(report, ua, packet_results=None):
    try:
        data = build_pdf(report, ua, packet_results)
    except FileNotFoundError:
        st.error("Для PDF потрібен шрифт Arial або DejaVu Sans." if ua else "PDF export requires Arial or DejaVu Sans.")
        return
    st.download_button("Завантажити звіт (PDF)" if ua else "Download report (PDF)", data=data,
                       file_name=f"{Path(report.get('dataset_name', 'mission')).stem}_C2.pdf", mime="application/pdf",
                       key="download_c2_pdf")
