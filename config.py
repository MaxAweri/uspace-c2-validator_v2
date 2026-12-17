# -----------------------------------------------------------------------------
# CORE CONSTANTS
# -----------------------------------------------------------------------------
REQUIRED_COLUMNS = ['timestamp_board_ms', 'timestamp_server_ms', 'seq_id']
TOOL_VERSION = "2.5.2"
L_MAX = 5000.0
OUTAGE_THRESHOLD_MS = 2000
SENSITIVITY_DELTA = 0.10
# -----------------------------------------------------------------------------
# Author-defined references for the research analytics only.
RESEARCH_WEIGHTS = (0.25, 0.25, 0.25, 0.25)
R_C2_THRESHOLD_PCT = 80.0
R_C2_MIN_THRESHOLD_PCT = 70.0

SORA_TABLE_14 = ("https://www.easa.europa.eu/en/document-library/easy-access-rules/online-publications/"
                 "easy-access-rules-unmanned-aircraft-systems?erules-id=ERULES-1963177438-24086")
# Section S0.2 lists all ten steps. The colon selects its overview heading.
def sora_step_url(number):
    return f"{SORA_TABLE_14}#:~:text=Step%20%23{number}%3A"


OSO06_ROBUSTNESS = {"I": "NR", "II": "Low", "III": "Low", "IV": "Medium", "V": "High", "VI": "High"}
SORA_RULE_VERSION = "EASA AMC1 Article 11, ED Decision 2025/018/R, Table 14, EAR June 2026"

AVAILABILITY_TARGET = 0.993     # Author-defined received/expected test; numeric reference: PERF.0010
CONTINUITY_TARGET = 0.999       # Author-defined recording criterion
INTEGRITY_TARGET = 0.999        # Author-defined recording criterion
COMPLETENESS_TARGET = INTEGRITY_TARGET  # 99.9% цільова повнота телеметрії
LATENCY_TARGET_MS = 1000.0      # Default engineering threshold; replaced by active test settings

# Verdict Status Constants
STATUS_PASS = "PASS (Технічним критеріям відповідає)"
STATUS_CONDITIONAL = "CONDITIONAL (Потребує додаткових даних або усунення завад)"
STATUS_FAIL = "FAIL (Критичні критерії не виконано)"
STATUS_NOT_ASSESSABLE = "NOT ASSESSABLE (Недостатньо даних у записі)"

# -----------------------------------------------------------------------------
MIN_OUTAGE_GAP_S = 2.0

# Parameter Metadata with Sources and Provenance
PARAMETER_METADATA = {
    "AVAILABILITY_TARGET": {
        "value": AVAILABILITY_TARGET,
        "source": "Research/Engineering target",
        "provenance": "Packet ratio chosen by author; numeric reference: D2.4 Appendix G, p. 19, PERF.0010 (end-to-end availability of provision)"
    },
    "CONTINUITY_TARGET": {
        "value": CONTINUITY_TARGET,
        "source": "Research/Engineering target",
        "provenance": "Author-defined recording continuity target"
    },
    "INTEGRITY_TARGET": {
        "value": COMPLETENESS_TARGET,
        "source": "Research/Engineering target",
        "provenance": "Author-defined sequence completeness target for a single confirmed stream"
    },
    "L_MAX": {
        "value": 5000.0,
        "source": "Upper degradation bound",
        "provenance": "Engineering assumption for latency normalization function"
    },
    "LATENCY_TARGET_MS": {
        "value": LATENCY_TARGET_MS,
        "source": "Author-defined default test threshold",
        "provenance": "Overridden by the selected engineering profile or manual setting"
    }
}

# -----------------------------------------------------------------------------
# INTERNATIONALIZATION (i18n) DICTIONARY
# -----------------------------------------------------------------------------
def packet_radar_profile(results):
    keys = ("availability", "continuity", "f_L", "c2_data_completeness")
    values = [100 * results[key] for key in keys]
    targets = [100 * AVAILABILITY_TARGET, 100 * CONTINUITY_TARGET, 100.0, 100 * INTEGRITY_TARGET]
    return values, targets


