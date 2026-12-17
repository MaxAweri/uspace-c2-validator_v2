from report_language import glossary, typography, verdict_text
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import config
from pdf_report import assessment_overview, operator_summary_groups, pdf_download
from html import escape
from ground_wait import ground_wait, show_wait, wait_settings, wait_summary
from zone_conditions import zone_card
from trial_plan import configuration_history, trial_card
from mission_profiles import SOURCES, GUIDES
from mission_summary import ROW_COLOURS, ROW_NAMES, report_row_role, EQUIPMENT_TITLE, ROUTE_TITLE, equipment_rows, route_rows, report_sections, criterion_rows, radio_state_rows, review_rows
import hashlib
import json
from io import BytesIO
from mission_json_guide import show_mission_format
from mission_file import input_rule, REVIEW, download_mission, import_mission, reset_mission, restore_hidden_fields, review_signature
from field_guidance import show_field_guide
from air_risk import air_risk_block, residual_air_risk, tactical_measures
from ground_risk import final_ground_risk, ground_risk_block
from mission import assurance_check, BLOCK_LABELS, c2_evidence_plan, mission_card, link_requirement_evidence, show_requirement_evidence, recording_context, show_evidence_gaps, select_block, sidebar_blocks
from packet_diagnostics import delay_correction_rows, delay_advice, delay_extremes, compare_phases, corrected_delays, diagnostic_rows, event_note, exceedances, phase_rows
from packet_simulation import histogram_axes, histogram_markers, histogram_range, simulate_packet_delay, simulation_caption, placement_caption
from radio_report import recording_positions, STATUS_COLUMNS, calculate_radio_session, show_radio_session, show_recording_help, show_weights
from scipy.stats import norm, beta as beta_dist, lognorm

# -----------------------------------------------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="U-space C2 Readiness Validator",
    page_icon="🛸",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(config.CUSTOM_CSS, unsafe_allow_html=True)
st.html('''<style>
    [data-testid="stMultiSelectTagsContainer"] [data-tag] {
        background-color: #DBE5F1;
        color: #263F60;
        box-shadow: inset 0 0 0 1px #B8CCE4;
    }
    [data-testid="stMultiSelectTagsContainer"] [data-tag] button { color: inherit; }
    [data-testid="stMultiSelectTagsContainer"] [data-tag]:focus-visible {
        outline: 2px solid #385D8A;
        outline-offset: 1px;
    }
    [data-testid="stAppViewContainer"] :is(p,h1,h2,h3,h4,label,input,textarea,button,table) {
        font-family: Calibri, Arial, "DejaVu Sans", sans-serif;
    }
    [data-testid="stAppViewContainer"] :is(h1,h2,h3,h4) {color:#24476a;}
    table.mission-report-table {width:100%; table-layout:fixed; border-collapse:collapse; background:#fff; color:#000;
        font: 1rem/1.35 Calibri, Arial, sans-serif; border:1px solid #000;}
    .mission-report-table caption {caption-side:top; text-align:left; color:#000; font-weight:700;
        font-size:1.1rem; padding:.4rem 0 .25rem;}
    table.mission-report-table :is(th,td) {text-align:left; vertical-align:top; border:1px solid #808080;
        padding:.3rem .55rem; white-space:pre-line; overflow-wrap:anywhere;}
    table.mission-report-table tbody th {width:33%; font-weight:400;}
    table.mission-report-table thead th {color:#fff; background:#385D8A; font-weight:700;}
    table.mission-report-table thead th:first-child {width:70%;}
    .mission-report-table td a {color:#0000ff; text-decoration:underline;}
    /* A single scroll surface for the form, including dynamically expanded risk panels. */
    [data-testid="stSidebarContent"] {
        max-height: 100dvh;
        min-height: 0;
        overflow-y: scroll;
        scrollbar-gutter: stable;
    }
    [data-testid="stSidebar"] details[open] {
        height: auto !important;
        max-height: none !important;
        overflow: visible !important;
    }
</style>''')

# -----------------------------------------------------------------------------
# SESSION STATE INITIALIZATION
# -----------------------------------------------------------------------------
if 'lang' not in st.session_state:
    st.session_state.lang = "Українська"

if 'last_results' not in st.session_state:
    st.session_state.last_results = None

# -----------------------------------------------------------------------------
# LANGUAGE SELECTOR
# -----------------------------------------------------------------------------
restore_hidden_fields()
selected_lang_name = st.sidebar.selectbox(
    "🌐 Мова / Language",
    options=["Українська", "English"],
    index=["Українська", "English"].index(st.session_state.lang),
    key="lang_select"
)
if selected_lang_name != st.session_state.lang:
    # Resend canonical choices so Streamlit refreshes the displayed labels as well as the menu.
    for key in st.session_state:
        if key == "lang_select":
            continue
        rule = input_rule(key)
        if rule is list or (isinstance(rule, tuple) and isinstance(rule[0], str)) or key.startswith("pick_"):
            st.session_state[key] = st.session_state[key]
st.session_state.lang = selected_lang_name

t = config.TRANSLATIONS.get(st.session_state.lang, config.TRANSLATIONS["Українська"])
lang_code = "ua" if st.session_state.lang == "Українська" else "en"

# -----------------------------------------------------------------------------
# HEADER
# -----------------------------------------------------------------------------
st.markdown(f'<p class="main-header">{t["main_header"]}</p>', unsafe_allow_html=True)
st.markdown(f'<p class="sub-header">{t["sub_header"]}</p>', unsafe_allow_html=True)
ua = lang_code == "ua"
analysis_label = BLOCK_LABELS["analysis"][0 if ua else 1]
st.sidebar.button("Очистити всі поля" if ua else "Clear all fields", key="reset_mission",
                  on_click=reset_mission,
                  help="Очищає форму, завантажені файли й результати розрахунку в цій сесії."
                       if ua else "Clears the form, uploaded files and calculation results in this session.")
reset_epoch = st.session_state.get("reset_epoch", 0)
upload_key = f"project_upload_{reset_epoch}"
active, panels = sidebar_blocks(ua)
file_panel = panels["file"]
file_panel.file_uploader("Відкрити параметри · JSON" if ua else "Open parameters · JSON",
                         type=["json"], key=upload_key, on_change=import_mission, args=(upload_key,),
                         help="Замінює параметри форми. Файл CSV завантажується окремо." if ua else
                              "Replaces the form inputs. Upload the CSV recording separately.")
def toggle_json_format():
    st.session_state.block_file = True
    select_block("file")
    st.session_state.show_json_format = not st.session_state.get("show_json_format", False)


file_panel.button("Вимоги до структури JSON" if ua else "JSON format requirements", key="mission_json_guide",
                  on_click=toggle_json_format,
                  type="primary" if st.session_state.get("show_json_format") else "secondary",
                  help="Показати або сховати довідку праворуч." if ua else "Show or hide the guide on the right.")
if st.session_state.get("project_error"):
    file_panel.error(("Не вдалося імпортувати файл: " if ua else "Could not import file: ") +
                     st.session_state.project_error)
elif st.session_state.get(upload_key) is not None:
    file_panel.button("Відновити всі поля з цього JSON" if ua else "Restore all fields from this JSON",
                      key="restore_uploaded_mission", on_click=import_mission, args=(upload_key,),
                      help="Замінює поточні правки значеннями файлу. CSV потрібно буде завантажити окремо."
                           if ua else "Replaces current edits with the file values. Upload the CSV separately afterwards.")


def show_summary_table(title, rows, band=None, *, headers=None):
    def cell(value):
        if value is None or value == "":
            value = "Поки невідомо" if ua else "Unknown"
        return escape(typography(value))

    html_rows = []
    for label, value in rows:
        content = cell(value)
        if isinstance(value, str) and value.startswith(("https://", "http://")) and not any(c.isspace() for c in value):
            content = f'<a href="{content}" target="_blank" rel="noopener noreferrer">{content}</a>'
        role = report_row_role(label, value)
        colour = "#DBE5F1" if role == "known" else ROW_COLOURS[role]
        data_style = f' style="background:{colour}"' if role != "known" else ""
        html_rows.append(f'<tr><th style="background:{colour}" scope="row">{cell(label)}</th><td{data_style}>{content}</td></tr>')
    heading_style = f' style="background:{band};color:white;padding:.45em .6em"' if band else ""
    heading = f'<caption{heading_style}>{cell(title)}</caption>' if title else ""
    if headers:
        columns = "".join(f'<th scope="col">{cell(label)}</th>' for label in headers)
        heading += f"<thead><tr>{columns}</tr></thead>"
    st.html(f'<table class="mission-report-table">{heading}<tbody>{"".join(html_rows)}</tbody></table>')


def show_delay_correction(rows, note):
    show_summary_table(None, rows, headers=("Показник", "Значення") if ua else ("Measure", "Value"))
    st.caption(note)


def show_field_tables(report, selected=None):
    for number, (key, title, rows, notes) in enumerate(report_sections(report, ua), 1):
        if selected is not None and key != selected:
            continue
        for note in notes:
            st.caption(note)
        if rows:
            show_summary_table(f"{number}. {title}", [(uk if ua else en, value) for uk, en, value in rows])


def show_assessment_overview(report):
    question, groups = assessment_overview(report, ua)
    with st.container(border=True):
        st.caption("Запитання оператора" if ua else "Operator’s question")
        st.html(f'<strong style="overflow-wrap:anywhere">{escape(question)}</strong>')
        for (title, rows), band in zip(groups, ("#385D8A", "#385D8A")):
            if rows:
                show_summary_table(title, rows, band)


def show_mission_report(report, packet_results=None):
    show_assessment_overview(report)
    st.html(" ".join(f'<span style="background:{ROW_COLOURS[role]};color:#000;border:1px solid #808080;padding:.25em .6em;font-family:Calibri,Arial,sans-serif">{names[0 if ua else 1]}</span>' for role, names in ROW_NAMES.items()))
    with st.expander("Заповнені поля звіту" if ua else "Report fields"):
        show_field_tables(report)
        if "states" in report:
            states = radio_state_rows(report, ua)
            st.table(pd.DataFrame(states[1:], columns=states[0]), hide_index=True)
        else:
            if report.get("delay_rows"):
                show_delay_correction(report["delay_rows"], report["delay_note"])
            for primary, uk, en in ((True, "Результати перевірки даних", "Primary recording checks"),
                                    (False, "Довідкові показники", "Supplementary indicators")):
                items = [r for r in report.get("requirements", []) if (r["role"] == "gate") == primary]
                if items:
                    st.markdown("**" + (uk if ua else en) + "**")
                    rows = criterion_rows(items, ua)
                    st.table(pd.DataFrame(rows[1:], columns=rows[0]), hide_index=True)
        if report.get("reviewer_confirmations"):
            show_summary_table("Рецензування" if ua else "Review",
                               [(uk if ua else en, value) for uk, en, value in review_rows(report, ua)])
    if report.get("ground_wait"):
        show_wait(report["ground_wait"], ua)
    groups = operator_summary_groups(report, ua)
    for title, rows in groups[1:]:
        show_summary_table(title, rows)
    show_summary_table("Висновок для оператора" if ua else "Conclusion for the operator", groups[0][1])
    if ua:
        fields = list(report_sections(report, ua))
        labels = ["C2", *[title for _, title, _, _ in fields]]
        labels += [f"{label} {value}" for _, _, rows, _ in fields for label, _, value in rows]
        labels += [f"{label} {value}" for _, rows in groups for label, value in rows]
        if report.get("excess_delay_events"):
            labels.append("L₉₅ L₉₉ P₀₅ R_C2 f_L CHK")
            labels.extend(str(row.get("source", "")) for row in report.get("requirements", []))
        with st.expander("Позначення та скорочення"):
            show_summary_table("Пояснення до звіту", glossary(" ".join(labels)))
    with panels["report"]:
        pdf_download(report, ua, packet_results)


def finish_page():
    download_mission(file_panel, ua)
    st.stop()


planned_mission = mission_card(ua, panels)
if active == "file" and st.session_state.get("show_json_format"):
    with st.container(border=True, key="json_format_guide"):
        show_mission_format(ua)
else:
    show_field_guide(ua, planned_mission)
if active == "file" and not st.session_state.get("show_json_format"):
    st.header("Файл місії" if ua else "Mission file")
    st.write("Завантажте картку місії у форматі JSON або відкрийте вимоги до структури, щоб підготувати власний файл."
             if ua else "Upload a JSON mission card or open the format requirements to prepare your own file.")
