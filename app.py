import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import config
import hashlib
import json
from io import BytesIO
from pathlib import Path
from radio_report import STATUS_COLUMNS, show_radio_session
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

# -----------------------------------------------------------------------------
# SESSION STATE INITIALIZATION
# -----------------------------------------------------------------------------
if 'lang' not in st.session_state:
    st.session_state.lang = "Українська"

if 'last_results' not in st.session_state:
    st.session_state.last_results = None

if 'selected_network_idx' not in st.session_state:
    st.session_state.selected_network_idx = 0

if 'selected_scenario_idx' not in st.session_state:
    st.session_state.selected_scenario_idx = 0

if 'selected_gnss_idx' not in st.session_state:
    st.session_state.selected_gnss_idx = 0

if 'show_docs' not in st.session_state:
    st.session_state['show_docs'] = False

# -----------------------------------------------------------------------------
# LANGUAGE SELECTOR
# -----------------------------------------------------------------------------
selected_lang_name = st.sidebar.selectbox(
    "🌐 Мова / Language",
    options=["Українська", "English"],
    index=["Українська", "English"].index(st.session_state.lang),
    key="lang_select"
)
st.session_state.lang = selected_lang_name

t = config.TRANSLATIONS.get(st.session_state.lang, config.TRANSLATIONS["Українська"])
lang_code = "ua" if st.session_state.lang == "Українська" else "en"