TRANSLATIONS = {
    "Українська": {
        "language_selector": "🌐 Мова / Language",
        "main_header": "U-space · Попередня оцінка каналу C2",
        "sub_header": "Опишіть місію й оцініть наземний і повітряний ризики за методикою оцінювання ризику конкретної операції (SORA). З’ясуйте, які характеристики каналу зв’язку для керування бортом та обміну даними (C2) можна оцінити за записом і яких відомостей бракує.",
        "sidebar_header": "⚙️ Вхідні параметри та сценарій",
        "file_upload": "Завантажити дані зв’язку (CSV)",
        "network_preset": "⚡ Пресет стандарту зв'язку / Network Preset",
        "scenario_preset": "🛸 Пресет операційного сценарію / Operation Scenario Preset",
        "gnss_mode": "🛰️ Режим супутникової навігації (GNSS)",
        "preset_none": "-- Оберіть пресет --",
        "sail_class": "Рівень SAIL за SORA 2.5",
        "latency_threshold": "Тестовий поріг L₉₅ додаткової затримки (мс)",
        "run_button": "Розрахувати",
        "log_loaded": "✅ Запис телеметрії успішно завантажено!",
        "demo_log": "ℹ️ Використовується демонстраційний запис польоту.",
        "load_error": "🚨 Файл некоректний. Обов'язкові колонки:",
        "welcome_message": "Введіть умови перевірки й натисніть «Розрахувати».",
        "integral_indicator": "Інтегральний показник $R_{C2}$",
        "readiness_level": "Дослідницький індекс C2",
        "threshold_text": "від порогу (80%)",
        "verdict_header": "Результат перевірки даних",
        "approved": "Дані відповідають критеріям перевірки",
        "rejected": "Виявлено перевищення інженерних меж тесту",
        "availability": "Частка отриманих повідомлень",
        "continuity": "Частка часу поза тривалими перервами",
        "latency": "L₉₅ додаткової затримки повідомлень",
        "integrity": "Повнота послідовності",
        "availability_target": "Ціль: >98.0%",
        "continuity_target": "Ціль: >99.0%",
        "integrity_target": "Ціль: >99.5%",
        "availability_help": "Кількість унікальних повідомлень відносно очікуваної за заданої частоти.",
        "continuity_help": "Частка тривалості запису поза інтервалами, довшими за межу тесту.",
        "integrity_help": "Кількість різних номерів відносно діапазону послідовності одного потоку.",
        "latency_help": "Рівень додаткової затримки для 95 % отриманих повідомлень.",
        "tab_analysis": "Показники та графіки",
        "tab_sensitivity": "Аналіз чутливості",
        "tab_telemetry": "Дані телеметрії та координати",
        "tab_monte_carlo": "🎲 Симуляція Монте-Карло",
        "latency_distribution": "Розподіл затримки після корекції базового зсуву",
        "latency_xlabel": "Затримка (мс)",
        "latency_ylabel": "Кількість пакетів",
        "threshold_annotation": "Поріг тесту ({} мс)",
        "radar_title": "Показники потоку телеметрії",
        "radar_categories": ["Отримані повідомлення (A)", "Час поза перервами (C)", "Затримка (f_L)", "Повнота (I)"],
        "current_board": "Поточний запис",
        "min_threshold": "Інженерні цілі",
        "flight_map": "Координати із запису",
        "raw_log": "Фрагмент вихідних даних телеметрії",
        "monte_carlo_title": "Підсумкова оцінка потоку телеметрії (R_C2) · 1000 симуляцій",
        "monte_carlo_xlabel": "R_C2 (%)",
        "monte_carlo_ylabel": "Кількість",
        "probability_text": "P(R_C2 ≥ 80%) = {:.1f}%",
        "footer": "Магістерський проєкт KSE | Безпілотні літальні апарати | Спеціальність G12 (134)"
    },
    "English": {
        "language_selector": "🌐 Language / Мова",
        "main_header": "U-space · C2 link screening",
        "sub_header": "Describe your mission and assess ground and air risks using SORA. Check what your recording shows about the command and control (C2) link and what evidence you still need.",
        "sidebar_header": "⚙️ Input Parameters and Scenario",
        "file_upload": "Upload a communication log (CSV)",
        "network_preset": "⚡ Network Standard Preset",
        "scenario_preset": "🛸 Operation Scenario Preset",
        "gnss_mode": "🛰️ Satellite Navigation Mode (GNSS)",
        "preset_none": "-- Select Preset --",
        "sail_class": "SAIL under SORA 2.5",
        "latency_threshold": "Test threshold for L₉₅ excess delay (ms)",
        "run_button": "Calculate",
        "log_loaded": "✅ Telemetry log successfully loaded!",
        "demo_log": "ℹ️ Using demo flight log.",
        "load_error": "🚨 Invalid file. Required columns:",
        "welcome_message": "Enter the test conditions and select Calculate.",
        "integral_indicator": "Integral Indicator $R_{C2}$",
        "readiness_level": "Research C2 index",
        "threshold_text": "from threshold (80%)",
        "verdict_header": "Technical checks for this recording",
        "approved": "Recording passed the technical checks",
        "rejected": "Recording falls outside the engineering test limits",
        "availability": "Message reception ratio",
        "continuity": "Time outside long recording gaps",
        "latency": "L₉₅ excess message delay",
        "integrity": "Sequence completeness",
        "availability_target": "Target: >98.0%",
        "continuity_target": "Target: >99.0%",
        "integrity_target": "Target: >99.5%",
        "availability_help": "Unique messages relative to the number expected at the selected rate.",
        "continuity_help": "Fraction of recording time outside intervals longer than the test limit.",
        "integrity_help": "Distinct sequence numbers relative to the sequence range of one stream.",
        "latency_help": "Excess delay at the 95% level after baseline correction.",
        "tab_analysis": "Indicators and charts",
        "tab_sensitivity": "Sensitivity analysis",
        "tab_telemetry": "Log and recorded positions",
        "tab_monte_carlo": "🎲 Monte Carlo Simulation",
        "latency_distribution": "Delay distribution after baseline correction",
        "latency_xlabel": "Latency (ms)",
        "latency_ylabel": "Packet Count",
        "threshold_annotation": "Test threshold ({} ms)",
        "radar_title": "Packet recording indicators",
        "radar_categories": ["Message reception (A)", "Time outside gaps (C)", "Delay (f_L)", "Completeness (I)"],
        "current_board": "Current recording",
        "min_threshold": "Engineering targets",
        "flight_map": "Positions recorded in the log",
        "raw_log": "Raw Telemetry Log Fragment",
        "monte_carlo_title": "Packet recording research index R_C2 · 1000 simulations",
        "monte_carlo_xlabel": "R_C2 (%)",
        "monte_carlo_ylabel": "Count",
        "probability_text": "P(R_C2 ≥ 80%) = {:.1f}%",
        "footer": "KSE master’s thesis project | Unmanned Aerial Vehicles programme | Speciality G12 (134)"
    }
}