elif active == "mission":
    st.header("Запланована місія" if ua else "Planned mission")
    st.write("Опишіть завдання, місце та відстань. Ці відомості увійдуть до звіту як умови, для яких ви перевіряєте зв’язок."
             if ua else "Describe the task, location and distance. The report records these as the conditions for your link assessment.")
    task = st.session_state.get("mission_task")
    if task in SOURCES or task == "other":
        with st.container(border=True):
            if task in SOURCES:
                publisher, url = SOURCES[task]
                st.markdown(("Приклад виконаної операції" if ua else "Published operation example") + f" · [{publisher}]({url})")
            role = st.session_state.get("mission_role")
            if role in GUIDES:
                st.write(GUIDES[role][0 if ua else 1])
            else:
                st.caption("Виберіть основну дію пілота, щоб побачити, що перевірити у пробному записі." if ua else "Select the main pilot activity to see what to check in a trial recording.")
    show_summary_table("1. " + ROUTE_TITLE[0 if ua else 1],
                       [(uk if ua else en, value) for uk, en, value in route_rows(planned_mission, ua)])
elif active == "equipment":
    st.header("Запланована комплектація" if ua else "Planned equipment")
    st.write("Оберіть модель зліва і звірте радіомодуль, пульт та антени зі своїм комплектом. Для оцінки приймаємо, що дані отримано саме для цієї комплектації."
             if ua else "Choose the aircraft and check the radio, controller and antennas against your equipment. The assessment assumes the recording was made with this configuration.")
    st.caption("Спочатку виберіть модель, потім фактичний комплект. Наприклад, один RC Plus або два RC Plus у режимі Dual Operator для FlyCart 30. Якщо комплект відрізняється, оберіть «Інша комплектація» та введіть обладнання вручну." if ua else "Select the model and its installed configuration. FlyCart 30 examples include one RC Plus or two in Dual Operator mode. Select Other configuration to enter your own equipment.")
    show_summary_table("2. " + EQUIPMENT_TITLE[0 if ua else 1],
                       [(uk if ua else en, value) for uk, en, value in equipment_rows(planned_mission, ua)])
elif active == "analysis":
    st.header(analysis_label)
    st.write("Виберіть умови перевірки та натисніть «Розрахувати». Тут з’являться вимірювання і висновки для вибраного запису."
             if ua else "Select the test conditions and click Calculate. Measurements and findings for the selected recording appear here.")
elif active == "report":
    st.header("Звіт місії" if ua else "Mission report")
elif active is None:
    st.info("Відкрийте блок у лівій панелі, щоб побачити його опис і результати."
            if ua else "Open a block in the left panel to see its description and results.")
planned_mission["igrc"] = ground_risk_block(panels["igrc"], active == "igrc", ua,
                                          planned_mission["equipment"]["aircraft"])
planned_mission["grc"] = final_ground_risk(panels["grc"], active == "grc", ua, planned_mission["igrc"])
planned_mission["iarc"] = air_risk_block(panels["iarc"], active == "iarc", ua)
planned_mission["residual"] = residual_air_risk(panels["residual"], active == "residual", ua, planned_mission["iarc"])
planned_mission["tactical"] = tactical_measures(panels["tactical"], active == "tactical", ua,
                                               planned_mission["residual"], planned_mission["pilot_visual_contact"])
planned_mission["sora"] = c2_evidence_plan(ua, panels["sora"], active == "sora",
                                          planned_mission["igrc"], planned_mission["grc"],
                                          planned_mission["residual"]["residual_arc"], planned_mission)

# -----------------------------------------------------------------------------
# SIDEBAR: INPUT PARAMETERS, PRESETS & FILE UPLOAD
# -----------------------------------------------------------------------------
def clear_calculation():
    st.session_state.pop("blackbox_result_hash", None)
    st.session_state.last_results = None
    st.session_state.show_csv_format = False


uploaded_file = panels["recording"].file_uploader(t["file_upload"], type=["csv"], key=f"csv_uploader_{st.session_state.get('project_epoch', 0)}", on_change=clear_calculation)
csv_format_label = "Вимоги до структури CSV" if ua else "CSV format requirements"


def toggle_csv_format():
    st.session_state.show_csv_format = not st.session_state.get("show_csv_format", False)


panels["recording"].button(csv_format_label, key="csv_format_button", on_click=toggle_csv_format,
                          type="primary" if st.session_state.get("show_csv_format") else "secondary",
                          help="Показати або сховати довідку праворуч." if ua else "Show or hide the guide on the right.")
zone = zone_card(panels["mission"], ua, uploaded_file)
if zone:
    planned_mission["zone_conditions"] = zone

# The two views edit the same SAIL decision, including existing JSON imports.
sora = planned_mission["sora"]
computed_label = ("SAIL " + sora["calculated_sail"]) if sora["calculated_sail"] else ("бракує даних" if ua else "insufficient data")
risk_options = {"auto": ("Використати розрахунок SORA · " if ua else "Use calculated SORA result · ") + computed_label,
                "unknown": "Поки невідомо" if ua else "Not yet known",
                **{s: "SAIL " + s for s in config.OSO06_ROBUSTNESS}}
st.session_state.log_sail_choice = ("auto" if sora["input_mode"] == "auto" else sora["operator_sail"] or "unknown")
def select_log_sail():
    value = st.session_state.log_sail_choice
    st.session_state.sail_input_mode = "auto" if value == "auto" else "manual"
    if value != "auto":
        st.session_state.operation_sail = None if value == "unknown" else value

panels["analysis"].selectbox("Рівень SAIL для оцінювання даних" if ua else "SAIL for recording assessment",
                             risk_options, format_func=risk_options.get, key="log_sail_choice", on_change=select_log_sail)
if sora["sail"]:
    panels["analysis"].caption(f"SAIL {sora['sail']} · OSO №06 · {sora['oso06_required_robustness']}")
if active == "analysis":
    with st.container(border=True):
        st.write(("Обраний рівень доказів для C2: " if ua else "Selected C2 evidence level: ") +
                 (f"SAIL {sora['sail']} · OSO №06 · {sora['oso06_required_robustness']}" if sora["sail"] else ("не визначено" if ua else "undetermined")))
        st.caption("Наприклад, для SAIL IV пресет перевіряє наявність посилання на DVR. Поріг затримки виберіть за документом або умовою технічного тесту." if ua else
                   "For example, at SAIL IV the preset checks for a DVR reference. Select the delay threshold using the applicable document or engineering test conditions.")
        st.markdown(f"[EASA · SORA 2.5 · Table 14]({config.SORA_TABLE_14}) · [OSO №06 · Assurance]({sora['monitoring_source']})")
sora["assurance_refs"] = assurance_check(panels["analysis"], planned_mission, ua)
trial_rows = trial_card(panels["recording"], planned_mission, uploaded_file, ua)
if trial_rows:
    planned_mission["trial_plan"] = trial_rows
    if active == "recording":
        show_summary_table("План та охоплення випробування" if ua else "Trial plan and coverage",
                           [(uk if ua else en, value) for uk, en, value in trial_rows])
if active == "recording":
    st.header("Вхідні дані для перевірки" if ua else "Recording to check")
    if st.session_state.get("show_csv_format"):
        guide = st.container(border=True, key="csv_format_guide")
        guide.subheader(csv_format_label)
        guide.markdown("""
        | Тип вхідних даних | Що реєструє обладнання | Обов’язкові колонки |
        |---|---|---|
        | Стани радіолінії | Спостереження за станом зв’язку у певний момент | `time` – час, `airLinkStatus` – стан на борту, `groundLinkStatus` – стан на землі |
        | Наземні приймання | Одне отримане повідомлення одного потоку | `timestamp_server_ms` у мс; необов’язкові `seq_id` і `ground_segment_id` |
        | Окремі повідомлення телеметрії | Одне отримане повідомлення | `seq_id` – номер повідомлення, `timestamp_board_ms` – час на борту в мс, `timestamp_server_ms` – час отримання в мс |
        | Blackbox (Betaflight / INAV) | Стан приймача на борту | `loopIteration`, `time (us)`; для оцінки приймання – `rxSignalReceived`, `rxFlightChannelsValid` |

        Завантажуйте CSV одного сеансу. Для Betaflight та INAV підходить основний CSV з blackbox_decode у мікросекундах. Для ArduPilot і Mission Planner збережіть оригінали .BIN та .tlog; для пакетного аналізу підготуйте CSV окремих повідомлень за таблицею. Приклади штатних заголовків і команди експорту наведено у «Як підготувати дані для перевірки?».

        Формати використовують кодування **UTF-8** і **кому** як роздільник.

        Для запису станів потрібні принаймні два спостереження з послідовно зростаючими мітками часу та заповненими станами борту й землі.

        Для потоку повідомлень програма перевіряє, чи запис триває щонайменше 10 секунд і чи є дублікати `seq_id`. Додаткові колонки для координат, висоти та навігації – `lat`, `lon`, `alt_m`, `gnss_fix_type`.
        """ if ua else """
        | Log type | What one row represents | Required columns |
        |---|---|---|
        | Radio states | One observation of the link | `time` – observation time, `airLinkStatus` – airborne radio state, `groundLinkStatus` – ground radio state |
        | Ground receptions | One received message of one stream | `timestamp_server_ms` in ms; optional `seq_id` and `ground_segment_id` |
        | Individual telemetry messages | One received message | `seq_id` – message number, `timestamp_board_ms` – onboard time in ms, `timestamp_server_ms` – reception time in ms |
        | Blackbox (Betaflight / INAV) | Onboard receiver observation | loopIteration, time (us); for reception analysis include rxSignalReceived and rxFlightChannelsValid |

        Upload one session per CSV. For Betaflight and INAV use the main blackbox_decode CSV in microseconds. For ArduPilot and Mission Planner retain the .BIN and .tlog originals; for packet analysis prepare the individual-message CSV listed above. See “How do I collect the missing evidence?” for native headers and export commands.

        Use **UTF-8** encoding and a **comma** delimiter.

        Radio status logs require at least two observations with strictly increasing timestamps and both states present.

        For message logs, the app checks for a duration of at least 10 seconds and for duplicate `seq_id` values. Optional position and navigation columns are `lat`, `lon`, `alt_m`, and `gnss_fix_type`.
        """)
    recording_slot = st.empty()
    st.caption("Підійде CSV Blackbox (Betaflight / INAV), запис станів радіолінії або запис окремих повідомлень телеметрії. Програма автоматично визначає формат даних."
               if ua else "Upload a Blackbox (Betaflight / INAV) CSV, a radio status log or a log of individual telemetry messages. The app detects the format automatically.")
    st.write("Щоб визначити, коли змінювався стан зв’язку, виберіть запис станів радіолінії. Для перевірки інтервалів, затримки та пропусків потрібен запис окремих повідомлень." if ua else "Use a radio status log to review state changes. Use a message log to examine intervals, latency and sequence gaps.")
    if str(planned_mission["equipment"]["aircraft"]).startswith("DJI"):
        st.caption("Для DJI перевірте колонки експорту вашої системи. Для затримки потрібні парні часові мітки того самого повідомлення на борту й у приймача. Відеозапис пульта може підтвердити появу попередження. Нижче наведені окремі приклади підготовки даних для інших систем." if ua else "For DJI check your export columns. Latency requires matching timestamps for the same message at sender and receiver. A controller recording can document an alert. Preparation examples below cover other systems.")
# -----------------------------------------------------------------------------
# DATA LOADING
# -----------------------------------------------------------------------------
@st.cache_data
def load_data(file_bytes):
    return pd.read_csv(BytesIO(file_bytes), encoding="utf-8")


def show_active_risk_table(recording):
    if active in ("igrc", "grc", "iarc", "residual", "tactical", "sora"):
        section = "air" if active in ("iarc", "residual", "tactical") else active
        if active == "sora":
            if st.session_state.get("mission_requirements_panel"):
                section = "requirements"
            elif st.session_state.get("group_indication"):
                section = "indication"
        show_field_tables({"report_type": "mission_documents", "evidence_context": {
            "mission": planned_mission, "recording": recording}}, section)