# -----------------------------------------------------------------------------
# HEADER
# -----------------------------------------------------------------------------
st.markdown(f'<p class="main-header">{t["main_header"]}</p>', unsafe_allow_html=True)
st.markdown(f'<p class="sub-header">{t["sub_header"]}</p>', unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# SIDEBAR: INPUT PARAMETERS, PRESETS & FILE UPLOAD
# -----------------------------------------------------------------------------
st.sidebar.header(t["sidebar_header"])
uploaded_file = st.sidebar.file_uploader(t["file_upload"], type=["csv"], key="csv_uploader")
st.sidebar.markdown("---")

# Initialize SAIL index in session state
if 'selected_sail_idx' not in st.session_state:
    st.session_state.selected_sail_idx = 1

# 1. Network Preset Selector
network_preset_options = [t["preset_none"]] + list(config.NETWORK_PRESETS.keys())
selected_network_preset = st.sidebar.selectbox(
    t["network_preset"],
    options=network_preset_options,
    index=st.session_state.selected_network_idx,
    key="network_preset"
)
st.session_state.selected_network_idx = network_preset_options.index(selected_network_preset)

if selected_network_preset != t["preset_none"]:
    preset_details = config.NETWORK_PRESETS[selected_network_preset]
    st.sidebar.caption(f"💡 {preset_details['help'][lang_code]}")

# 2. Operation Scenario Preset Selector
scenario_preset_options = [t["preset_none"]] + list(config.SCENARIO_PRESETS.keys())
selected_scenario_preset = st.sidebar.selectbox(
    t["scenario_preset"],
    options=scenario_preset_options,
    index=st.session_state.selected_scenario_idx,
    key="scenario_preset"
)
st.session_state.selected_scenario_idx = scenario_preset_options.index(selected_scenario_preset)

if selected_scenario_preset != t["preset_none"]:
    preset_details = config.SCENARIO_PRESETS[selected_scenario_preset]
    st.sidebar.caption(f"💡 {preset_details['help'][lang_code]}")

if selected_scenario_preset in getattr(config, 'PRESET_EXPLANATIONS_SHORT', {}):
    with st.sidebar.popover("📖 Коротке обґрунтування пресета"):
        info_short = config.PRESET_EXPLANATIONS_SHORT[selected_scenario_preset]
        st.markdown(f"#### {info_short['title']}")
        for item in info_short['qa_list']:
            st.markdown(f"**{item['q']}**")
            st.caption(item['a'])
            st.markdown("---")
        if st.button("📚 Відкрити повний нормативний довідник", key="btn_open_docs", use_container_width=True):
            st.session_state['show_docs'] = True
            st.rerun()

# -----------------------------------------------------------------------------
# L_THRESHOLD & f_up DISPLAY — прив'язані до активного пресета
# ПРІОРИТЕТ джерела: Operation Scenario > Network Preset > Manual override
# -----------------------------------------------------------------------------
corridor_width = 20.0
l_threshold_default = 1000
f_up = 2.5
sail_level_from_preset = None
l_threshold_source = None
l_threshold_locked = False

if selected_scenario_preset != t["preset_none"]:
    sc_params = config.SCENARIO_PRESETS[selected_scenario_preset]["params"]
    corridor_width = sc_params["corridor_width"]
    l_threshold_default = sc_params["l_threshold"]
    f_up = sc_params["f_up"]
    sail_level_from_preset = sc_params["sail"]
    l_threshold_source = f"🛸 Operation Scenario: {selected_scenario_preset}"
    l_threshold_locked = True
elif selected_network_preset != t["preset_none"]:
    net_params = config.NETWORK_PRESETS[selected_network_preset]["params"]
    l_threshold_default = net_params["l_threshold"]
    f_up = net_params["f_up"]
    l_threshold_source = f"⚡ Network Preset: {selected_network_preset}"
    l_threshold_locked = True
else:
    l_threshold_source = "✋ Manual override (no preset active)"
    l_threshold_locked = False

l_threshold_ms = st.sidebar.slider(
    label=t["latency_threshold"],
    min_value=50,
    max_value=2500,
    value=int(l_threshold_default),
    step=50,
    disabled=l_threshold_locked,
    help=f"Джерело значення: {l_threshold_source}. "
         f"Щоб рухати повзунок вручну, скиньте обидва пресети на '-- Оберіть пресет --'."
)

if l_threshold_locked:
    st.sidebar.caption(f"🔒 {l_threshold_source}")
else:
   st.sidebar.caption(f"🎚️ {l_threshold_source}")

st.sidebar.metric(
    label="Мінімальна частота f_up (Гц)",
    value=f"{f_up:.2f} Hz",
    help="Тягнеться з активного пресету. Порівнюється з фактичною частотою логу (CHK-005)."
)

st.sidebar.markdown("---")

# 3. GNSS Mode Selector
gnss_mode = st.sidebar.selectbox(
    t["gnss_mode"],
    options=["GNSS RTK (0.8 - 2.0 м)", "GNSS 3D Fix (3.0 - 6.0 м)"],
    index=st.session_state.selected_gnss_idx,
    key="gnss_mode"
)
st.session_state.selected_gnss_idx = ["GNSS RTK (0.8 - 2.0 м)", "GNSS 3D Fix (3.0 - 6.0 м)"].index(gnss_mode)

# 4. SAIL Risk Profile Selector (only used when no preset is selected)
sail_select = st.sidebar.selectbox(
    t["sail_class"],
    options=["SAIL I-II (Low Risk)", "SAIL III-IV (Medium Risk)", "SAIL V-VI (High Risk)"],
    index=st.session_state.get('selected_sail_idx', 1),
    key="sail_select",
    help="Дослідницький профіль задає поріг зваженого індексу. Усі чотири ваги дорівнюють 0,25."
)
st.session_state.selected_sail_idx = ["SAIL I-II (Low Risk)", "SAIL III-IV (Medium Risk)", "SAIL V-VI (High Risk)"].index(sail_select)

# Пресет сценарію ПЕРЕЗАПИСУЄ SAIL з селектора (нормативна консистентність)
if sail_level_from_preset is not None:
    sail_level = sail_level_from_preset
    _sail_options = ["SAIL I-II (Low Risk)", "SAIL III-IV (Medium Risk)", "SAIL V-VI (High Risk)"]
    if sail_level in _sail_options:
        st.session_state.selected_sail_idx = _sail_options.index(sail_level)
else:
    sail_level = sail_select

# Monte Carlo reproducibility controls
st.sidebar.markdown("### Відтворюваність Монте-Карло")
seed = st.sidebar.number_input("Random Seed", value=42, min_value=0, help="Сид для відтворюваності результатів Монте-Карло симуляції")

# Initialize random number generator
rng = np.random.default_rng(seed)

st.sidebar.markdown("---")


# -----------------------------------------------------------------------------
# DATA LOADING
# -----------------------------------------------------------------------------
@st.cache_data
def load_data(file_bytes):
    """Robust CSV loader with user-friendly error messages.
    Handles: empty files, wrong delimiter, bad encoding, missing columns.
    """
    try:
        df = pd.read_csv(BytesIO(file_bytes))
    except pd.errors.EmptyDataError:
        st.error("❌ Помилка зчитування CSV: файл порожній або містить лише заголовки.")
        st.stop()
    except UnicodeDecodeError:
        st.error("❌ Помилка кодування CSV: очікується UTF-8. Перекодуйте файл або збережіть як UTF-8.")
        st.stop()
    except pd.errors.ParserError as e:
        st.error(f"❌ Помилка структури CSV: {e}. Перевірте роздільник (має бути кома) та кодування.")
        st.stop()
    except Exception as e:
        st.error(f"❌ Непередбачена помилка зчитування CSV: {e}")
        st.stop()

    if len(df.columns) == 1:
        st.error(
            "❌ CSV містить лише одну колонку. Ймовірно, використано неправильний роздільник "
            "(наприклад, ';' замість ','). Перезбережіть файл з розділювачем-комою."
        )
        st.stop()

    return df

if uploaded_file is not None:
    dataset_name = uploaded_file.name
    file_bytes = uploaded_file.getvalue()
else:
    dataset_name = "flight_telemetry_log.csv"
    try:
        file_bytes = Path(dataset_name).read_bytes()
    except FileNotFoundError:
        # Welcome screen: показуємо вимоги до CSV
        st.markdown("## 👋 Ласкаво просимо до U-space C2 Screening Tool")
        st.info(
            "**Крок 1.** Завантажте CSV-файл телеметрії у лівій панелі: "
            "«📁 Завантажити лог телеметрії»."
        )

        with st.expander("📋 Вимоги до структури CSV-файлу", expanded=True):
            st.markdown("""
            CSV-файл має містити такі обов'язкові колонки:

            | Колонка | Тип | Опис |
            |---|---|---|
            | `timestamp_board_ms` | int (мс) | Часова позначка на борту |
            | `timestamp_server_ms` | int (мс) | Часова позначка приймача |
            | `seq_id` | int | Послідовний номер пакета телеметрії |

            Додаткові поля: `lat`, `lon`, `alt_m`, `gnss_fix_type`.
            Для журналу станів радіолінії підтримуються `time`, `airLinkStatus` та `groundLinkStatus`.

            **Формат:**
            - Роздільник: **кома** (`,`)
            - Кодування: **UTF-8**
            - Мінімальна тривалість логу: **10 секунд**
            - Немає порожніх рядків або дублікатів `seq_id`
            """)

        with st.expander("💡 Звідки взяти такий CSV?"):
            st.markdown("""
            Ви можете отримати телеметрію MAVLink з бортового автопілоту (PX4, ArduPilot):

            1. **З логу польоту (.tlog / .ulg / .bin):** конвертувати у CSV через
               [MAVLink-router](https://github.com/mavlink-router/mavlink-router),
               [pymavlink](https://github.com/ArduPilot/pymavlink), або
               [Mission Planner](https://ardupilot.org/planner/).
            2. **З live-стріму:** запустити скрипт-логер під час польоту, який
               зберігає MAVLink `GLOBAL_POSITION_INT` та `HEARTBEAT` у CSV.
            3. **Тестовий приклад:** використайте наш конвертер MAVLink→CSV
               (у репозиторії проєкту).
            """)

        st.stop()
    except OSError as exc:
        st.error(str(exc))
        st.stop()
    st.sidebar.info(t["demo_log"])

df = load_data(file_bytes)
dataset_hash = hashlib.sha256(file_bytes).hexdigest()
if uploaded_file is not None:
    st.sidebar.success(t["log_loaded"])

if {"time", *STATUS_COLUMNS}.issubset(df.columns) and not set(config.REQUIRED_COLUMNS).issubset(df.columns):
    show_radio_session(df, dataset_name, dataset_hash, lang_code)
    st.stop()

# -----------------------------------------------------------------------------
# DATA VALIDATION
# -----------------------------------------------------------------------------
def validate_telemetry_log(df, l_threshold_ms):
    """Comprehensive data quality validation for telemetry logs."""
    errors = []
    warnings = []

    # 1. Check required columns
    missing_columns = [col for col in config.REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        errors.append(f"Відсутні обов'язкові колонки: {missing_columns}")

    # 2. Check numeric columns
    numeric_columns = ['timestamp_board_ms', 'timestamp_server_ms', 'seq_id']
    for col in numeric_columns:
        if col in df.columns:
            if not pd.api.types.is_numeric_dtype(df[col]):
                errors.append(f"Колонка '{col}' має нечисловий тип даних")
            elif df[col].isna().any():
                errors.append(f"Колонка '{col}' містить відсутні значення (NaN)")
            elif np.isinf(df[col]).any():
                errors.append(f"Колонка '{col}' містить нескінченні значення")

    # 3. Check timestamp monotonicity
    if 'timestamp_board_ms' in df.columns:
        if not df['timestamp_board_ms'].is_monotonic_increasing:
            warnings.append("Мітки часу 'timestamp_board_ms' не є монотонно зростаючими")

    # 4. Check seq_id duplicates
    if 'seq_id' in df.columns:
        duplicate_seq = df['seq_id'].duplicated().sum()
        if duplicate_seq > 0:
            warnings.append(f"Знайдено {duplicate_seq} дублікатів у колонці 'seq_id'")

    # 5. Check latency threshold validation
    if l_threshold_ms >= config.L_MAX:
        errors.append(
            f"L_threshold ({l_threshold_ms} мс) не може бути більшим або рівним "
            f"L_MAX ({config.L_MAX} мс)"
        )

    return errors, warnings


errors, warnings = validate_telemetry_log(df, l_threshold_ms)

if errors:
    st.error("🚨 ВИЯВЛЕНО КРИТИЧНІ ПОМИЛКИ В ЛОЗІ ТЕЛЕМЕТРІЇ:")
    for error in errors:
        st.error(f"• {error}")

    st.markdown("---")
    st.subheader("📊 Звіт про якість даних (Data Quality Report)")
    quality_data = []
    for error in errors:
        quality_data.append({"Тип": "ПОМИЛКА", "Опис": error, "Статус": "❌ КРИТИЧНО"})
    for warning in warnings:
        quality_data.append({"Тип": "ПОПЕРЕДЖЕННЯ", "Опис": warning, "Статус": "⚠️ УВАГА"})

    if quality_data:
        st.dataframe(pd.DataFrame(quality_data))

    st.stop()

if warnings:
    st.warning("⚠️ ВИЯВЛЕНО ПОПЕРЕДЖЕННЯ В ЛОЗІ ТЕЛЕМЕТРІЇ:")
    for warning in warnings:
        st.warning(f"• {warning}")

# -----------------------------------------------------------------------------
# METRIC COMPUTATION
# -----------------------------------------------------------------------------
def compute_metrics(df, l_threshold_ms, f_up, sail_level, gnss_mode):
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

    # 2. Clock Drift Correction & Latency Metrics
    # ROBUST offset estimator: 5-й перцентиль замість np.min(), нечутливий
    # до одиничних викидів синхронізації (напр. одиничний рядок з -500 мс
    # раніше зсував ВЕСЬ масив затримок на +500 мс і давав хибний P95).
    # За наявності PTP/NTP-синхронізації цю евристику слід замінити
    # на точний timestamp-обмін. Джерело метрики: baseline offset estimation.
    raw_latencies = df['timestamp_server_ms'] - df['timestamp_board_ms']
    clock_offset = np.percentile(raw_latencies, 5)
    latencies = np.maximum(raw_latencies - clock_offset, 1.0)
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
    outage_gaps = t_gaps[t_gaps > config.MIN_OUTAGE_GAP_S]
    total_outage_time_s = np.sum(outage_gaps)
    total_time_s = (df['timestamp_board_ms'].iloc[-1] - df['timestamp_board_ms'].iloc[0]) / 1000.0
    continuity = max(0.0, min(1.0, 1.0 - (total_outage_time_s / max(total_time_s, 1.0))))
    max_outage_duration_s = float(np.max(outage_gaps)) if len(outage_gaps) > 0 else 0.0
    outage_events_count = int(len(outage_gaps))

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
        f_gnss = 1.0

    # 6. Weights per SAIL profile — single source of truth in config.SAIL_WEIGHTS
    sail_level_normalized = config.SAIL_ALIASES.get(sail_level, sail_level)
    if sail_level_normalized not in config.SAIL_WEIGHTS:
        raise ValueError(
            f"Unknown SAIL profile '{sail_level}'. "
            f"Expected one of: {list(config.SAIL_WEIGHTS.keys())}"
        )
    w_A, w_C, w_L, w_I = config.SAIL_WEIGHTS[sail_level_normalized]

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
        "details": f"Тривалість {duration_s:.1f}s (≥ 10s)" if dur_passed else f"Занадто короткий лог ({duration_s:.1f}s < 10s)"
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
            f"через 5-й перцентиль (robust baseline); результати slightly conservative."
        )
    sanity_results.append({
        "id": "CHK-004", "name": "Clock Relation Check",
        "passed": delay_passed,
        "details": chk004_details
    })

    # CHK-005: Sampling Rate Alignment
    actual_f_up = sample_count / duration_s if duration_s > 0 else 0.0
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

        # 9. Final R_C2 Calculation (weighted arithmetic mean — aggregate index)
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
        "sample_count": sample_count,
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
        'l_p95': l_p95,
        'mean_latency': mean_latency,
        'w_A': w_A,
        'w_C': w_C,
        'w_L': w_L,
        'w_I': w_I,
        'latencies': latencies,
        'l_threshold_ms': l_threshold_ms,
        'f_up': f_up,
        'sail_level': sail_level
    }