# -----------------------------------------------------------------------------
# NETWORK PRESETS (ТЕХНОЛОГІЧНІ ХАРАКТЕРИСТИКИ КАНАЛУ)
# -----------------------------------------------------------------------------
NETWORK_PRESETS = {
    "ISM RF 2.4/5.8 GHz (Direct RLOS | <3km | 10-30ms)": {
        "label": {"ua": "Прямий радіоканал ISM 2,4/5,8 ГГц", "en": "Direct ISM radio (2.4/5.8 GHz)"},
        "params": {"l_threshold": 200, "f_up": 2.0},
        "help": {
            "ua": "Прямий радіоканал для VLOS. Низька затримка, але обмежена дальність і ризик завад у місті.",
            "en": "Direct radio link for VLOS. Low latency, but limited range and risk of urban interference."
        }
    },
    "4G LTE Cellular (Public Band 3/7/20 | 80-200ms)": {
        "label": {"ua": "Стільникова мережа 4G LTE", "en": "4G LTE cellular"},
        "params": {"l_threshold": 1000, "f_up": 2.5},
        "help": {
            "ua": "Публічна стільникова мережа для BVLOS. Широке покриття, наявність джиттеру при handover.",
            "en": "Public cellular network for BVLOS. Broad coverage, jitter during handover."
        }
    },
    "5G NR + QoS Slicing (Sub-6GHz Band n78 | 15-50ms)": {
        "label": {"ua": "Мережа 5G з пріоритетом трафіку", "en": "5G with traffic prioritisation"},
        "params": {"l_threshold": 300, "f_up": 5.0},
        "help": {
            "ua": "Виділений мережевий слайс із пріоритетом URLLC для критичних міських місій та UAM.",
            "en": "Dedicated network slice with URLLC priority for critical urban missions and UAM."
        }
    },
    "SatCom L-Band (Iridium/Inmarsat | BRLOS | 400-1200ms)": {
        "label": {"ua": "Супутниковий канал L-діапазону", "en": "L-band satellite link"},
        "params": {"l_threshold": 1500, "f_up": 1.0},
        "help": {
            "ua": "Супутниковий канал для віддалених місій. Глобальне покриття, але значна затримка.",
            "en": "Satellite channel for remote missions. Global coverage, but significant latency."
        }
    },
    "Hybrid Multilink (Dual-SIM 4G/5G + SatCom | Redundant)": {
        "label": {"ua": "Гібридний канал 4G/5G та супутник", "en": "Hybrid cellular and satellite link"},
        "params": {"l_threshold": 500, "f_up": 4.0},
        "help": {
            "ua": "Дубльований агрегований канал із динамічним перемиканням при деградації.",
            "en": "Redundant aggregated channel with dynamic failover upon degradation."
        }
    }
}