if uploaded_file is None:
    link_requirement_evidence(planned_mission, {}, ua)
    show_active_risk_table({})
    if active == "report":
        show_mission_report({"report_type": "mission_documents", "tool_version": config.TOOL_VERSION,
                             "evidence_context": {"mission": planned_mission, "recording": {}}})
    if active == "sora" and st.session_state.get("mission_requirements_panel"):
        show_requirement_evidence(planned_mission["sora"], ua)
    if active == "recording":
        # HTTP upload errors occur in the browser before Python receives a file.
        upload_feedback = st.components.v2.component("csv_upload_feedback",
            html="<p role='status'></p>",
            js="""export default function({ parentElement, data }) {
                const output = parentElement.querySelector('p');
                const uploader = document.querySelector('.' + data.widget);
                function update() {
                    const reason = uploader?.querySelector('[aria-invalid="true"] [role="alert"]')?.textContent;
                    output.textContent = reason ? reason + ' · ' + data.retry : data.prompt;
                }
                update();
                if (!uploader) return;
                const observer = new MutationObserver(update);
                observer.observe(uploader, { childList: true, subtree: true, characterData: true });
                return () => observer.disconnect();
            }""")
        upload_feedback(data={"widget": f"st-key-csv_uploader_{st.session_state.get('project_epoch', 0)}",
                              "prompt": "Завантажте CSV у блоці зліва." if ua else "Upload a CSV on the left.",
                              "retry": "Файл не отримано. Повторіть завантаження. Якщо бачите 403, збережіть JSON місії і відкрийте нову сесію." if ua else "File not received. Retry the upload. For a repeated 403, save the mission JSON and open a fresh session."}, key="csv_feedback")
        show_recording_help(ua)
    elif active == "analysis":
        st.info("Спочатку відкрийте блок «Дані зв’язку» та додайте CSV." if ua else
                "Open the Link recording block and add a CSV first.")
    finish_page()

dataset_name = uploaded_file.name
file_bytes = uploaded_file.getvalue()
try:
    df = load_data(file_bytes)
except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
    if active in ("recording", "analysis"):
        st.error("Не вдалося прочитати CSV. Перевірте, що файл містить заголовки, кодування UTF-8 та роздільник кому."
                 if ua else "Could not read the CSV. Check for a header row, UTF-8 encoding and a comma delimiter.")
        st.caption(str(exc))
    finish_page()
if len(df.columns) == 1 and "timestamp_server_ms" not in df:
    if active in ("recording", "analysis"):
        st.error("Знайдено одну колонку. Збережіть CSV із комою як роздільником." if ua else
                 "Only one column was found. Save the CSV with a comma delimiter.")
    finish_page()
dataset_hash = hashlib.sha256(file_bytes).hexdigest()
changed, history_rows = configuration_history(panels["recording"], dataset_hash, ua)
planned_mission["configuration_history"] = history_rows
if active == "recording":
    show_summary_table("Комплектація під час запису" if ua else "Configuration at recording", [(uk if ua else en, value) for uk,en,value in history_rows])
from command_timing import timing_card
planned_mission["command_rows"] = timing_card(panels["analysis"], df, dataset_hash, ua)
blackbox = df.rename(columns=lambda col: col.strip())
if not (set(config.REQUIRED_COLUMNS).issubset(df.columns) or {"time", *STATUS_COLUMNS}.issubset(df.columns)) and "loopIteration" in blackbox and ("time (us)" in blackbox or "time" in blackbox):
    from blackbox_report import receiver_rows
    if "time (us)" not in blackbox:
        if active in ("recording", "analysis", "report"):
            st.warning("Експортуйте через blackbox_decode з часом у мкс (time (us))." if ua else
                       "Export with blackbox_decode using microsecond timestamps (time (us)).")
        finish_page()
    link_requirement_evidence(planned_mission, {}, ua)
    try:
        observations = receiver_rows(blackbox, ua)
        reconstructed = "data_origin" in blackbox and blackbox["data_origin"].isin(["reconstructed", "synthetic"]).any()
    except ValueError as exc:
        if active in ("recording", "analysis", "report"):
            st.error(str(exc))
        finish_page()
    show_active_risk_table({})
    if active == "recording":
        st.success("Файл Blackbox (Betaflight / INAV) завантажено." if ua else "Blackbox (Betaflight / INAV) recording loaded.")
        st.caption(dataset_name)
        if reconstructed:
            st.caption("Походження · реконструкція бортового запису." if ua else "Origin · reconstructed onboard recording.")
        show_recording_help(ua)
    if panels["analysis"].button("Розрахувати" if ua else "Calculate", key="run_analysis", type="primary"):
        st.session_state.blackbox_result_hash = dataset_hash
    if st.session_state.get("blackbox_result_hash") == dataset_hash:
        report = {"report_type": "blackbox", "tool_version": config.TOOL_VERSION, "dataset_name": dataset_name,
                  "dataset_hash": dataset_hash, "receiver_rows": observations, "reconstructed": bool(reconstructed),
                  "evidence_context": {"mission": planned_mission, "recording": {}}}
        if active == "report":
            show_mission_report(report)
        else:
            with panels["report"]:
                pdf_download(report, ua)
            if active == "analysis":
                show_assessment_overview(report)
                show_summary_table("Бортовий приймач" if ua else "Onboard receiver", observations)
    elif active in ("analysis", "report"):
        st.info("Натисніть «Розрахувати» у блоці «Аналіз даних зв’язку»." if ua else
                "Select Calculate in the recording analysis block.")
    finish_page()
ground_only = ("timestamp_server_ms" in df and "timestamp_board_ms" not in df
               and not {"time", *STATUS_COLUMNS}.issubset(df.columns))
if ground_only:
    settings = wait_settings(panels["analysis"], planned_mission.get("zone_conditions", {}), dataset_hash, ua, "seq_id" in df)
    if active == "recording":
        st.success("Завантажено наземні мітки приймання." if ua else "Ground reception timestamps loaded.")
        st.write(dataset_name)
    signature = (dataset_hash, settings)
    if st.session_state.get("ground_assessment") != signature:
        st.session_state.pop("ground_assessment", None)
    if panels["analysis"].button("Розрахувати" if ua else "Calculate", key="run_analysis", type="primary"):
        st.session_state.ground_assessment = signature
    if st.session_state.get("ground_assessment") == signature:
        item = ground_wait(df, settings, ua)
        link_requirement_evidence(planned_mission, {}, ua)
        report = dict(report_type="ground", tool_version=config.TOOL_VERSION, dataset_name=dataset_name,
                      dataset_hash=dataset_hash, sample_count=len(df), ground_wait=item, inputs=settings,
                      evidence_context={"mission":planned_mission,"recording":{
                          "data_origin": "synthetic" if "data_origin" in df and df["data_origin"].eq("synthetic").any() else None}})
        if active == "report":
            show_mission_report(report)
        else:
            with panels["report"]:
                pdf_download(report, ua)
            if active == "analysis":
                show_assessment_overview(report)
                show_wait(item, ua)
        with panels["report"]:
            st.download_button("Технічні дані (JSON)" if ua else "Assessment data (JSON)",
                               data=json.dumps(report, ensure_ascii=False),
                               file_name="c2_evidence_report_ground.json", mime="application/json", key="ground_json")
    elif active in ("analysis", "report"):
        st.info("Натисніть «Розрахувати» для поточних умов." if ua else "Select Calculate for the current settings.")
    finish_page()