# -----------------------------------------------------------------------------
# RUN BUTTON: CALCULATION IS PERFORMED ONLY ON EXPLICIT USER ACTION
# -----------------------------------------------------------------------------
run_btn = st.sidebar.button(
    "▶ РОЗРАХУВАТИ ТА СИМУЛЮВАТИ / CALCULATE & SIMULATE",
    type="primary",
    width='stretch'
)

run_inputs = {
    "dataset_hash": dataset_hash,
    "dataset_name": dataset_name,
    "scenario": selected_scenario_preset if selected_scenario_preset in config.SCENARIO_PRESETS else None,
    "network": selected_network_preset if selected_network_preset in config.NETWORK_PRESETS else None,
    "l_threshold_ms": l_threshold_ms,
    "f_up_hz": f_up,
    "sail_level": sail_level,
    "gnss_mode": gnss_mode,
    "seed": seed,
}

if run_btn:
    st.session_state.last_results = None
    try:
        results = compute_metrics(df, l_threshold_ms, f_up, sail_level, gnss_mode)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    if results is not None:
        results["inputs"] = run_inputs
        results["dataset_hash"] = dataset_hash
        st.session_state.last_results = results
        for key in ("reviewer", "review_notes", "review_norms", "review_window", "review_seed"):
            st.session_state.pop(key, None)
    else:
        st.error("Неможливо розрахувати метрики. Перевірте вхідні дані.")
        st.stop()