# -----------------------------------------------------------------------------
# OPERATION SCENARIO PRESETS (AUTHOR-DEFINED ENGINEERING TEST CONDITIONS)
# -----------------------------------------------------------------------------
SCENARIO_PRESETS = {
    "VLOS (Visual Line of Sight)": {
        "label": {"ua": "Політ у прямій видимості (VLOS)", "en": "Visual line of sight (VLOS)"},
        "params": {"corridor_width": 40.0, "l_threshold": 2000, "f_up": 1.0},
        "help": {
            "ua": "Політ у межах прямої видимості. Коридор 40 м, затримка L_threshold ≤ 2000 мс, частота f_up ≥ 1.0 Гц.",
            "en": "Visual Line of Sight flight. 40m corridor, latency L_threshold ≤ 2000 ms, frequency f_up ≥ 1.0 Hz."
        }
    },
    "EVLOS (Extended Visual Line of Sight)": {
        "label": {"ua": "Політ із візуальними спостерігачами (EVLOS)", "en": "Extended visual line of sight (EVLOS)"},
        "params": {"corridor_width": 30.0, "l_threshold": 1500, "f_up": 1.5},
        "help": {
            "ua": "Розширений політ за участі візуальних спостерігачів. Коридор 30 м, затримка L_threshold ≤ 1500 мс, частота f_up ≥ 1.5 Гц.",
            "en": "Extended VLOS with observers. 30m corridor, latency L_threshold ≤ 1500 ms, frequency f_up ≥ 1.5 Hz."
        }
    },
    "BVLOS Suburban (Low Density / Rural)": {
        "label": {"ua": "Політ поза прямою видимістю в передмісті (BVLOS)", "en": "Suburban or rural BVLOS"},
        "params": {"corridor_width": 25.0, "l_threshold": 1000, "f_up": 2.0},
        "help": {
            "ua": "Політ поза межами видимості над передмістям/сільською місцевістю. Коридор 25 м, затримка L_threshold ≤ 1000 мс, частота f_up ≥ 2.0 Гц.",
            "en": "BVLOS flight in suburban/rural areas. 25m corridor, latency L_threshold ≤ 1000 ms, frequency f_up ≥ 2.0 Hz."
        }
    },
    "BVLOS Urban Canyon (Delivery / Dense VLL)": {
        "label": {"ua": "Доставка в щільній міській забудові (BVLOS)", "en": "Dense urban BVLOS delivery"},
        "params": {"corridor_width": 15.0, "l_threshold": 500, "f_up": 2.5},
        "help": {
            "ua": "Політ у щільній міській забудові (доставка, інспекція). Вузький коридор 15 м, затримка L_threshold ≤ 500 мс, частота f_up ≥ 2.5 Гц.",
            "en": "Dense urban VLL operations (delivery). Narrow 15m corridor, latency L_threshold ≤ 500 ms, frequency f_up ≥ 2.5 Hz."
        }
    },
    "UAM / eVTOL Passenger Mobility": {
        "label": {"ua": "Міські перевезення (UAM / eVTOL)", "en": "Urban air mobility (UAM / eVTOL)"},
        "params": {"corridor_width": 10.0, "l_threshold": 100, "f_up": 5.0},
        "help": {
            "ua": "Пасажирські та важкі вантажні UAM/eVTOL перевезення. Вузький коридор 10 м, сувора затримка L_threshold ≤ 100 мс, частота f_up ≥ 5.0 Гц.",
            "en": "Passenger and cargo UAM/eVTOL transport. Ultra-narrow 10m corridor, latency L_threshold ≤ 100 ms, frequency f_up ≥ 5.0 Hz."
        }
    }
}