is_radio = {"time", *STATUS_COLUMNS}.issubset(df.columns) and not set(config.REQUIRED_COLUMNS).issubset(df.columns)
# -----------------------------------------------------------------------------
# DATA VALIDATION
# -----------------------------------------------------------------------------
def validate_telemetry_log(df):
    """Comprehensive data quality validation for telemetry logs."""
    errors = []
    warnings = []

    # 1. Check required columns
    missing_columns = [col for col in config.REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        errors.append(f"Відсутні обов'язкові колонки: {missing_columns}" if ua else f"Missing required columns: {missing_columns}")

    # 2. Check numeric columns
    numeric_columns = ['timestamp_board_ms', 'timestamp_server_ms', 'seq_id']
    for col in numeric_columns:
        if col in df.columns:
            if not pd.api.types.is_numeric_dtype(df[col]):
                errors.append(f"Колонка '{col}' має нечисловий тип даних" if ua else f"Column '{col}' must be numeric")
            elif df[col].isna().any():
                errors.append(f"Колонка '{col}' містить відсутні значення (NaN)" if ua else f"Column '{col}' contains missing values")
            elif np.isinf(df[col]).any():
                errors.append(f"Колонка '{col}' містить нескінченні значення" if ua else f"Column '{col}' contains infinite values")

    # 3. Check timestamp monotonicity
    if 'timestamp_board_ms' in df.columns:
        if not df['timestamp_board_ms'].is_monotonic_increasing:
            warnings.append("Мітки часу 'timestamp_board_ms' не є монотонно зростаючими" if ua else "Aircraft timestamps are out of order")

    # 4. Check seq_id duplicates
    if 'seq_id' in df.columns:
        duplicate_seq = df['seq_id'].duplicated().sum()
        if duplicate_seq > 0:
            warnings.append(f"Знайдено {duplicate_seq} дублікатів у колонці 'seq_id'" if ua else f"Duplicate sequence numbers: {duplicate_seq}")

    return errors, warnings


errors, warnings = validate_telemetry_log(df) if not is_radio else ([], [])

if errors:
    if active in ("recording", "analysis"):
        st.error(('Помилки у записі телеметрії' if ua else 'Telemetry recording errors'))
        for error in errors:
            st.error(f"• {error}")


    finish_page()

if active == "recording":
    st.success("Файл даних завантажено." if ua else "Recording uploaded successfully.")

if warnings and active in ("recording", "analysis"):
    st.warning(('Зауваження до даних' if ua else 'Recording warnings'))
    for warning in warnings:
        st.warning(f"• {warning}")

# -----------------------------------------------------------------------------
evidence_context = recording_context(planned_mission, dataset_name, dataset_hash, ua, panels["recording"])
if not is_radio:
    prefix = "recording_" + dataset_hash
    stream_panel = panels["recording"].expander("Потік повідомлень" if ua else "Message stream", key="stream_panel", on_change="rerun")
    with stream_panel:
        stream = st.text_input("Тип або назва потоку" if ua else "Stream name or message type", key=prefix + "_stream")
        rate_source = st.text_input("Джерело очікуваної частоти" if ua else "Expected rate reference", key=prefix + "_rate_source")
        sequence = st.selectbox("Як пронумеровано повідомлення?" if ua else "How are messages numbered?",
                                ["unknown", "single"], key=prefix + "_sequence",
                                format_func=lambda code: (("Поки невідомо" if ua else "Unknown") if code == "unknown" else
                                                         ("Один потік із послідовним лічильником" if ua else "Sequential counter for one stream")),
                                help="Для циклічного лічильника спочатку розгорніть номери та відокремте перезапуски." if ua else
                                     "Unwrap a rolling counter and separate restarts before analysis.")
    evidence_context["recording"].update(stream=stream.strip() or None, rate_source=rate_source.strip() or None, sequence=sequence)
is_synthetic = "data_origin" in df and len(df) > 0 and df["data_origin"].eq("synthetic").all()
if changed == "yes":
    evidence_context["equipment_comparison"]["status"] = "changed_after_recording"
    evidence_context["recording"]["equipment"] = None
evidence_context["recording"]["data_origin"] = "synthetic" if is_synthetic else "unspecified"
evidence_context["recording"]["log_type"] = "radio_status" if is_radio else "telemetry_messages"
link_requirement_evidence(planned_mission, evidence_context["recording"], ua)
show_active_risk_table(evidence_context["recording"])
if active == "sora" and st.session_state.get("mission_requirements_panel"):
    show_requirement_evidence(planned_mission["sora"], ua)
if is_synthetic and active in ("recording", "analysis"):
    st.info("Це синтетичний набір даних для перевірки програми. Випробування обладнання місії потребує окремого запису."
            if ua else "This synthetic recording tests the application. Equipment testing for the mission requires a separate recording.")

if active == "recording":
    log_type = (("Стани радіолінії", "Radio states") if is_radio else
                ("Окремі повідомлення телеметрії", "Individual telemetry messages"))
    st.subheader(log_type[0 if ua else 1])
    show_summary_table("Вхідні дані" if ua else "Recording", [
        ("Файл" if ua else "File", dataset_name), ("SHA-256", dataset_hash),
        ("Записів" if ua else "Records", len(df)),
        ("Охоплення та умови запису" if ua else "Recording coverage and conditions", evidence_context["recording"]["conditions"]),
        ("Джерело або примітка" if ua else "Recording reference or note", evidence_context["recording"]["source_or_note"]),
    ])
    positions = recording_positions(df)
    if not positions.empty:
        st.caption((f"На карті показано {len(positions)} записаних позицій. Пропущені позиції не відновлюються."
                    if ua else f"The map shows {len(positions)} recorded positions. Missing positions are not interpolated."))
        st.map(positions, size=10)
    st.caption(f"Далі відкрийте блок «{analysis_label}» зліва." if ua else
               f"Next, open “{analysis_label}” on the left.")

# METRIC COMPUTATION
# -----------------------------------------------------------------------------
def compute_metrics(df, l_threshold_ms, f_up, gnss_mode, gap_limit_s=config.MIN_OUTAGE_GAP_S):
    """Compute all C2 readiness metrics."""
    # Edge case protection: check log duration and row count
    if len(df) < 2:
        return None

    delta_time = df['timestamp_board_ms'].iloc[-1] - df['timestamp_board_ms'].iloc[0]
    if delta_time <= 0:
        return None

    # 2. Обсяг та часове вікно
    sample_count = len(df)
    t_start_ms = df['timestamp_board_ms'].min()
    t_end_ms = df['timestamp_board_ms'].max()
    duration_s = (t_end_ms - t_start_ms) / 1000.0
    time_window_str = f"Duration: {duration_s:.1f}s (Board TS: {t_start_ms}ms - {t_end_ms}ms)"

    # A constant clock offset cancels when subtracting the recording baseline.
    raw_latencies = df['timestamp_server_ms'] - df['timestamp_board_ms']
    latencies, clock_offset = corrected_delays(raw_latencies)
    l_p95 = np.percentile(latencies, 95)
    mean_latency = np.mean(latencies)

    # 3. Latency Factor (f_L)
    denominator = config.L_MAX - l_threshold_ms
    if denominator <= 0:
        raise ValueError(
            f"L_threshold ({l_threshold_ms} мс) має бути меншим за L_MAX "
            f"({config.L_MAX} мс), інакше формула f_L призводить до ділення на нуль."
        )
    f_L = max(0.0, min(1.0, (config.L_MAX - l_p95) / denominator))

    # 3. C2 Availability
    n_valid = df['seq_id'].nunique()
    total_time_s = (df['timestamp_board_ms'].iloc[-1] - df['timestamp_board_ms'].iloc[0]) / 1000.0
    n_expected = int(np.floor(total_time_s * f_up)) + 1
    availability = min(1.0, max(0.0, n_valid / max(n_expected, 1)))
    if n_valid > n_expected:
        warnings.append("Кількість отриманих пакетів перевищує очікувану (перевірте дублікати або f_up)")

    # 4. Temporal Continuity
    t_gaps = np.diff(df['timestamp_board_ms']) / 1000.0
    outage_gaps = t_gaps[t_gaps > gap_limit_s]
    total_outage_time_s = np.sum(outage_gaps)
    total_time_s = (df['timestamp_board_ms'].iloc[-1] - df['timestamp_board_ms'].iloc[0]) / 1000.0
    continuity = max(0.0, min(1.0, 1.0 - (total_outage_time_s / total_time_s)))
    max_outage_duration_s = float(np.max(outage_gaps)) if len(outage_gaps) > 0 else 0.0
    outage_events_count = int(len(outage_gaps))

    longest_gap = None
    if outage_events_count and np.all(t_gaps >= 0):
        i = int(np.argmax(t_gaps))
        longest_gap = {"duration_s": max_outage_duration_s,
                       "start_board_ms": float(df["timestamp_board_ms"].iloc[i]),
                       "end_board_ms": float(df["timestamp_board_ms"].iloc[i+1])}
        if {"lat", "lon"}.issubset(df.columns):
            for side, pos in (("start", i), ("end", i+1)):
                pair = pd.to_numeric(df.iloc[pos][["lat","lon"]], errors="coerce")
                if abs(pair["lat"]) <= 90 and abs(pair["lon"]) <= 180:
                    longest_gap[side] = [float(pair["lat"]), float(pair["lon"])]

    # Arrival order can differ from transmission order.
    arrival_ms = np.sort(df["timestamp_server_ms"].to_numpy())
    max_reception_gap_s = float(np.diff(arrival_ms).max()) / 1000

    # 5. C2 Data Completeness
    seq_range = df['seq_id'].max() - df['seq_id'].min() + 1
    c2_data_completeness = max(0.0, min(1.0, df['seq_id'].nunique() / max(seq_range, 1)))

    # 6. GNSS Fix Compliance
    if 'gnss_fix_type' in df.columns:
        if gnss_mode == "GNSS RTK (0.8 - 2.0 м)":
            f_gnss = float((df['gnss_fix_type'] == 4).mean())
        else:
            f_gnss = float((df['gnss_fix_type'] >= 3).mean())
    else:
        f_gnss = None

    w_A, w_C, w_L, w_I = config.RESEARCH_WEIGHTS

    # 7. Control Checks (CHK-001 ... CHK-005)
    sanity_results = []

    # CHK-001: Monotonicity
    is_monotonic = df['timestamp_board_ms'].is_monotonic_increasing
    sanity_results.append({
        "id": "CHK-001", "name": "Monotonicity Check",
        "passed": bool(is_monotonic),
        "details": "Timestamp board ms зростає монотонно" if is_monotonic else "Виявлено порушення хронології часу"
    })

    # CHK-002: Sequence Integrity & Duplicates
    has_seq = 'seq_id' in df.columns
    seq_duplicates = df['seq_id'].duplicated().sum() if has_seq else 0
    seq_passed = bool(has_seq and seq_duplicates == 0)
    sanity_results.append({
        "id": "CHK-002", "name": "Sequence Integrity Check",
        "passed": seq_passed,
        "details": "Послідовність seq_id коректна, дублікатів немає" if seq_passed else f"Виявлено {seq_duplicates} дублікатів у seq_id"
    })

    # CHK-003: Duration Sufficiency
    dur_passed = bool(duration_s >= 10.0)
    sanity_results.append({
        "id": "CHK-003", "name": "Duration Sufficiency",
        "passed": dur_passed,
        "details": f"Тривалість {duration_s:.1f}s (≥ 10s)" if dur_passed else f"Надто короткий запис ({duration_s:.1f}s < 10s)"
    })

    # CHK-004: Zero/Negative Delay + Clock Drift Diagnostic
    raw_lat = df['timestamp_server_ms'] - df['timestamp_board_ms']
    neg_lat_count = (raw_lat < 0).sum()
    raw_min = float(raw_lat.min())
    delay_passed = bool(neg_lat_count == 0)
    if delay_passed:
        chk004_details = "Від’ємних різниць часових міток не виявлено"
    else:
        chk004_details = (
            f"Виявлено {neg_lat_count} від'ємних затримок (min raw = {raw_min:.0f} мс). "
            f"Ймовірна десинхронізація або відсутність NTP/PTP. Оцінка зсуву виконана "
            f"за 5-м перцентилем різниць часових міток."
        )
    sanity_results.append({
        "id": "CHK-004", "name": "Clock Relation Check",
        "passed": delay_passed,
        "details": chk004_details
    })

    # CHK-005: Sampling Rate Alignment
    actual_f_up = (sample_count - 1) / duration_s if duration_s > 0 else 0.0
    freq_diff = abs(actual_f_up - f_up) / f_up if f_up > 0 else 1.0
    freq_passed = bool(freq_diff <= 0.5)  # Допуск 50%
    sanity_results.append({
        "id": "CHK-005", "name": "Sampling Rate Alignment",
        "passed": freq_passed,
        "details": f"Фактична частота {actual_f_up:.1f} Гц узгоджена з f_up ({f_up} Гц)" if freq_passed else f"Фактична частота {actual_f_up:.1f} Гц суттєво відрізняється від {f_up} Гц"
    })

    # 8. Aggregation Models (R_linear, R_geom, R_min)
    # Нормалізовані показники (0..1)
    f_L = max(0.0, min(1.0, (config.L_MAX - l_p95) / (config.L_MAX - l_threshold_ms))) if config.L_MAX > l_threshold_ms else 0.0

    # Model 1: Linear Weighted Sum
    r_linear = w_A * availability + w_C * continuity + w_L * f_L + w_I * c2_data_completeness

    # Model 2: Geometric Mean
    r_geom = (availability**w_A) * (continuity**w_C) * (f_L**w_L) * (c2_data_completeness**w_I)

    # Model 3: Minimum Criterion (Weakest Link)
    r_min = min(availability, continuity, f_L, c2_data_completeness)

        # 9. Final R_C2 Calculation (weighted arithmetic mean – aggregate index)
    R_C2 = w_A * availability + w_C * continuity + w_L * f_L + w_I * c2_data_completeness
    R_C2_pct = R_C2 * 100.0
        # 9b. R_C2_min (RLP-strict, min-consensus verdict)
    # JARUS RLP Concept p.20: "most stringent transaction" principle
    R_C2_min_val = min(availability, continuity, f_L, c2_data_completeness)
    R_C2_min_pct = R_C2_min_val * 100.0
    _component_map = {
        'Availability': availability,
        'Continuity': continuity,
        'Latency Factor': f_L,
        'Completeness': c2_data_completeness,
    }
    R_C2_min_component = min(_component_map, key=_component_map.get)

    # 9b. R_C2_min (RLP-strict, min-consensus verdict)
    # JARUS RLP Concept p.20: "most stringent transaction" principle
    # Reveals the worst-performing component; complements weighted R_C2 to prevent aggregate masking.
    R_C2_min_val = min(availability, continuity, f_L, c2_data_completeness)
    R_C2_min_pct = R_C2_min_val * 100.0
    # Identify which component is the weakest (для UI caption та вердикту)
    _component_map = {
        'Availability': availability,
        'Continuity': continuity,
        'Latency Factor': f_L,
        'Completeness': c2_data_completeness,
    }
    R_C2_min_component = min(_component_map, key=_component_map.get)

    return {
        "max_reception_gap_s": max_reception_gap_s,
        "longest_gap": longest_gap,
        "sample_count": sample_count,
        "board_time_ms": df["timestamp_board_ms"].to_numpy(),
        "expected_count": n_expected,
        "unique_count": n_valid,
        "duration_s": duration_s,
        "time_window_str": time_window_str,
        "sanity_results": sanity_results,
        "r_linear": r_linear * 100.0,
        "r_geom": r_geom * 100.0,
        "r_min": r_min * 100.0,
        "f_L_norm": f_L,
        "board_start_ms": float(t_start_ms),
        "board_end_ms": float(t_end_ms),
        'availability': availability,
        'continuity': continuity,
        'f_L': f_L,
        'c2_data_completeness': c2_data_completeness,
        'f_gnss': f_gnss,
        'R_C2': R_C2,
        'R_C2_pct': R_C2_pct,
        'R_C2_min_pct': R_C2_min_pct,
        'R_C2_min_component': R_C2_min_component,
        'R_C2_min_pct': R_C2_min_pct,
        'R_C2_min_component': R_C2_min_component,
        'raw_p95_ms': float(np.percentile(raw_latencies, 95)),
        'baseline_p05_ms': float(clock_offset),
        'l_p95': l_p95,
        'mean_latency': mean_latency,
        'w_A': w_A,
        'w_C': w_C,
        'w_L': w_L,
        'w_I': w_I,
        'latencies': latencies,
        'l_threshold_ms': l_threshold_ms,
        'f_up': f_up,
    }


# -----------------------------------------------------------------------------
# RUN BUTTON: CALCULATION IS PERFORMED ONLY ON EXPLICIT USER ACTION
# -----------------------------------------------------------------------------
def packet_setting(panel, label, key, default, options, minimum, ua, maximum=None):
    """Keep the effective number portable across mission imports and UI languages."""
    epoch = st.session_state.get("project_epoch", 0)
    selector = f"pick_{epoch}_{key}"
    manual = f"manual_{epoch}_{key}"
    current = st.session_state.get(key, default)
    choices = [*options, "manual"]
    initial = options.index(current) if current in options else len(options)

    def display(value):
        if value == "manual":
            return "Інше значення…" if ua else "Other value…"
        return f"{value:g}"

    choice = panel.selectbox(label, choices, index=initial, key=selector, format_func=display)
    if choice == "manual":
        current = panel.number_input(label, min_value=minimum, max_value=maximum,
                                     value=current, key=manual)
    else:
        current = choice
    st.session_state[key] = current
    return current


active_profile = None
recording_gap_s = None
l_threshold_ms = f_up = gnss_mode = None
if is_radio and active == "analysis":
    st.info("Для запису станів профіль не потрібен. Розрахунок використовує час і стани борту та землі."
            if ua else "Radio status logs use the recorded times and air and ground states. No test profile is needed.")
elif not is_radio:
    profiles = {**config.SCENARIO_PRESETS, **config.NETWORK_PRESETS}
    profile_labels = {None: "Власні параметри" if ua else "Custom settings"}
    for name, profile in profiles.items():
        if name in config.SCENARIO_PRESETS:
            group = "Сценарій" if ua else "Scenario"
        else:
            group = "Канал" if ua else "Link"
        profile_labels[name] = f"{group} · {profile['label'][lang_code]}"
    profile_fields = panels["analysis"].container(border=True, key="fields_test_profile")
    active_profile = profile_fields.selectbox("Профіль технічного тесту" if ua else "Test profile", list(profile_labels),
                                  format_func=profile_labels.get, placeholder=profile_labels[None], key="test_profile")
    delay_label = "Тестовий поріг L₉₅ додаткової затримки повідомлень, мс" if ua else "Test threshold for L₉₅ excess message delay (ms)"
    profile_fields.caption("L₉₅ характеризує додаткову затримку для 95 % отриманих повідомлень. Межу задає профіль тесту або оператор." if ua else "L₉₅ measures excess delay at the 95% level. The test profile or operator supplies the limit.")
    rate_label = "Очікувана частота повідомлень, Гц" if ua else "Expected message rate (Hz)"
    if active_profile is None:
        options = {"manual": "Власна межа" if ua else "Custom limit"}
        for name, preset in config.SCENARIO_PRESETS.items():
            options[name] = f"{preset['label'][lang_code]} · {preset['params']['l_threshold']:g} ms"
        packet_mode = profile_fields.selectbox("Джерело порога L₉₅" if ua else "L₉₅ limit basis", list(options), format_func=options.get, key="packet_limit_mode")
        if packet_mode == "manual":
            l_threshold_ms = packet_setting(profile_fields, delay_label, "custom_delay_ms", 1000,
                                            [100, 250, 500, 1000, 2000], 50, ua, maximum=2500)
            profile_fields.text_input("Підстава межі · документ і пункт або умова тесту" if ua else "Limit basis · document and section or test condition", key="packet_limit_reference")
        else:
            l_threshold_ms = config.SCENARIO_PRESETS[packet_mode]["params"]["l_threshold"]
            profile_fields.caption("Вибрано лише поріг L₉₅ з авторського інженерного профілю. Вкажіть частоту свого потоку нижче." if ua else "Only the L₉₅ limit comes from this engineering preset. Enter the rate of your stream below.")
        f_up = packet_setting(profile_fields, rate_label, "custom_rate_hz", 2.5,
                              [1.0, 2.0, 2.5, 5.0, 10.0], 0.01, ua)
    else:
        params = profiles[active_profile]["params"]
        l_threshold_ms, f_up = params["l_threshold"], params["f_up"]
        profile_fields.caption((f"Інженерний пресет: L₉₅ ≤ {l_threshold_ms:g} мс · {f_up:g} Гц." if ua else
                                f"Engineering preset: L₉₅ ≤ {l_threshold_ms:g} ms · {f_up:g} Hz."))
        if profile_fields.checkbox("Ввести власні параметри цього пресета" if ua else "Override this preset",key="override_profile_"+active_profile):
            l_threshold_ms = packet_setting(profile_fields, delay_label, "override_delay_"+active_profile,
                                            int(l_threshold_ms), [100, 250, 500, 1000, 2000], 50, ua, maximum=2500)
            f_up = packet_setting(profile_fields, rate_label, "override_rate_"+active_profile,
                                  float(f_up), [1.0, 2.0, 2.5, 5.0, 10.0], 0.01, ua)
            profile_fields.caption("Застосовано значення оператора." if ua else "Operator values applied.")
    recording_gap_s = packet_setting(profile_fields,
        "Межа тривалого інтервалу за бортовим часом, с" if ua else "Long onboard recording interval threshold (s)",
        "recording_gap_s", config.MIN_OUTAGE_GAP_S, [0.5, 1.0, 2.0, 5.0], 0.001, ua)
    gap_reference = profile_fields.text_input(
        "Підстава межі інтервалу · умова тесту або документ і пункт" if ua else "Interval threshold basis · test condition or document and section",
        key="recording_gap_reference")
    profile_fields.caption("До часу перерв зараховується весь інтервал між сусідніми бортовими мітками, якщо він перевищує вибрану межу. Виберіть або введіть значення з методики випробування."
                           if ua else "A gap counts in full when adjacent onboard timestamps are farther apart than the selected threshold. Select or enter the threshold specified in the test procedure.")
    rate_reference = evidence_context["recording"].get("rate_source") or (
        "Джерело для цього потоку поки невідоме. Звірте частоту з налаштуваннями передавача або описом генератора."
        if ua else "Source for this stream unknown. Check the sender settings or generator specification.")
    rate_context = (f"Очікуємо {f_up:g} Гц · одне повідомлення кожні {1000 / f_up:g} мс. {rate_reference}"
                    if ua else f"Expected {f_up:g} Hz · one message every {1000 / f_up:g} ms. {rate_reference}")
    evidence_context["recording"]["rate_explanation"] = rate_context
    if active == "recording" and stream_panel.open:
        recording_details = recording_slot.container(border=True)
        recording_details.subheader("Потік повідомлень" if ua else "Message stream")
        recording_details.write("Вкажіть один потік, наприклад тестову телеметрію. Джерело частоти – налаштування передавача або опис тесту. Оберіть послідовну нумерацію, якщо лічильник належить саме цьому потоку." if ua else "Identify one stream, e.g. synthetic telemetry. Cite the transmitter settings or test design for its expected rate. Select single-stream numbering if this stream owns its counter.")
        recording_details.write(rate_context)
        times = pd.to_numeric(df["timestamp_board_ms"], errors="coerce")
        if len(times) > 1 and times.notna().all() and times.diff().iloc[1:].gt(0).all():
            observed = (len(times) - 1) * 1000 / (times.iloc[-1] - times.iloc[0])
            recording_details.metric("Виміряна частота записаних повідомлень за бортовим часом" if ua else "Observed recorded message rate by onboard time", f"{observed:.2f} Hz")
        recording_details.caption("Очікувану частоту або профіль можна змінити у блоці «Аналіз даних зв’язку»." if ua else "Edit the numeric expected rate or profile in the link check block.")
    if active == "analysis":
        st.subheader("За якими критеріями перевірити дані?" if ua else "Which conditions should this log be tested against?")
        st.write("Профіль у лівій панелі задає умови технічного тесту. "
                 "Числа з готових профілів є авторськими припущеннями."
                 if ua else "The profile in the left panel sets the technical test conditions. "
                 "Preset values are author-defined assumptions.")
        delay, rate = st.columns(2)
        st.caption(profile_labels[active_profile])
        delay.metric(delay_label, f"{l_threshold_ms:g}")
        rate.metric(rate_label, f"{f_up:g}")
        delay.caption("Перевищення порога після корекції базового зсуву означає, що критерій затримки не виконано."
                      if ua else "A baseline-corrected L₉₅ above this limit fails the delay check.")
        rate.write(rate_context)
        rate.caption((f"За 10 секунд очікуємо близько {10 * f_up:g} повідомлень. За частотою обчислюємо частку отриманих."
                      if ua else f"About {10 * f_up:g} messages are expected in 10 seconds. This rate determines the received fraction."))

with panels["analysis"].expander("Додаткові параметри аналізу" if ua else "Additional analysis settings", key="additional_panel"):
    if not is_radio and "gnss_fix_type" in df:
        gnss_mode = st.selectbox(t["gnss_mode"], ["GNSS RTK (0.8 - 2.0 м)", "GNSS 3D Fix (3.0 - 6.0 м)"], key="gnss_mode", format_func=lambda name: name if ua else name.replace(" м)", " m)"))
    seed = st.number_input("Початкове число Монте-Карло" if ua else "Monte Carlo random seed", value=42, min_value=0, key="mc_seed")
radio_condition = None
if is_radio:
    panel = panels["analysis"].container(border=True)
    labels = dict(off="Описати запис без порога" if ua else "Describe the recording without a limit",
                  custom="Власна межа реєстрації" if ua else "Custom sampling limit")
    if st.session_state.get("radio_interval_mode") in ("overview", "detail"):
        st.session_state.radio_interval_mode = "off"
    mode = panel.selectbox("Вимога до інтервалу запису станів" if ua else "Status sampling interval requirement",
                           list(labels), format_func=labels.get, key="radio_interval_mode")
    if mode == "custom":
        limit = panel.number_input("Максимальний інтервал, с" if ua else "Maximum interval (s)", min_value=0.001, value=None, format="%.3f", key="radio_interval_limit")
        reference = panel.text_input("Підстава межі" if ua else "Basis for the limit", key="radio_interval_reference").strip()
        radio_condition = dict(mode=mode, limit_s=limit, reference=reference)
        if active == "analysis":
            st.info("Порівнюємо найдовший час між сусідніми записами станів з обраною межею. Укажіть допустимий інтервал і джерело для цієї місії. Результат стосується деталізації запису." if ua else "Compare the longest interval between status samples with the selected limit. Enter the permitted interval and its source for this mission. The result describes recording resolution.")
phase_windows = None
if not is_radio:
    with panels["analysis"].expander("Порівняти ділянки одного запису" if ua else "Compare phases of one recording"):
        prefix = "phase_" + dataset_hash + "_"
        if st.checkbox("Порівняти затримку на двох ділянках" if ua else "Compare delay across two windows",
                       key=prefix+"enabled"):
            guide = ("Введіть секунди від першої бортової мітки. Наприклад, контроль [12, 32) і ділянка [32, 52). "
                     "Кінцева мітка входить у наступне вікно. Вибирайте межі за подіями свого сеансу."
                     if ua else "Enter seconds from the first onboard timestamp. Example: reference [12, 32), assessed [32, 52). "
                     "The end is excluded. Use the event times from this session.")
            st.caption(guide)
            phase_windows = {}
            for key, name_uk, name_en in (
                ("reference_start", "Початок контрольної ділянки", "Reference start"),
                ("reference_end", "Кінець контрольної ділянки", "Reference end"),
                ("phase_start", "Початок оцінюваної ділянки", "Assessed start"),
                ("phase_end", "Кінець оцінюваної ділянки", "Assessed end"),
            ):
                phase_windows[key] = st.number_input((name_uk + ", с") if ua else (name_en + " (s)"),
                                                     min_value=0.0, value=None, step=0.1, format="%.3f", key=prefix+key, help=guide)
if phase_windows is not None and active == "analysis":
    with st.container(border=True):
        st.write(guide)
        st.caption("Порівнюємо L₉₅ за місцевим і контрольним P₀₅. Основні перевірки охоплюють весь CSV."
                   if ua else "Compare L₉₅ against local and reference P₀₅. Primary checks cover the full CSV.")
wait_config = None if is_radio else wait_settings(panels["analysis"], planned_mission.get("zone_conditions", {}),
                                                   dataset_hash, ua, True, phase_windows)
run_inputs = {
    "ground_wait": wait_config,
    "dataset_hash": dataset_hash,
    "tool_version": config.TOOL_VERSION,
    "phase_windows": phase_windows,
    "dataset_name": dataset_name,
    "profile_values_overridden": bool(active_profile and st.session_state.get("override_profile_"+active_profile)),
    "scenario": active_profile if active_profile in config.SCENARIO_PRESETS else None,
    "network": active_profile if active_profile in config.NETWORK_PRESETS else None,
    "l_threshold_ms": l_threshold_ms,
    "f_up_hz": f_up,
    "recording_gap_s": recording_gap_s,
    "recording_gap_reference": gap_reference.strip() if recording_gap_s is not None else None,
    "sail_level": planned_mission["sora"]["sail"],
    "gnss_mode": gnss_mode,
    "seed": seed,
}

pilot_question = ("Окрема перевірка · час до попередження на пульті" if ua else "Specific check · time to controller alert")
pilot_evidence = ("У файлі зафіксовано стани радіолінії." if is_radio else "За мітками часу можна перевірити, коли надходили повідомлення.") if ua else (
    "The recording shows radio link states." if is_radio else "The recording can be used to check message reception.")
pilot_next = ("Звірте потрібний час із вимогою місії. Для перевірки часу до попередження зіставте момент події та момент індикації на пульті за узгодженою шкалою часу."
              if ua else "Check the time required by the mission. Compare the event and controller alert times on a common time base.")
sora = planned_mission["sora"]
record = evidence_context["recording"]
limit_ms, elapsed_ms = sora["alert_limit_ms"], record["alert_elapsed_ms"]
missing = [label for value, label in [
    (sora["pilot_indication"], "опис попередження" if ua else "alert description"),
    (limit_ms, "межа часу" if ua else "time limit"),
    (sora["alert_limit_source"], "джерело межі" if ua else "limit reference"),
    (elapsed_ms, "виміряний час" if ua else "observed time"),
    (record["pilot_observation_reference"], "запис події на пульті" if ua else "controller event reference"),
] if value is None]
if missing:
    pilot_next = ("Для порівняння додайте: " if ua else "For a comparison, add: ") + ", ".join(missing) + "."
else:
    within = elapsed_ms <= limit_ms
    pilot_next = (("Для цієї події введений час у межах заданого." if within else "Для цієї події введений час перевищив межу.")
                  if ua else ("For this event the entered time is within the limit." if within else "For this event the entered time exceeds the limit."))
if limit_ms is not None:
    pilot_evidence += (f" Межа: {limit_ms:g} мс." if ua else f" Limit: {limit_ms:g} ms.")
if sora["alert_limit_source"]:
    pilot_evidence += (" Джерело: " if ua else " Source: ") + sora["alert_limit_source"]
if elapsed_ms is not None:
    pilot_evidence += (f" Вимірювання оператора: {elapsed_ms:g} мс." if ua else f" Operator measurement: {elapsed_ms:g} ms.")
evidence_context["pilot_timing"] = dict(question=pilot_question, evidence=pilot_evidence, next_action=pilot_next)
monitor_selected = any(item["id"] == "monitor" for item in sora.get("mission_requirements", []))

# Evidence text is localised. Invalidate measurements only for changes to inputs.
mission_inputs = {k: v for k, v in st.session_state.to_dict().items()
                  if k != "lang_select" and k not in REVIEW and input_rule(k) is not None}
calculation_scope = (run_inputs, mission_inputs)
if st.session_state.get("calculation_scope") != calculation_scope:
    st.session_state.last_results = None
calculate_label = "Розрахувати" if ua else "Calculate"
run_btn = panels["analysis"].button(calculate_label, type="primary", key="run_analysis")

if run_btn:
    st.session_state.last_results = None
    try:
        if is_radio:
            radio = calculate_radio_session(df, dataset_name, evidence_context, seed)
            if radio_condition:
                limit = radio_condition["limit_s"]
                observed = radio["max_sampling_interval_s"]
                verdict = "NOT ASSESSABLE"
                if limit is not None and (radio_condition["mode"] != "custom" or radio_condition["reference"]):
                    verdict = "PASS" if observed <= limit else "FAIL"
                radio["sampling_check"] = dict(**radio_condition, measured_s=observed, verdict=verdict)
            results = {"radio_report": radio}
        else:
            results = compute_metrics(df, l_threshold_ms, f_up, gnss_mode, recording_gap_s)
    except ValueError as exc:
        radio_errors = {
            "timestamps": ("Потрібні дві або більше коректних часових міток у порядку зростання." if ua else
                           "At least two valid, increasing recording timestamps are required."),
            "statuses": "Пропущено стан борту або землі." if ua else "Missing air or ground status.",
        }
        st.error(radio_errors.get(str(exc), str(exc)))
        finish_page()

    if results is not None:
        results["inputs"] = run_inputs
        results["dataset_hash"] = dataset_hash
        st.session_state.last_results = results
        st.session_state.calculation_scope = calculation_scope
        saved_review = st.session_state.get("project_review", {})
        same_review = st.session_state.get("project_review_signature") in (
            review_signature(calculation_scope), review_signature((run_inputs, evidence_context)))
        for key in REVIEW:
            st.session_state.pop(key, None)
            if key in saved_review and (same_review or key in ("reviewer", "review_notes")):
                st.session_state[key] = saved_review[key]
    else:
        st.error(('Перевірте вхідні дані для розрахунку показників.' if ua else 'Check the inputs for this calculation.'))
        finish_page()

# -----------------------------------------------------------------------------
# EXECUTION GUARD: RESULTS ARE SHOWN ONLY AFTER THE BUTTON IS CLICKED
# -----------------------------------------------------------------------------
results = st.session_state.last_results
if results is not None and not is_radio:
    with panels["analysis"].expander("Рецензування звіту" if ua else "Report review", key="review_panel"):
        with st.container(border=True, key="fields_reviewer"):
            reviewer_name = st.text_input(('Ім’я рецензента' if ua else 'Reviewer name'), key="reviewer")
            review_notes = st.text_area(('Коментарі та умови перевірки' if ua else 'Review notes and conditions'), key="review_notes")
        st.markdown(('**Перевірки рецензента**' if ua else '**Reviewer checks**'))
        st.checkbox(('Звірено джерела та застосовність до операції' if ua else 'Sources and applicability to the operation reviewed'), key="review_norms")
        st.checkbox(('Звірено часовий інтервал і контрольну суму файла (SHA-256)' if ua else 'Recording interval and SHA-256 digest checked'), key="review_window")
        st.checkbox(('Перевірено початкове число симуляції Монте-Карло' if ua else 'Monte Carlo random seed checked'), key="review_seed")

def offer_mission_pdf(report, packet_results=None):
    with panels["report"]:
        pdf_download(report, ua, packet_results)


if results and is_radio:
    results["radio_report"]["evidence_context"] = evidence_context
refresh_report = (active == "report" and results and not is_radio
                  and results.get("report_language") != lang_code)
if active == "report" and results and not refresh_report:
    current_report = results.get("radio_report") or results.get("mission_pdf_report")
    if current_report:
        if not is_radio:
            current_report.update(reviewer=reviewer_name, review_notes=review_notes)
            current_report["reviewer_confirmations"] = dict(regulatory_review=st.session_state.review_norms,
                                                           log_window_and_hash=st.session_state.review_window,
                                                           fixed_seed=st.session_state.review_seed)
        show_mission_report(current_report, None if is_radio else results)
elif active == "report" and uploaded_file is not None and results is None:
    st.caption("Потрібен розрахунок для поточних даних." if ua else "Calculate results for the current inputs.")
if active != "analysis" and not refresh_report:
    finish_page()
if results is None or results["inputs"] != run_inputs:
    if monitor_selected:
        st.caption(pilot_question + " " + pilot_next)
    st.info("Натисніть «Розрахувати» для поточного файлу й параметрів."
            if lang_code == "ua" else "Calculate results for the current file and settings.")
    finish_page()

# -----------------------------------------------------------------------------
# MAIN DASHBOARD LAYOUT
# -----------------------------------------------------------------------------
if is_radio:
    offer_mission_pdf(results["radio_report"])
    show_assessment_overview(results["radio_report"])
    show_radio_session(df, results["radio_report"], ua)
    show_evidence_gaps(evidence_context, ua)
    finish_page()

availability = results['availability']
continuity = results['continuity']
f_L = results['f_L']
c2_data_completeness = results['c2_data_completeness']
f_gnss = results['f_gnss']
R_C2 = results['R_C2']
R_C2_pct = results['R_C2_pct']
R_C2_min_pct = results['R_C2_min_pct']
R_C2_min_component = results['R_C2_min_component']
R_C2_min_pct = results['R_C2_min_pct']
R_C2_min_component = results['R_C2_min_component']
l_p95 = results['l_p95']
w_A, w_C, w_L, w_I = results['w_A'], results['w_C'], results['w_L'], results['w_I']
latencies = results['latencies']
l_threshold_ms = results['l_threshold_ms']
f_up = results['f_up']

ua = lang_code == "ua"
lang_idx = 0 if ua else 1
inputs = results["inputs"]
profile_name = inputs["scenario"] or inputs["network"]
scope = profile_labels[profile_name]
if not profile_name and st.session_state.get("packet_limit_mode") in config.SCENARIO_PRESETS:
    name = st.session_state.packet_limit_mode
    scope = ("Інженерний профіль порога L₉₅ · " if ua else "Engineering L₉₅ limit profile · ") + config.SCENARIO_PRESETS[name]["label"][lang_code]

if inputs.get("profile_values_overridden"):
    scope += " · " + ("значення оператора" if ua else "operator values")
blocking = [c for c in results["sanity_results"] if not c["passed"] and c["id"] in ("CHK-001", "CHK-002", "CHK-003")]
quality_reasons = []
for check in blocking:
    reason = check["details"]
    if not ua:
        reason = {
            "CHK-001": "Board timestamps are out of order",
            "CHK-002": f"Duplicate sequence numbers: {int(df['seq_id'].duplicated().sum())}",
            "CHK-003": f"Recording duration {results['duration_s']:.3f} s is below 10 s",
        }[check["id"]]
    quality_reasons.append(check["id"] + " · " + reason)
sequence_known = sequence == "single" and df["seq_id"].is_monotonic_increasing and (df["seq_id"] % 1 == 0).all()
sequence_note = ("Для повноти потрібен підтверджений послідовний лічильник одного потоку без скидань."
                 if ua else "Completeness requires a verified sequential counter for one stream without resets.")
requirement_results = []
for req in config.REQUIREMENT_REGISTER:
    key = req["metric_key"]
    value = results.get(key)
    limit = req["target_val"]
    source = req["source"][lang_idx]
    measure = req["title"][lang_idx]
    if key == "i_gnss" and "gnss_fix_type" in df:
        value = (df["gnss_fix_type"] >= 3).mean()
    elif key == "l_p95":
        limit = l_threshold_ms
        if inputs.get("profile_values_overridden"):
            source = "Інженерна межа оператора для вибраного пресета." if ua else "Operator engineering limit overriding the selected preset."
        elif inputs["scenario"]:
            source = ("Авторський профіль місії · " if ua else "Author's mission preset · ") + profiles[profile_name]["label"][lang_code]
        elif inputs["network"]:
            source = ("Авторський мережевий профіль · " if ua else "Author's network preset · ") + profiles[profile_name]["label"][lang_code]
        else:
            source = "Поріг тесту з форми або JSON місії. Порівнюємо L₉₅ додаткової затримки після корекції базового зсуву. Для часу до індикації потрібне окреме вимірювання." if ua else "Test limit from the form or mission JSON. Applies to L₉₅ excess delay after baseline correction. Time to pilot indication requires separate measurement."
        if not profile_name:
            mode = st.session_state.get("packet_limit_mode", "manual")
            if mode in config.SCENARIO_PRESETS:
                source = ("Авторський інженерний поріг L₉₅ · " if ua else "Engineering L₉₅ preset · ") + config.SCENARIO_PRESETS[mode]["label"][lang_code]
            elif st.session_state.get("packet_limit_reference", "").strip():
                source = ("Підставу межі вказав оператор · " if ua else "Limit basis supplied by the operator · ") + st.session_state.packet_limit_reference.strip()
        source += (" Метод: від різниці часу приймання та борту віднімаємо 5-й перцентиль цих різниць у записі, застосовуємо нижню межу 1 мс і визначаємо L₉₅." if ua else
                   " Method: subtract the recording’s fifth percentile of receive-minus-onboard time from each difference, floor at 1 ms, then calculate L₉₅.")
    elif key == "availability":
        measure += f" ({results['unique_count']}/{results['expected_count']}, {f_up:g} {'Гц' if ua else 'Hz'})"
    elif key == "continuity":
        measure += f" (Δt > {recording_gap_s:g} {'с' if ua else 's'})"
        if inputs["recording_gap_reference"]:
            source += (" Підставу межі інтервалу вказав оператор · " if ua else " Interval threshold basis supplied by the operator · ") + inputs["recording_gap_reference"]
    if value is None or pd.isna(value):
        verdict = "NOT ASSESSABLE"
        value = None
    else:
        value = float(value)
        passed = value <= limit if req["type"] == "max" else value >= limit
        verdict = "PASS" if passed else "FAIL"
    if blocking or (key in ("c2_data_completeness", "r_min", "r_linear") and not sequence_known):
        verdict = "NOT ASSESSABLE"
    requirement_results.append(dict(id=req["id"], measurement=measure, value=value,
                                    limit=limit, comparison=req["type"], unit=req["unit"],
                                    verdict=verdict, source=source, scenario=scope, role=req["role"]))


def display_value(row, field):
    number = row[field]
    if number is None:
        return "немає вимірювання" if ua else "no measurement"
    if row["unit"] == "fraction":
        number *= 100
    unit = ("мс" if ua else "ms") if row["unit"] == "ms" else "%"
    return f"{number:.3f}".rstrip("0").rstrip(".") + " " + unit


def comparison_text(row):
    operator = "≤" if row["comparison"] == "max" else "≥"
    threshold = "поріг" if ua else "limit"
    return f"{row['measurement']} – **{display_value(row, 'value')}** ({threshold} {operator} {display_value(row, 'limit')})"


gates = [row for row in requirement_results if row["role"] == "gate"]
failed_gates = [row for row in gates if row["verdict"] == "FAIL"]
constraint_violations = [comparison_text(row).replace("**", "") for row in failed_gates]
if failed_gates:
    status = config.STATUS_FAIL
elif all(row["verdict"] == "PASS" for row in gates):
    status = config.STATUS_PASS
else:
    status = config.STATUS_NOT_ASSESSABLE

overview_slot = st.container()

origin_text = ("Синтетичний запис" if ua else "Synthetic recording") if is_synthetic else (
    "Походження запису не підтверджено" if ua else "Recording origin unverified")
recording_summary = [f"{dataset_name} · {results['sample_count']} " +
                     ("повідомлень" if ua else "messages") + f" · {results['duration_s']:g} s · {origin_text} · {scope}"]
# Use the same assessed rows for screen, PDF and JSON, including quality gates.
for row in gates:
    if row["id"] == "C2-LAT-001" or row["verdict"] == "FAIL":
        detail = verdict_text(row["verdict"], ua) + " · " + comparison_text(row).replace("**", "")
        if row["id"] == "C2-LAT-001" and row["verdict"] == "FAIL":
            excess = row["value"] - row["limit"]
            detail += (f". Перевищення – {excess:g} мс." if ua else f". Exceeds the limit by {excess:g} ms.")
            if all(g["verdict"] == "PASS" for g in gates if g["id"] != row["id"]):
                detail += (" Інші три перевірки пройдено." if ua else " The other three checks passed.")
        recording_summary.append(detail + " · " + row["source"])
with st.expander("Докладні умови перевірки телеметрії" if ua else "Telemetry check details"):
    for line in recording_summary:
        st.write(line)
    if monitor_selected:
        st.caption(pilot_question + " " + pilot_next)
if not sequence_known:
    st.info(sequence_note)
reception_summary = (("Найдовша пауза між отриманими повідомленнями на землі" if ua else
                      "Longest interval between messages received on the ground") +
                     f" · {results['max_reception_gap_s']:g} " + ("с" if ua else "s"))
delay_rows = delay_correction_rows(results["raw_p95_ms"], results["baseline_p05_ms"], l_p95, ua)
delay_note = (
    "Щоб оцінити додаткову затримку повідомлень, програма віднімає від кожної різниці часових міток "
    "базове значення, визначене за даними цього запису. Значення, менші за 1 мс, програма прирівнює до 1 мс. "
    "Для визначення абсолютної затримки потрібні відомості про синхронізацію годинників борту й наземної "
    "станції та її похибку за час запису."
    if ua else
    "To estimate excess delay, the software subtracts the baseline for this recording from each timestamp difference. "
    "It sets values below 1 ms to 1 ms. Measuring absolute one-way delay requires evidence of clock synchronisation "
    "between the aircraft and the ground station, including its uncertainty during the recording."
)
show_delay_correction(delay_rows, delay_note)
diagnostic = None
phase = None
if not blocking:
    diagnostic = exceedances(latencies, df["seq_id"], l_threshold_ms, sequence_known)
    diagnostic.update(delay_extremes(latencies, df["seq_id"], results["board_time_ms"]))
    show_summary_table("Додаткова затримка повідомлень" if ua else "Excess message delay",
                       diagnostic_rows(diagnostic, results["max_reception_gap_s"], ua), "#385D8A")
    st.write(delay_advice(diagnostic, results["max_reception_gap_s"], ua))
    st.caption(event_note(ua))
    seconds = (results["board_time_ms"] - results["board_time_ms"][0]) / 1000
    timeline = go.Figure(go.Scattergl(x=seconds, y=latencies, mode="markers", marker=dict(size=4),
                                     name="Повідомлення" if ua else "Messages"))
    levels = {}
    for value, name in [(l_threshold_ms, "Межа" if ua else "Limit"),
                        (l_p95, "L₉₅"), (diagnostic["l_p99_ms"], "L₉₉")]:
        levels.setdefault(value, []).append(name)
    for value, names in levels.items():
        timeline.add_scatter(x=[0, seconds[-1]], y=[value, value], mode="lines",
                             line=dict(dash="dash", color="#ad3030" if value == l_threshold_ms else "#385D8A"),
                             name=" / ".join(names) + f" · {value:g}")
    timeline.add_scatter(x=[diagnostic["first_max_elapsed_s"]], y=[diagnostic["max_delay_ms"]],
                         mode="markers", marker=dict(size=10, color="#bc5800", symbol="diamond"),
                         name=f"Max · № {diagnostic['first_max_seq']}")
    timeline.update_layout(font=dict(family="Calibri, Arial, DejaVu Sans, sans-serif"), legend=dict(orientation="h", y=1.03, yanchor="bottom"))
    timeline.update_layout(xaxis_title="Час борту від початку, с" if ua else "Elapsed onboard time (s)",
                           yaxis_title="Додаткова затримка, мс" if ua else "Excess delay (ms)")
    st.plotly_chart(timeline, width="stretch")
if phase_windows is not None:
    phase = ({"error": "quality"} if blocking else compare_phases(df, phase_windows, l_threshold_ms, sequence_known))
    show_summary_table("Порівняння ділянок одного запису" if ua else "Comparison of phases within the recording", phase_rows(phase, ua), "#385D8A")

wait_result = ground_wait(df, wait_config, ua)
show_wait(wait_result, ua)
st.write(reception_summary)
st.caption("Тривалість паузи визначено за часом приймання двох послідовних повідомлень на наземній станції." if ua else
           "Measured on the receiver clock between two recorded arrivals.")
missing_run = None
seq_ids = df["seq_id"]
run_label = ("Найдовша серія відсутніх номерів у записі" if ua else
             "Longest run of missing sequence numbers in the recording")
if sequence_known and seq_ids.is_unique and df["timestamp_board_ms"].is_monotonic_increasing:
    from itertools import pairwise
    missing_run = max(right - left - 1 for left, right in pairwise(map(int, seq_ids)))
    run_summary = f"{run_label} · {missing_run}"
else:
    run_summary = run_label + (" · Не визначено. Підтвердьте нумерацію одного потоку, перевірте порядок записів і дублікати, розгорніть циклічний лічильник та відокремте перезапуски."
                              if ua else " · Undetermined. Confirm single-stream numbering, check record order and duplicates, unwrap a rolling counter and separate restarts.")
st.write(run_summary)
gap = results["longest_gap"]
gap_summary = None
if gap:
    start_ms = np.format_float_positional(gap["start_board_ms"], trim="-")
    end_ms = np.format_float_positional(gap["end_board_ms"], trim="-")
    gap_summary = (("Найдовша перерва між записами" if ua else "Longest recording gap") +
                   f" · {gap['duration_s']:g} s · {start_ms} → {end_ms} ms" +
                   (" (годинник борту)" if ua else " (board clock)"))
    st.write(gap_summary)
with st.expander("Підстави підсумкового висновку" if ua else "Overall decision criteria"):
    for row in gates:
        st.markdown(f"**{verdict_text(row['verdict'], ua)}** · {comparison_text(row)}")
        st.caption(row["source"])
st.caption("Висновок стосується завантаженого файла за вибраних параметрів."
           if ua else "This decision applies to the uploaded log and the selected settings.")
show_evidence_gaps(evidence_context, ua)
st.markdown("---")

# Keep the overview units and descriptions consistent with the evidence record.
overview = [row for row in requirement_results if row["id"] in
            ("C2-AVA-001", "C2-CON-001", "C2-INT-001", "C2-LAT-001")]
overview_columns = st.columns(len(overview) + 1)
for col, row in zip(overview_columns, overview):
    col.metric(row["measurement"], display_value(row, "value"), help=row["source"])
overview_columns[-1].metric("GNSS · " + (inputs["gnss_mode"] if ua else inputs["gnss_mode"].replace(" м)", " m)")) if inputs["gnss_mode"] else "GNSS",
                            f"{f_gnss * 100:.1f} %" if "gnss_fix_type" in df else "–")
st.markdown("---")

# -----------------------------------------------------------------------------
# CHARTS & DIAGNOSTICS SECTION
# -----------------------------------------------------------------------------
tab_summary, tab_sensitivity, tab_monte_carlo, tab_telemetry, tab_matrix, tab_docs = st.tabs([
    t["tab_analysis"],
    t["tab_sensitivity"],
    t["tab_monte_carlo"],
    t["tab_telemetry"],
    "📋 Критерії та звіт" if ua else "📋 Criteria and evidence",
    ('Джерела та межі перевірки' if ua else 'Sources and assessment scope')
])

with tab_summary:
    st.subheader("Дослідницькі індекси" if ua else "Research indices")
    show_weights((w_A, w_C, w_L, w_I), ua)
    agg, weakest = st.columns(2)
    agg.metric("R_C2", f"{R_C2_pct:.1f}%")
    weakest.metric("R_C2_min", f"{R_C2_min_pct:.1f}%")
    col_chart1, col_chart2 = st.columns(2)
    with col_chart1:
        st.subheader(t["latency_distribution"])
        counts, edges = np.histogram(latencies, bins=50)
        latency_histogram = {"edges": edges.tolist(), "counts": counts.tolist()}
        fig_lat = go.Figure(go.Bar(x=(edges[:-1]+edges[1:])/2, y=counts, width=np.diff(edges)))
        fig_lat.update_layout(xaxis_title=t["latency_xlabel"], yaxis_title=t["latency_ylabel"])
        fig_lat.add_vline(x=l_threshold_ms, line_dash="dash", line_color="red", annotation_text=t["threshold_annotation"].format(l_threshold_ms))
        st.plotly_chart(fig_lat, width='stretch')

    with col_chart2:
        st.subheader(t["radar_title"])
        categories = t["radar_categories"]
        values, target_values = config.packet_radar_profile(results)
        fig_radar = go.Figure()
        # Add current performance trace
        fig_radar.add_trace(go.Scatterpolar(r=values + [values[0]], theta=categories + [categories[0]], fill='toself', name=t["current_board"]))

        # Show the engineering comparison targets
        fig_radar.add_trace(go.Scatterpolar(
            r=target_values + [target_values[0]],
            theta=categories + [categories[0]],
            name="Інженерні цілі" if ua else "Engineering targets",
            mode='lines+markers',
            line=dict(color='red', dash='dash', width=2),
            marker=dict(color='red', size=6)
        ))

        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            showlegend=True
        )
        st.plotly_chart(fig_radar, width='stretch')