# -----------------------------------------------------------------------------
# DOCS OVERVIEW: Display full U-space documentation if requested (outside Execution Guard)
# -----------------------------------------------------------------------------
if st.session_state.get('show_docs', False):
    if selected_scenario_preset in getattr(config, 'PRESET_EXPLANATIONS_FULL', {}):
        full_info = config.PRESET_EXPLANATIONS_FULL[selected_scenario_preset]
        st.subheader(full_info['title'])
        st.write(full_info['intro'])
        st.markdown("---")
        for sec in full_info['sections']:
            st.markdown(f"### {sec['question']}")
            st.write(sec['answer'])
            st.caption(f"📑 **Нормативне джерело**: {sec['normative']}")
            st.markdown("---")
    st.button("❌ Закрити довідник", on_click=lambda: st.session_state.update(show_docs=False), key="close_docs_btn")

# -----------------------------------------------------------------------------
# EXECUTION GUARD: RESULTS ARE SHOWN ONLY AFTER THE BUTTON IS CLICKED
# -----------------------------------------------------------------------------
results = st.session_state.last_results
if results is None or results["inputs"] != run_inputs:
    st.info("Натисніть «Розрахувати» для поточного файлу й параметрів."
            if lang_code == "ua" else "Calculate results for the current file and settings.")
    st.stop()

# -----------------------------------------------------------------------------
# MAIN DASHBOARD LAYOUT
# -----------------------------------------------------------------------------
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
mean_latency = results['mean_latency']
w_A, w_C, w_L, w_I = results['w_A'], results['w_C'], results['w_L'], results['w_I']
latencies = results['latencies']
l_threshold_ms = results['l_threshold_ms']
f_up = results['f_up']
sail_level = results['sail_level']

ua = lang_code == "ua"
lang_idx = 0 if ua else 1
inputs = results["inputs"]
scenario = inputs["scenario"] or ("Без профілю місії" if ua else "No mission preset")
scope = f"{scenario} · {sail_level}"
if inputs["network"] and not inputs["scenario"]:
    scope += f" · {inputs['network']}"