OPERATION_PRESETS = SCENARIO_PRESETS



# -----------------------------------------------------------------------------
# PRESET EXPLANATIONS (TWO-LEVEL REFERENCE SYSTEM)
# -----------------------------------------------------------------------------
CUSTOM_CSS = '''
<style>
    .main-header { font-size: 2.2rem; font-weight: 700; color: #0F2C59; margin-bottom: 0px; }
    .sub-header { font-size: 1.1rem; color: #4F709C; margin-bottom: 25px; }
    .metric-card { background-color: #F8F9FA; border-radius: 10px; padding: 15px; border-left: 5px solid #0F2C59; box-shadow: 0 2px 4px rgba(0,0,0,0.05); }
    .status-approved { background-color: #E8F5E9; color: #2E7D32; padding: 12px 20px; border-radius: 8px; font-weight: bold; font-size: 1.2rem; border: 1px solid #A5D6A7; }
    .status-rejected { background-color: #FFEBEE; color: #C62828; padding: 12px 20px; border-radius: 8px; font-weight: bold; font-size: 1.2rem; border: 1px solid #EF9A9A; }
</style>
'''

# -----------------------------------------------------------------------------
# CONFIGURATION VALIDATION FUNCTIONS
# -----------------------------------------------------------------------------
def validate_configuration():
    """Validate configuration parameters for scientific consistency."""
    # Ensure L_MAX > LATENCY_TARGET_MS for proper normalization
    if L_MAX <= LATENCY_TARGET_MS:
        raise ValueError(f"L_MAX ({L_MAX}) must be greater than LATENCY_TARGET_MS ({LATENCY_TARGET_MS}) for proper latency normalization")
    
    # Validate MIN_OUTAGE_GAP_S is positive
    if MIN_OUTAGE_GAP_S <= 0:
        raise ValueError(f"MIN_OUTAGE_GAP_S ({MIN_OUTAGE_GAP_S}) must be positive")
    
    # Validate target thresholds are within valid range (0-1)
    for param_name in ["AVAILABILITY_TARGET", "CONTINUITY_TARGET", "INTEGRITY_TARGET"]:
        value = globals()[param_name]
        if not 0 <= value <= 1:
            raise ValueError(f"{param_name} ({value}) must be between 0 and 1")
    
    return True