with tab_sensitivity:
    st.subheader(('Чутливість до вагових коефіцієнтів' if ua else 'Sensitivity to weighting factors'))
    delta = config.SENSITIVITY_DELTA
    st.caption(f"До однієї ваги додаємо {delta:.2f}, потім нормуємо всі ваги до суми 1."
               if ua else f"Add {delta:.2f} to one weight, then normalise all weights to sum to 1.")
    change_label = "Зміна, в. п." if ua else "Change, percentage points"
    base_weights = np.array([w_A, w_C, w_L, w_I])
    metrics = np.array([availability, continuity, f_L, c2_data_completeness])

    factors = [t["availability"], t["continuity"], t["latency"], t["integrity"]]
    sens_data = []

    for i, factor_name in enumerate(factors):
        # 1. Додаємо delta до i-ї ваги
        w_temp = base_weights.copy()
        w_temp[i] += delta

        # 2. Нормуємо вектор, щоб сума ваг строго дорівнювала 1.0
        w_norm = w_temp / np.sum(w_temp)

        # 3. Обчислюємо коректне значення R_C2 (не перевищує 1.0)
        r_c2_sens = np.sum(w_norm * metrics)

        sens_data.append({
            "Factor": f"{factor_name} (+{delta:.2f})",
            "R_C2 (%)": r_c2_sens * 100.0,
            change_label: round(float(r_c2_sens - R_C2) * 100.0, 10)
        })

    df_sens = pd.DataFrame(sens_data)
    fig_sens = px.bar(
        df_sens,
        x="Factor",
        y="R_C2 (%)",
        text_auto='.2f',
        color=change_label if df_sens[change_label].abs().max() > 0 else None,
        color_continuous_scale="Viridis"
    )
    fig_sens.add_hline(y=config.R_C2_THRESHOLD_PCT, line_dash="dash", line_color="red",
                       annotation_text="Дослідницький орієнтир" if ua else "Research reference")
    fig_sens.update_layout(yaxis_range=[0, 105], xaxis_title="Показник" if ua else "Indicator")
    st.plotly_chart(fig_sens, width='stretch')