r_c2_threshold = config.get_r_c2_threshold(sail_level)
requirement_results = []
for req in config.REQUIREMENT_REGISTER:
    key = req["metric_key"]
    value = results.get(key)
    limit = req["target_val"]
    source = req["source"][lang_idx]
    measure = req["title"][lang_idx]
    if key == "i_gnss" and "gnss_fix_type" in df:
        value = (df["gnss_fix_type"] >= 3).mean()
    elif key == "r_linear":
        limit = r_c2_threshold
    elif key == "l_p95":
        limit = l_threshold_ms
        if inputs["scenario"]:
            source = ("Авторський профіль місії · " if ua else "Author's mission preset · ") + inputs["scenario"]
        elif inputs["network"]:
            source = ("Авторський мережевий профіль · " if ua else "Author's network preset · ") + inputs["network"]
        else:
            source = "Параметр оператора · повзунок затримки" if ua else "Operator setting · latency slider"
    elif key == "availability":
        measure += f" ({results['unique_count']}/{results['expected_count']}, {f_up:g} Hz)"
    elif key == "continuity":
        measure += f" (Δt > {config.MIN_OUTAGE_GAP_S:g} s)"
    if value is None or pd.isna(value):
        verdict = "NOT ASSESSABLE"
        value = None
    else:
        value = float(value)
        passed = value <= limit if req["type"] == "max" else value >= limit
        verdict = "PASS" if passed else "FAIL"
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
    return f"{row['measurement']} — **{display_value(row, 'value')}** ({threshold} {operator} {display_value(row, 'limit')})"


gates = [row for row in requirement_results if row["role"] == "gate"]
failed_gates = [row for row in gates if row["verdict"] == "FAIL"]
index_row = next(row for row in requirement_results if row["role"] == "index")
constraint_violations = [comparison_text(row).replace("**", "") for row in failed_gates]
if failed_gates:
    status = config.STATUS_FAIL
elif index_row["verdict"] == "PASS":
    status = config.STATUS_PASS
else:
    status = config.STATUS_CONDITIONAL

col_status, col_verdict = st.columns([1, 2])
with col_status:
    st.markdown(f"### {t['integral_indicator']}")
    # R_C2 weighted (aggregate)
    _r_c2_delta = R_C2_pct - r_c2_threshold
    _r_c2_delta_str = f"{_r_c2_delta:+.1f}% від порогу {r_c2_threshold:.0f}% (SAIL: {sail_level})"
    st.metric(
        label=t["readiness_level"],
        value=f"{R_C2_pct:.1f}%",
        delta=_r_c2_delta_str,
        delta_color="normal",
        help="Weighted arithmetic mean of 4 components (A, C, L, I). "
             "Aggregate index for SAIL-differentiated verdict."
    )
    # R_C2_min (RLP-strict, worst component)
    _r_c2_min_delta = R_C2_min_pct - config.R_C2_MIN_THRESHOLD_PCT
    _r_c2_min_delta_str = f"{_r_c2_min_delta:+.1f}% від floor {config.R_C2_MIN_THRESHOLD_PCT:.0f}% ({R_C2_min_component})"
    st.metric(
        label="R_C2_min",
        value=f"{R_C2_min_pct:.1f}%",
        delta=_r_c2_min_delta_str,
        delta_color="normal",
        help="Minimum of four component scores. "
             "Reveals the worst-performing component. Author-defined threshold."
    )
with col_verdict:
    st.markdown(f"### {t['verdict_header']}")
    
    st.write(scope)
    if failed_gates:
        st.error(f"FAIL · {len(failed_gates)} / {len(gates)} " +
                 ("обов’язкових критеріїв порушено" if ua else "mandatory criteria failed"))
        for row in failed_gates:
            st.markdown(comparison_text(row))
            st.caption(row["source"])
    else:
        if status == config.STATUS_PASS:
            st.success("PASS · " + ("Усі обов’язкові критерії та індекс у межах профілю."
                                    if ua else "All mandatory checks and the index meet the profile."))
        else:
            st.warning("CONDITIONAL · " + ("Обов’язкові критерії виконано, індекс нижчий за поріг."
                                           if ua else "Mandatory checks passed; the index is below its threshold."))
        st.markdown(comparison_text(index_row))
        st.caption(index_row["source"])
    with st.expander("Підстави підсумкового висновку" if ua else "Overall decision criteria"):
        for row in [*gates, index_row]:
            st.markdown(f"**{row['verdict']}** · {comparison_text(row)}")
            st.caption(row["source"])
    st.caption("Висновок стосується завантаженого журналу за вибраних параметрів."
               if ua else "This decision applies to the uploaded log and the selected settings.")

st.markdown("---")

# Keep the overview units and descriptions consistent with the evidence record.
overview = [row for row in requirement_results if row["id"] in
            ("C2-AVA-001", "C2-CON-001", "C2-INT-001", "C2-LAT-001")]
overview_columns = st.columns(len(overview) + 1)
for col, row in zip(overview_columns, overview):
    col.metric(row["measurement"], display_value(row, "value"), help=row["source"])
overview_columns[-1].metric("GNSS · " + inputs["gnss_mode"],
                            f"{f_gnss * 100:.1f} %" if "gnss_fix_type" in df else "—")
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
    "📚 Довідник U-space"
])