# -----------------------------------------------------------------------------
# REQUIREMENT REGISTER & PROVENANCE METADATA
# -----------------------------------------------------------------------------
# Packet-log screening criteria. Values are fractions unless the unit is ms or %.
# Gates determine the recording test result. Research indices and contextual rows are reported separately.
REQUIREMENT_REGISTER = [
    dict(id="C2-AVA-001", metric_key="availability", type="min", unit="fraction",
         target_val=AVAILABILITY_TARGET, role="gate",
         title=("Отримані повідомлення відносно очікуваних", "Received vs expected messages"),
         source=("99,3 % – авторський поріг для цього тесту. Рахуємо різні номери повідомлень відносно очікуваної кількості. Оцінка наскрізної доступності послуги за D2.4, Appendix G, PERF.0010 потребує інших даних.",
                 "99.3% is the author's threshold for this test. Distinct message numbers are compared with the expected count. Assessing end-to-end service availability under D2.4 Appendix G, PERF.0010 requires other evidence.")),
    dict(id="C2-CON-001", metric_key="continuity", type="min", unit="fraction",
         target_val=CONTINUITY_TARGET, role="gate",
         title=("Частка часу поза тривалими інтервалами за бортовими мітками", "Share of time outside long gaps by onboard timestamps"),
         source=("Цільова частка часу задана авторами тесту. Межа інтервалу береться з параметрів перевірки. За бортовими мітками весь інтервал понад межу зараховується до перерв у записі.",
                 "The target time fraction is author-defined. The interval threshold comes from the test settings. The full interval between onboard timestamps counts as a recording gap when it exceeds the cutoff.")),
    dict(id="C2-LAT-001", metric_key="l_p95", type="max", unit="ms",
         target_val=LATENCY_TARGET_MS, role="gate",
         title=("L₉₅ затримки після корекції базового зсуву", "L₉₅ delay after baseline correction"),
         source=("Поріг обраного профілю", "Selected profile threshold")),
    dict(id="C2-MIN-001", metric_key="r_min", type="min", unit="%",
         target_val=R_C2_MIN_THRESHOLD_PCT, role="context",
         title=("Найнижча оцінка серед чотирьох компонентів", "Lowest of the four component scores"),
         source=("Авторська нижня межа моделі (R_C2_MIN_THRESHOLD_PCT).",
                 "Author's component floor (R_C2_MIN_THRESHOLD_PCT).")),
    dict(id="C2-IDX-001", metric_key="r_linear", type="min", unit="%",
         target_val=R_C2_THRESHOLD_PCT, role="index",
         title=("Підсумкова оцінка потоку телеметрії (R_C2)", "Packet recording research index R_C2"),
         source=("Авторський орієнтир для порівняння симуляцій.",
                 "Author-defined reference for comparing simulations.")),
    dict(id="C2-INT-001", metric_key="c2_data_completeness", type="min", unit="fraction",
         target_val=COMPLETENESS_TARGET, role="gate",
         title=("Повнота послідовності номерів пакетів", "Packet sequence completeness"),
         source=("Авторська ціль. Порівнюємо кількість різних номерів із розміром діапазону від першого до останнього для одного підтвердженого потоку. Частку пакетів із помилками (PER) визначають окремо.",
                 "Author-defined target. Compare distinct sequence numbers with the inclusive sequence range for one confirmed stream. Packet error rate requires a separate measurement.")),
    dict(id="NAV-FIX-001", metric_key="i_gnss", type="min", unit="fraction",
         target_val=0.95, role="context",
         title=("Частка записів із 3D-фіксацією або кращою", "Share of records with a 3D fix or better"),
         source=("Авторський діагностичний поріг для gnss_fix_type ≥ 3.", "Author's diagnostic threshold for gnss_fix_type ≥ 3.")),
    dict(id="C2-LAT-002", metric_key="l_p95_voice", type="max", unit="ms",
         target_val=400.0, role="context",
         title=("Максимальна затримка ретрансляції голосових повідомлень диспетчера (ATC)", "Maximum ATC voice relay delay"),
         source=("CORUS-XUAM-050, Ed. 4: орієнтир лише для ретрансляції голосових повідомлень диспетчерської служби (ATC). За даними телеметрії затримку передавання голосу визначити неможливо.",
                 "CORUS-XUAM-050, Ed. 4: reference for ATC voice relay only. The packet CSV contains no voice measurement.")),
]

# -----------------------------------------------------------------------------
# DATA SANITY & QUALITY CHECKS DEFINITIONS
# -----------------------------------------------------------------------------
DATA_SANITY_CHECKS = [
    {
        "check_id": "CHK-001",
        "name": "Monotonicity Check",
        "desc": "Перевірка монотонності зростання бортового часу (timestamp_board_ms)."
    },
    {
        "check_id": "CHK-002",
        "name": "Sequence Integrity Check",
        "desc": "Перевірка відсутності дублікатів і некоректних значень seq_id."
    },
    {
        "check_id": "CHK-003",
        "name": "Duration Sufficiency",
        "desc": "Перевірка достатності тривалості запису (не менше 10 секунд)."
    },
    {
        "check_id": "CHK-004",
        "name": "Zero/Negative Delay Check",
        "desc": "Перевірка некоректних або від'ємних часових затримок."
    },
    {
        "check_id": "CHK-005",
        "name": "Sampling Rate Alignment",
        "desc": "Перевірка відповідності фактичної частоти запису до заявленої f_up."
    }
]