with tab_monte_carlo:
    st.subheader(t["monte_carlo_title"])
    mc = None
    if blocking or not sequence_known:
        st.info("Для розподілу підтвердьте нумерацію одного потоку й усуньте помилки у вхідних даних."
                if ua else "Confirm single-stream numbering and resolve blocking recording checks to simulate scores.")
    else:
        if "packet_mc" not in results:
            from functools import partial
            results["packet_mc"] = simulate_packet_delay(df, l_threshold_ms, f_up, gnss_mode, seed,
                                                         partial(compute_metrics, gap_limit_s=recording_gap_s))
        mc = results["packet_mc"]
        st.caption(("Початкове число генератора Монте-Карло" if ua else "Monte Carlo random seed") + f" · {mc['seed']}")
        edges = np.asarray(mc["bin_edges"])
        chart = go.Figure(go.Bar(x=(edges[:-1] + edges[1:]) / 2, y=mc["bin_counts"], width=np.diff(edges)))
        xticks, dy, ymax = histogram_axes(mc)
        chart.update_traces(marker_color="#1477ca", showlegend=False)
        for label, value, colour, dash, bottom, top in histogram_markers(mc, ua):
            chart.add_trace(go.Scatter(x=[value, value], y=[bottom*ymax, top*ymax],
                                       mode="lines", line=dict(color=colour, dash=dash, width=2),
                                       name=f"{label} · {value:.2f}", hoverinfo="name"))
        chart.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02))
        chart.update_xaxes(range=histogram_range(mc), tickvals=xticks)
        chart.update_yaxes(range=[0, ymax], dtick=dy)
        chart.update_layout(xaxis_title="R_C2, бали" if ua else "R_C2, points",
                            yaxis_title="Кількість симуляцій" if ua else "Simulation count")
        st.plotly_chart(chart, width="stretch")
        mean_col, median_col, interval_col = st.columns(3)
        mean_col.metric("Середнє моделі" if ua else "Model mean", f"{mc['mean_pct']:.2f}")
        median_col.metric("Медіана моделі" if ua else "Model median", f"{mc['median_pct']:.2f}")
        interval_col.metric("Центральні 95 % симуляцій" if ua else "Central 95% of simulations",
                            f"{mc['p025_pct']:.2f}–{mc['p975_pct']:.2f}")
        st.caption(simulation_caption(mc, ua))
        st.caption(placement_caption(mc, ua))