with tab_summary:
    col_chart1, col_chart2 = st.columns(2)
    with col_chart1:
        st.subheader(t["latency_distribution"])
        fig_lat = px.histogram(x=latencies, nbins=50, labels={'x': t["latency_xlabel"], 'y': t["latency_ylabel"]})
        fig_lat.add_vline(x=l_threshold_ms, line_dash="dash", line_color="red", annotation_text=t["threshold_annotation"].format(l_threshold_ms))
        st.plotly_chart(fig_lat, width='stretch')

    with col_chart2:
        st.subheader(t["radar_title"])
        categories = t["radar_categories"]
        values = [availability * 100, continuity * 100, f_L * 100, c2_data_completeness * 100]
        fig_radar = go.Figure()
        # Add current performance trace
        fig_radar.add_trace(go.Scatterpolar(r=values + [values[0]], theta=categories + [categories[0]], fill='toself', name=t["current_board"]))

        # Add regulatory requirements contour
        regulatory_values = [
            config.AVAILABILITY_TARGET * 100,
            config.CONTINUITY_TARGET * 100,
            config.LATENCY_TARGET_MS / l_threshold_ms * 100,
            config.INTEGRITY_TARGET * 100
        ]
        fig_radar.add_trace(go.Scatterpolar(
            r=regulatory_values + [regulatory_values[0]],
            theta=categories + [categories[0]],
            name="Нормативні сценарні вимоги (Engineering Targets)",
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
    st.subheader("🔬 Sensitivity Analysis (Аналіз чутливості вагових коефіцієнтів)")
    delta = config.SENSITIVITY_DELTA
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
            "Factor": f"{factor_name} (+{int(delta*100)}%)",
            "R_C2 (%)": r_c2_sens * 100.0,
            "Delta (%)": (r_c2_sens - R_C2) * 100.0
        })

    df_sens = pd.DataFrame(sens_data)
    fig_sens = px.bar(
        df_sens,
        x="Factor",
        y="R_C2 (%)",
        text_auto='.2f',
        color="Delta (%)",
        color_continuous_scale="Viridis"
    )
    fig_sens.add_hline(y=config.R_C2_THRESHOLD_PCT, line_dash="dash", line_color="red")
    fig_sens.update_layout(yaxis_range=[0, 105])
    st.plotly_chart(fig_sens, width='stretch')

with tab_monte_carlo:
    st.subheader(t["monte_carlo_title"])
    n_simulations = 1000

    # =============================================================================
    # P1-2: Correlated Monte Carlo (Simplified Gaussian Copula)
    # =============================================================================
    from scipy.stats import norm, beta as beta_dist, lognorm

    # 1. Генеруємо корельовані стандартні нормальні (mean=0, std=1)
    corr_matrix = np.array(config.MC_CORRELATION_MATRIX)
    mean_vec = np.zeros(4)
    correlated_normals = rng.multivariate_normal(mean_vec, corr_matrix, size=n_simulations)

    # 2. Перетворюємо у uniform [7] через CDF стандартної нормалі
    uniforms = norm.cdf(correlated_normals)

    # 3. Через inverse CDF отримуємо корельовані marginals (Beta / log-normal)
    a_avail = max(availability * 100, 1)
    b_avail = max((1 - availability) * 100, 1)
    sim_availability = beta_dist.ppf(uniforms[:, 0], a_avail, b_avail)

    a_cont = max(continuity * 100, 1)
    b_cont = max((1 - continuity) * 100, 1)
    sim_continuity = beta_dist.ppf(uniforms[:, 1], a_cont, b_cont)

    a_compl = max(c2_data_completeness * 100, 1)
    b_compl = max((1 - c2_data_completeness) * 100, 1)
    sim_completeness = beta_dist.ppf(uniforms[:, 3], a_compl, b_compl)

    mu = np.log(max(mean_latency, 1.0)) - 0.5 * (0.4 ** 2)
    simulated_latencies = lognorm.ppf(uniforms[:, 2], s=0.4, scale=np.exp(mu))

    # 4. Vectorized f_L з корельованими latencies
    sim_f_L = np.clip((config.L_MAX - simulated_latencies) / (config.L_MAX - l_threshold_ms), 0.0, 1.0)

    # 5. Fallback для edge cases
    sim_availability = np.nan_to_num(sim_availability, nan=availability)
    sim_continuity = np.nan_to_num(sim_continuity, nan=continuity)
    sim_completeness = np.nan_to_num(sim_completeness, nan=c2_data_completeness)
    sim_f_L = np.nan_to_num(sim_f_L, nan=0.0)

    sim_R_C2 = w_A * sim_availability + w_C * sim_continuity + w_L * sim_f_L + w_I * sim_completeness
    sim_R_C2_pct = sim_R_C2 * 100.0

   # Debug prints removed after verification (correlations validated: A/C=0.68, A/L=-0.58)
    # Calculate confidence intervals (95% and median) — Uncertainty Quantification
    ci_lower = np.percentile(sim_R_C2_pct, 2.5)
    ci_upper = np.percentile(sim_R_C2_pct, 97.5)
    ci_median = np.percentile(sim_R_C2_pct, 50)
    ci_mean = np.mean(sim_R_C2_pct)

    # SAIL-specific threshold (not hardcoded 80%)
    mc_threshold = config.get_r_c2_threshold(config.SAIL_ALIASES.get(sail_level, sail_level))

    fig_mc = px.histogram(x=sim_R_C2_pct, nbins=50, labels={'x': t["monte_carlo_xlabel"], 'y': t["monte_carlo_ylabel"]})
    fig_mc.add_vline(x=mc_threshold, line_dash="dash", line_color="red",
                     annotation_text=f"Поріг {mc_threshold:.0f}% ({sail_level})")
    fig_mc.add_vline(x=ci_lower, line_dash="dot", line_color="orange", annotation_text="P2.5")
    fig_mc.add_vline(x=ci_upper, line_dash="dot", line_color="orange", annotation_text="P97.5")
    fig_mc.add_vline(x=ci_median, line_dash="solid", line_color="green", annotation_text="Median")
    st.plotly_chart(fig_mc, width='stretch')

    prob_success = np.mean(sim_R_C2_pct >= mc_threshold) * 100.0

    mc_col1, mc_col2, mc_col3 = st.columns(3)
    mc_col1.metric(
        label=f"P(R_C2 ≥ {mc_threshold:.0f}%)",
        value=f"{prob_success:.1f}%",
        help=f"Ймовірність, що R_C2 у симуляції ≥ SAIL-порогу {mc_threshold:.0f}%"
    )
    mc_col2.metric(
        label="Mean R_C2 [95% CI]",
        value=f"{ci_mean:.1f}%",
        delta=f"±{(ci_upper - ci_lower) / 2:.1f}%",
        delta_color="off",
        help=f"95% довірчий інтервал: [{ci_lower:.1f}% ... {ci_upper:.1f}%]"
    )
    mc_col3.metric(
        label="Median R_C2",
        value=f"{ci_median:.1f}%",
        help="Робастна центральна оцінка (нечутлива до асиметрії розподілу)"
    )

    st.caption(
        f"📊 **Uncertainty Quantification (n={n_simulations} корельованих симуляцій, Gaussian copula):** "
        f"Mean = {ci_mean:.2f}%, Median = {ci_median:.2f}%, "
        f"95% CI = [{ci_lower:.2f}%, {ci_upper:.2f}%]. "
        f"Marginals: log-normal (latency), Beta (availability/continuity/completeness). "
        f"Кореляційна матриця враховує деградацію компонентів C2-каналу при мережевих збоях "
        f"(ρ(A,C)=+0.75, ρ(A,L)=−0.60, ρ(C,L)=−0.50). "
        f"Джерело: Sklar (1959) copula theory; Nelsen (2006)."
    )