# -----------------------------------------------------------------------------
# BASELINE AGGREGATION MODELS
# -----------------------------------------------------------------------------
AGGREGATION_MODELS = {
    "linear": {
        "name": "Лінійна зважена сума (Weighted Arithmetic Mean)",
        "formula": "R_linear = w_A*A + w_C*C + w_L*f_L + w_I*I",
        "description": "Класична базова модель. Дозволяє взаємну компенсацію показників."
    },
    "geometric": {
        "name": "Геометричне середнє (Weighted Geometric Mean)",
        "formula": "R_geom = A^w_A * C^w_C * f_L^w_L * I^w_I",
        "description": "Суворіша модель. Значно карає підсумковий бал за деградацію навіть одного параметра."
    },
    "minimum": {
        "name": "Принцип найслабшої ланки (Minimum Criterion / Weakest Link)",
        "formula": "R_min = min(A, C, f_L, I)",
        "description": "Найсуворіший орієнтир для safety-critical місій. Базується на найгіршому показнику."
    }
}

# -----------------------------------------------------------------------------
# MONTE CARLO CORRELATION MATRIX (P1-2)
# Джерело: Sklar (1959) copula theory; Nelsen (2006), "An Introduction to Copulas"
# Аналог з телеком-інженерії: series reliability of C2 network components
# Order: (Availability, Continuity, Latency, Completeness)
# -----------------------------------------------------------------------------
MC_CORRELATION_MATRIX = [
    [ 1.00,  0.75, -0.60,  0.55],  # Availability
    [ 0.75,  1.00, -0.50,  0.50],  # Continuity
    [-0.60, -0.50,  1.00, -0.40],  # Latency
    [ 0.55,  0.50, -0.40,  1.00],  # Completeness
]

MC_CORRELATION_PROVENANCE = {
    "source": "Sklar (1959) copula theory; Nelsen (2006) 'An Introduction to Copulas'",
    "method": "Simplified Gaussian copula: correlated standard normals -> uniforms via CDF -> target marginals via inverse CDF",
    "rationale": "Uncorrelated Monte Carlo underestimates uncertainty width. C2 link parameters degrade "
                 "synchronously under network failures (Availability drops -> Continuity drops -> Latency rises -> "
                 "Completeness suffers). Empirical correlations based on telecom series-reliability heuristics.",
    "impact": "Correlated MC produces wider CI95 (more realistic), higher P(fail) under stress, "
              "and better reflects worst-case scenarios for BVLOS operations."
}

# -----------------------------------------------------------------------------
# BOTTLENECK DIAGNOSTICS & CORRECTIVE ACTIONS
# -----------------------------------------------------------------------------
CORRECTIVE_ACTIONS_LOOKUP = {
    "l_p95": {
        "issue": "Затримка L₉₅ перевищує сценарний поріг L_threshold.",
        "severity": "High (Ризик виникнення Non-Conformance Alerts у U-space)",
        "action": "Збільшити пріоритет C2-каналу (перехід на 5G URLLC Slice), збільшити частоту f_up або звузити польотний коридор.",
        "owner": "Оператор БАС / Провайдер стільникового зв'язку"
    },
    "availability": {
        "issue": "Доступність каналу C2 нижче цільового значення 98.0%.",
        "severity": "Critical (Ризик втрати зв'язку та переходу в режим Lost Link)",
        "action": "Провести радіочастотний аудит покриття вздовж маршруту або переключитися на дубльований модуль (Dual-SIM / SatCom).",
        "owner": "Інженер з телекомунікацій / Оператор БАС"
    },
    "continuity": {
        "issue": "Виявлено інтервали між бортовими мітками понад 2 с.",
        "severity": "High (Переривання безперервності передачі телеметрії)",
        "action": "Оптимізувати параметри хендоверу (Handover) між базовими станціями або підключити буферну чергу пакетів.",
        "owner": "Провайдер мережі зв'язку (MNO)"
    },
    "c2_data_completeness": {
        "issue": "Повнота послідовності пакетів нижче 99.5%.",
        "severity": "Medium (Втрата окремих телеметричних кадрів)",
        "action": "Перевірити бортовий модуль зв'язку на наявність переповнення буфера або електромагнітних завад.",
        "owner": "Бортовий інженер БАС"
    }
}