with tab_telemetry:
    positions = recording_positions(df)
    results["positions"] = positions.to_numpy()
    if not positions.empty:
        st.subheader(t["flight_map"])
        st.map(positions, size=10)
    st.subheader(t["raw_log"])
    st.dataframe(df.head(20))

with tab_matrix:
    st.header(('Простежуваність вимог і доказів' if ua else 'Requirements and supporting evidence'))
    st.caption(scope)
    
    res = results
    
    # ---------------------------------------------------------------------
    # БЛОК 1: EVIDENCE METADATA & DATA SANITY REPORT
    # ---------------------------------------------------------------------
    st.subheader(('1. Якість вхідних даних' if ua else '1. Recording and data quality'))
    m_col1, m_col2, m_col3 = st.columns(3)
    m_col1.metric("Контрольна сума файла (SHA-256)" if ua else "Recording hash (SHA-256)", res.get("dataset_hash", "N/A"))
    m_col2.metric(('Кількість повідомлень' if ua else 'Message count'), f"{res.get('sample_count', 0):,}")
    m_col3.metric(('Тривалість запису' if ua else 'Recording duration'), f"{res.get('duration_s', 0.0):.1f} " + ('с' if ua else 's'))
    
    st.caption(("Бортовий час" if ua else "Aircraft time") + f" · {res['board_start_ms']:g}–{res['board_end_ms']:g} " + ("мс" if ua else "ms"))
    
    # Таблиця Control Checks
    quality_rules = {
        "CHK-001": ("Кількість зменшень мітки часу борту = 0", "Decreasing board timestamps = 0"),
        "CHK-002": ("Дублікати seq_id = 0", "Duplicate seq_id count = 0"),
        "CHK-003": ("Тривалість ≥ 10 с", "Duration ≥ 10 s"),
        "CHK-004": ("Від’ємні різниці часових міток = 0", "Negative timestamp differences = 0"),
        "CHK-005": (f"Відхилення від {f_up:g} Гц ≤ 50%", f"Deviation from {f_up:g} Hz ≤ 50%"),
    }
    check_values = [int(df["timestamp_board_ms"].diff().lt(0).sum()), int(df["seq_id"].duplicated().sum()),
                    res["duration_s"], int((df["timestamp_server_ms"] < df["timestamp_board_ms"]).sum()),
                    abs((len(df) - 1) / res["duration_s"] - f_up) / f_up * 100]
    quality_source = "Авторські перевірки якості вхідного CSV" if ua else "Author's input CSV quality rules"
    quality = []
    for check, value, unit in zip(res["sanity_results"], check_values, ["count", "count", "s", "count", "%"]):
        quality.append(dict(**check, measurement=quality_rules[check["id"]][lang_idx], value=value,
                            unit=unit, source=quality_source, scenario=scope))
    st.caption(f"{quality_source} · {scope}")
    st.table(pd.DataFrame([{
        "ID": c["id"], ("Умова" if ua else "Check"): c["measurement"],
        ("Значення" if ua else "Value"): f"{c['value']:.3f}".rstrip("0").rstrip(".") + (" %" if c["unit"] == "%" else ""),
        ("Статус" if ua else "Status"): verdict_text("PASS" if c["passed"] else "FAIL", ua)
    } for c in quality]))

    st.subheader("2. Критерії оцінювання" if ua else "2. Screening criteria")
    st.caption(scope)
    def show_criterion(row):
        st.markdown(f"**{verdict_text(row['verdict'], ua)}** · {comparison_text(row)}")
        st.caption(f"{row['id']} · {row['source']}")

    st.markdown("**Перевірка показників потоку телеметрії**" if ua else "**Core packet recording checks**")
    for row in gates:
        show_criterion(row)

    st.info(("**Наземна станція.** " if ua else "**Ground station.** ") + wait_summary(wait_result, ua))
    st.markdown("**Додаткові вимірювання**" if ua else "**Additional measurements**")
    for row in requirement_results:
        if row["role"] == "context" and row["id"] != "C2-MIN-001":
            show_criterion(row)
    st.markdown("---")

    # ---------------------------------------------------------------------
    # БЛОК 3: AGGREGATION MODEL COMPARISON
    # ---------------------------------------------------------------------
    st.subheader("3. Дослідницьке порівняння чотирьох пакетних показників" if ua else
                 "3. Research comparison of four packet indicators")
    st.caption(
        "Три моделі оцінюють той самий потік у балах зі 100. Вони враховують частку отриманих повідомлень, "
        "час поза тривалими бортовими інтервалами, оцінку додаткової затримки та повноту нумерації. "
        "Очікування між оновленнями на землі показано окремо в розділі 2 «Критерії оцінювання»." if ua else
        "The three models score the same stream in points out of 100. They use the share of expected messages "
        "received, time outside long onboard gaps, the excess delay score and sequence completeness. "
        "See section 2, Screening criteria, for waiting time between ground updates."
    )

    def score_out_of_100(score):
        value = f"{score:.1f}".rstrip("0").rstrip(".")
        return (value.replace(".", ",") if ua else value) + " / 100"

    a_col1, a_col2, a_col3 = st.columns(3)
    a_col1.metric(
        ('Лінійна зважена сума (R_linear)' if ua else 'Weighted sum (R_linear)'),
        score_out_of_100(res["r_linear"]),
        help=config.AGGREGATION_MODELS["linear"]["description"] if ua else "Sum of component scores multiplied by their weights."
    )
    a_col2.metric(
        ('Геометричне середнє (R_geom)' if ua else 'Geometric mean (R_geom)'),
        score_out_of_100(res["r_geom"]),
        help=config.AGGREGATION_MODELS["geometric"]["description"] if ua else "Weighted geometric mean of the component scores."
    )
    a_col3.metric(
        ('Мінімум (R_min)' if ua else 'Minimum (R_min)'),
        score_out_of_100(res["r_min"]),
        help=config.AGGREGATION_MODELS["minimum"]["description"] if ua else "Lowest of the component scores."
    )
    
    st.markdown("---")
    
    # ---------------------------------------------------------------------
    # БЛОК 4: BOTTLENECK DIAGNOSTICS & CORRECTIVE ACTIONS
    # ---------------------------------------------------------------------
    st.subheader(('4. Відхилення та наступні дії' if ua else '4. Deviations and next steps'))
    
    if blocking or not sequence_known:
        st.info("Перевірте придатність запису перед інтерпретацією діагностики." if ua else
                "Review recording suitability before interpreting diagnostics.")
    elif failed_gates:
        follow_up = {
            "C2-AVA-001": ("Звірте очікувану частоту з конфігурацією потоку.", "Check the expected rate against the stream configuration."),
            "C2-CON-001": ("Зіставте час перерв із незалежним записом того самого сеансу.", "Compare the gaps with an independent record of the same session."),
            "C2-LAT-001": ("Перевірте парність часових міток і підставу тестового порога.", "Check timestamp pairing and the basis for the test threshold."),
            "C2-INT-001": ("Перевірте область дії лічильника та пропуски в послідовності.", "Check the counter scope and sequence gaps."),
        }
        for criterion in failed_gates:
            st.write(comparison_text(criterion))
            st.caption(follow_up[criterion["id"]][lang_idx])
    else:
        st.success("У цьому записі чотири показники пройшли технічну перевірку." if ua else "All four indicators passed the technical checks for this recording.")
        
    st.markdown("---")
    
    # ---------------------------------------------------------------------
    # БЛОК 5: HUMAN REVIEWER SIGN-OFF & EXPORT
    # ---------------------------------------------------------------------
    st.subheader(('5. Експорт технічного звіту' if ua else '5. Technical report export'))
    
    # Формування підписаного JSON-звіту для завантаження
    export_report = {
        "tool_version": config.TOOL_VERSION,
        "evidence_context": evidence_context,
        "reviewer": reviewer_name,
        "review_notes": review_notes,
        "dataset_hash": res.get("dataset_hash"),
        "dataset_name": dataset_name,
        "sample_count": res["sample_count"],
        "duration_s": res["duration_s"],
        "board_start_ms": res["board_start_ms"],
        "board_end_ms": res["board_end_ms"],
        "time_window": res["time_window_str"],
        "inputs": res["inputs"],
        "status_scope": "technical_recording_checks",
        "recording_summary": recording_summary,
        "status": status.split(" (", 1)[0],
        "quality_reasons": quality_reasons + ([] if sequence_known else [sequence_note]),
        "longest_gap": gap,
        "max_reception_gap_s": results["max_reception_gap_s"],
        "longest_missing_sequence_run": missing_run,
        "latency_histogram": latency_histogram,
        "sensitivity": [float(row["R_C2 (%)"]) for row in sens_data] if sequence_known and not blocking else [],
        "excess_delay_events": diagnostic,
        "phase_comparison": phase,
        "ground_wait": wait_result,
        "delay_rows": delay_rows,
        "delay_summary": "\n".join(f"{label} – {value}" for label, value in delay_rows),
        "delay_note": delay_note,
        "missing_sequence_run_summary": run_summary,
        "reception_gap_summary": reception_summary,
        "gap_summary": gap_summary,
        "monte_carlo": mc,
        "constraint_violations": constraint_violations,
        "requirements": requirement_results,
        "reviewer_confirmations": {
            "regulatory_review": st.session_state.review_norms,
            "log_window_and_hash": st.session_state.review_window,
            "fixed_seed": st.session_state.review_seed,
        },
        "metrics": {
            "availability": res.get("availability"),
            "continuity": res.get("continuity"),
            "raw_p95_ms": res["raw_p95_ms"],
            "baseline_p05_ms": res["baseline_p05_ms"],
            "l_p95_ms": res.get("l_p95"),
            "l_p99_ms": diagnostic["l_p99_ms"] if diagnostic else None,
            "max_delay_ms": diagnostic["max_delay_ms"] if diagnostic else None,
            "c2_completeness": res.get("c2_data_completeness"),
            "R_linear_pct": res.get("r_linear"),
            "R_geom_pct": res.get("r_geom"),
            "R_min_pct": res.get("r_min")
        },
        "control_checks": quality
    }

    report_json_bytes = json.dumps(export_report, ensure_ascii=False, indent=2).encode('utf-8')
    results["mission_pdf_report"] = export_report
    results["report_language"] = lang_code
    if refresh_report:
        st.rerun()
    with overview_slot:
        show_assessment_overview(export_report)
    offer_mission_pdf(export_report, results)

    st.download_button(
        label="Завантажити технічний звіт (JSON)" if ua else "Download technical report (JSON)",
        data=report_json_bytes,
        file_name=f"c2_evidence_report_{res.get('dataset_hash', 'log')}.json",
        mime="application/json",
        width="stretch"
    )

with tab_docs:
    st.header("Джерела та межі перевірки" if ua else "Sources and scope")
    st.write("Вибраний профіль визначає межі, з якими програма порівнює обчислені показники. Для оцінки OSO №06 звірте матеріали "
             "оператора й розробника для SAIL вашої операції."
             if ua else "A preset sets the technical comparison conditions for the recording. Review the operator "
             "and designer evidence for your operation’s SAIL when assessing OSO #06.")
    st.markdown(f"[EASA · SORA 2.5 · Table 14]({config.SORA_TABLE_14})")

# -----------------------------------------------------------------------------
# FOOTER
# -----------------------------------------------------------------------------
st.markdown("---")
st.caption(t["footer"])

download_mission(file_panel, ua)