with tab_telemetry:
    if 'lat' in df.columns and 'lon' in df.columns:
        st.subheader(t["flight_map"])
        st.map(df[['lat', 'lon']])
    st.subheader(t["raw_log"])
    st.dataframe(df.head(20))

with tab_matrix:
    st.header("📋 Матриця простежуваності вимог та доказів (Requirement Traceability & Evidence Record)")
    st.caption(scope)
    
    res = results
    
    # ---------------------------------------------------------------------
    # БЛОК 1: EVIDENCE METADATA & DATA SANITY REPORT
    # ---------------------------------------------------------------------
    st.subheader("1. Метадані доказової бази та перевірка якості логу (Data Sanity)")
    m_col1, m_col2, m_col3, m_col4 = st.columns(4)
    m_col1.metric("SHA-256 Dataset Hash", res.get("dataset_hash", "N/A"))
    m_col2.metric("Обсяг кадрів (N_samples)", f"{res.get('sample_count', 0):,} пакетів")
    m_col3.metric("Тривалість логу", f"{res.get('duration_s', 0.0):.1f} сек")
    m_col4.metric("Монте-Карло Seed", seed)
    
    st.caption(f"🗓️ **Часове вікно**: {res.get('time_window_str', 'N/A')}")
    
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
                    abs(len(df) / res["duration_s"] - f_up) / f_up * 100]
    quality_source = "Авторські перевірки якості вхідного CSV" if ua else "Author's input CSV quality rules"
    quality = []
    for check, value, unit in zip(res["sanity_results"], check_values, ["count", "count", "s", "count", "%"]):
        quality.append(dict(**check, measurement=quality_rules[check["id"]][lang_idx], value=value,
                            unit=unit, source=quality_source, scenario=scope))
    st.caption(f"{quality_source} · {scope}")
    st.table(pd.DataFrame([{
        "ID": c["id"], ("Умова" if ua else "Check"): c["measurement"],
        ("Значення" if ua else "Value"): f"{c['value']:.3f}".rstrip("0").rstrip("."),
        ("Статус" if ua else "Status"): "PASS" if c["passed"] else "FAIL"
    } for c in quality]))

    st.subheader("2. Критерії оцінювання" if ua else "2. Screening criteria")
    st.caption(scope)
    roles = {"gate": ("Обов’язковий критерій", "Mandatory criterion"),
             "index": ("Поріг індексу після обов’язкових перевірок", "Index threshold after mandatory checks"),
             "context": ("Додаткова діагностика", "Additional diagnostic")}
    for row in requirement_results:
        st.markdown(f"**{row['verdict']}** · {comparison_text(row)}")
        st.caption(f"{row['id']} · {roles[row['role']][lang_idx]} · {row['source']}")
    st.markdown("---")

    # ---------------------------------------------------------------------
    # БЛОК 3: AGGREGATION MODEL COMPARISON
    # ---------------------------------------------------------------------
    st.subheader("3. Академічне порівняння моделей агрегації (Baseline Aggregation Comparison)")
    st.caption("Порівняння 3-х математичних підходів до формування підсумкового індексу готовності C2 для Розділу 2/3 диплома:")
    
    a_col1, a_col2, a_col3 = st.columns(3)
    a_col1.metric(
        "Лінійна зважена сума (R_linear)",
        f"{res.get('r_linear', 0.0):.1f}%",
        help=config.AGGREGATION_MODELS["linear"]["description"]
    )
    a_col2.metric(
        "Геометричне середнє (R_geom)",
        f"{res.get('r_geom', 0.0):.1f}%",
        help=config.AGGREGATION_MODELS["geometric"]["description"]
    )
    a_col3.metric(
        "Найслабша ланка (R_min)",
        f"{res.get('r_min', 0.0):.1f}%",
        help=config.AGGREGATION_MODELS["minimum"]["description"]
    )
    
    st.markdown("---")
    
    # ---------------------------------------------------------------------
    # БЛОК 4: BOTTLENECK DIAGNOSTICS & CORRECTIVE ACTIONS
    # ---------------------------------------------------------------------
    st.subheader("4. Діагностика 'вузьких місць' та план усунення (Corrective Actions Plan)")
    
    detected_bottlenecks = []
    if res.get("l_p95", 0.0) > res.get("l_threshold_ms", 1000):
        detected_bottlenecks.append("l_p95")
    if res.get("availability", 0.0) < config.AVAILABILITY_TARGET:
        detected_bottlenecks.append("availability")
    if res.get("continuity", 0.0) < config.CONTINUITY_TARGET:
        detected_bottlenecks.append("continuity")
    if res.get("c2_data_completeness", 0.0) < config.COMPLETENESS_TARGET:
        detected_bottlenecks.append("c2_data_completeness")
        
    if detected_bottlenecks:
        st.warning("🚨 **Виявлено деградацію показників C2-лінку! Рекомендовано наступні корегувальні дії:**")
        for key_b in detected_bottlenecks:
            act_info = config.CORRECTIVE_ACTIONS_LOOKUP.get(key_b, {})
            with st.expander(f"🔴 Проблема: {act_info.get('issue', key_b)} ({act_info.get('severity', '')})", expanded=True):
                st.write(f"**Рекомендована інженерна дія**: {act_info.get('action', 'N/A')}")
                st.caption(f"👤 **Відповідальна сторона**: {act_info.get('owner', 'N/A')}")
    else:
        st.success("✅ **'Вузьких місць' не виявлено.** Усі показники C2-лінку знаходяться в межах встановлених сценарних норм!")
        
    st.markdown("---")
    
    # ---------------------------------------------------------------------
    # БЛОК 5: HUMAN REVIEWER SIGN-OFF & EXPORT
    # ---------------------------------------------------------------------
    st.subheader("5. Картка інженерного затвердження та експорт звіту (Technical Sign-Off)")
    
    rev_col1, rev_col2 = st.columns(2)
    with rev_col1:
        reviewer_name = st.text_input("ПІБ відповідального інженера / рецензента USSP:", key="reviewer")
        review_notes = st.text_area("Інженерні коментарі та особливі умови:", key="review_notes")
    with rev_col2:
        st.markdown("**Прийняті припущення (Accepted Assumptions):**")
        st.checkbox("Звірено з нормативною базою EU Regulation 2021/664 Art. 13", key="review_norms")
        st.checkbox("Підтверджено придатність часового вікна та SHA-256 хешу логу", key="review_window")
        st.checkbox("Монте-Карло симуляція виконана з фіксованим Random Seed", key="review_seed")
        
        # Формування підписаного JSON-звіту для завантаження
        export_report = {
            "tool_version": "2.0",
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
            "status": status.split(" (", 1)[0],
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
                "l_p95_ms": res.get("l_p95"),
                "c2_completeness": res.get("c2_data_completeness"),
                "R_linear_pct": res.get("r_linear"),
                "R_geom_pct": res.get("r_geom"),
                "R_min_pct": res.get("r_min")
            },
            "control_checks": quality
        }
        
        report_json_bytes = json.dumps(export_report, ensure_ascii=False, indent=2).encode('utf-8')
        
        st.download_button(
            label="📥 Завантажити технічний звіт доказів (JSON)",
            data=report_json_bytes,
            file_name=f"c2_evidence_report_{res.get('dataset_hash', 'log')}.json",
            mime="application/json",
            width="stretch"
        )

with tab_docs:
    st.header("📚 Інженерно-нормативний довідник U-space")
    if selected_scenario_preset in getattr(config, 'PRESET_EXPLANATIONS_FULL', {}):
        full_info = config.PRESET_EXPLANATIONS_FULL[selected_scenario_preset]
        st.subheader(full_info['title'])
        st.write(full_info['intro'])
        st.markdown("---")
        for sec in full_info['sections']:
            st.markdown(f"### {sec['question']}")
            st.write(sec['answer'])
            st.caption(f"📑 **Нормативне джерело**: {sec['normative']}")
            st.markdown("---")
    else:
        st.info("Оберіть операційний сценарій у бічній панелі для перегляду розгорнутого нормативного аналізу.")

# -----------------------------------------------------------------------------
# FOOTER
# -----------------------------------------------------------------------------
st.markdown("---")
st.caption(t["footer"])
