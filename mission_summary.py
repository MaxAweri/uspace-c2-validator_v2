"""Field labels, ordering and values shared by the web and PDF mission summaries."""


from report_language import verdict_text
from zone_conditions import zone_rows
from air_risk import MAP_CLASS, MAP_LABEL, TREE

ROUTE_TITLE = ("Місія та маршрут","Mission and route")


def route_rows(mission, ua):
    options = {"yes": ("Так", "Yes"), "no": ("Ні", "No")}
    labels = options.get(mission["pilot_visual_contact"])
    visibility = labels[0 if ua else 1] if labels else None
    return [("Мета операції","Operation objective",mission["objective"]),
            *[(uk, en, mission[key]) for key, uk, en in (
                ("task", "Вид робіт", "Type of operation"),
                ("phase", "Ділянка для перевірки", "Phase to assess"),
                ("pilot_role", "Основна дія пілота", "Main pilot activity"))
              if mission.get(key) and (key != "task" or mission[key] != mission["objective"])],
            *([("Питання оператора про C2","Operator C2 question",mission["c2_question"])] if mission.get("c2_question") else []),
            ("Країна реєстрації оператора","Operator registration country",mission["registration_country"]),
            ("Країна польоту","Country of operation",mission["operation_country"]),
            ("Місце та умови","Location and conditions",mission["conditions"]),
            ("Відстань в один бік, км","One-way distance, km",mission["one_way_route_km"]),
            ("Пілот бачить БАС на всьому маршруті","Aircraft visible throughout the route",visibility)]


EQUIPMENT_TITLE = ("БАС та встановлене обладнання","Aircraft and installed equipment")


def equipment_rows(mission, ua):
    equip = mission["equipment"]
    return [("Модель БАС","Aircraft model",equip["aircraft"]),
            ("Комплектація зв’язку","Link configuration",equip.get("configuration_description") or (("Комплект з каталогу" if ua else "Catalogue configuration") if mission["equipment_preset_source"] else ("Власний комплект" if ua else "Custom kit"))),
            ("Радіомодуль C2","C2 radio",equip["radio"]),
            ("Наземна станція","Ground station",equip["ground_station"]),
            ("Комплект антен","Antenna set",equip["antennas"]),
            ("Джерело комплектації","Configuration source",mission["equipment_preset_source"]),
            ("Примітка оператора","Operator note",mission["note"])]

def report_sections(report, ua):
    """Ordered field tables for the active mission and the exported report."""
    def tr(uk, en):
        return uk if ua else en

    context = report["evidence_context"]
    mission, rec = context["mission"], context["recording"]
    sora = mission["sora"]
    unknown = tr("Поки невідомо", "Unknown")
    def choice(value, options):
        if value is None or value == "unknown":
            return unknown
        return tr(*options[value]) if value in options else value

    yes_no = {"yes": ("Так","Yes"), "no": ("Ні","No")}

    rows, notes = [], []
    rows.extend(route_rows(mission, ua))
    if mission.get("zone_conditions"):
        rows.extend(zone_rows(mission["zone_conditions"], ua))
    rows.extend(mission.get("trial_plan", []))
    rows.extend(mission.get("command_rows", []))
    yield "mission", tr(*ROUTE_TITLE), rows, notes

    rows, notes = [], []
    rows.extend(equipment_rows(mission, ua))
    rows.extend(mission.get("configuration_history", []))
    yield "equipment", tr(*EQUIPMENT_TITLE), rows, notes

    rows, notes = [], []
    g, final = mission["igrc"], mission["grc"]
    rows.extend([("Характеристики БАС","Specification basis",choice(g["spec_mode"],{"model":("Дані моделі","Model specifications"),"manual":("Ручний ввід","Manual entry")})),
            ("Тип БАС","Aircraft type",choice(g["aircraft_type"],{"single_multirotor":("Один мультикоптер","Single multirotor"),"other":("Інший","Other")})),
            ("Злітна маса, г","Take-off mass, g",g["takeoff_mass_g"] if g["mass_upper_bound_g"] is None else f"< {g['mass_upper_bound_g']:g}"),
            ("Максимальний габарит, м","Maximum dimension, m",g["dimension_m"]),
            ("Максимальна швидкість, м/с","Maximum speed, m/s",g["speed_m_s"]),
            ("Джерело характеристик","Specification source",g["aircraft_reference"])])
    yield "igrc", tr("Характеристики для оцінки наземного ризику","Aircraft characteristics for ground risk"), rows, notes

    rows, notes = [], []
    ground = [("Умови на землі","Ground conditions",choice(g["ground_area"],{"density":("За найбільшою густотою","Highest population density"),"controlled":("Уся територія контрольована","Entire ground area controlled")}))]
    if g["ground_area"] == "density":
        ground.append(("Найбільша густота, осіб/км²","Highest density, people/km²",g["density_per_km2"]))
    if g["over_assembly"] is not None:
        ground.append(("Політ над скупченням людей","Flight over assemblies of people",choice(g["over_assembly"],yes_no)))
    ground.extend([("Карта зони / джерело","Footprint map / source",g["ground_reference"]),("Початковий клас наземного ризику (iGRC)","Initial iGRC",g["igrc"]),
            ("Підстава кінцевого GRC","Final GRC basis",choice(final["mode"],{"none":("Зниження не заявляю","No reduction claimed"),"documented":("Оцінка за додатком B","Annex B assessment")}))])
    if final["mode"] == "documented":
        ground.extend([("Захід","Measure",final.get("measure")),("Заявлений клас","Reported GRC",final.get("reported")),("Документ і пункт","Evidence reference",final["reference"])])
    rows.extend(ground+[("Кінцевий клас наземного ризику (GRC)","Final GRC",final["final"])])
    yield "grc", tr("Оцінка наземного ризику","Ground risk assessment"), rows, notes

    rows, notes = [], []
    initial, residual, tactical = mission["iarc"], mission["residual"], mission["tactical"]
    air = []
    for key, value in initial["answers"].items():
        names = {"official_map": MAP_LABEL, "map_class": MAP_CLASS}.get(key) or TREE[key][:2]
        values = {**yes_no, "low":("< 500 ft AGL","< 500 ft AGL"),"high":("> 500 ft AGL, < FL600","> 500 ft AGL, < FL600"),"other":("Межа або кілька діапазонів","Boundary or multiple bands")}
        if key.startswith("urban"):
            values.update(yes=("Міська","Urban"),no=("Сільська","Rural"))
        air.append((*names,choice(value,values)))
    if initial.get("map_reference"):
        air.append(("Джерело карти","Map reference",initial["map_reference"]))
    air.extend([("Початковий клас повітряного ризику (ARC)","Initial ARC",initial["initial_arc"]),
                ("Підстава залишкового ARC","Residual ARC basis",choice(residual["basis"],{"same":("Залишаю початковий ARC","Retain initial ARC"),"assessment":("Оцінка стратегічних заходів","Strategic assessment"),"map":("Офіційна карта","Official map")}))])
    if residual["basis"] in ("assessment","map"):
        air.extend([("Оцінене обмеження","Assessed restriction",choice(residual.get("measure"),{"time":("За часом","Time"),"volume":("За об’ємом","Volume"),"other":("Інше","Other")})),("Клас із джерела","Reported ARC",residual["reported_class"]),("Документ або шар карти","Document or map layer",residual["reference"])])
    rows.extend(air+[("Залишковий клас повітряного ризику (ARC)","Residual ARC",residual["residual_arc"]),
                ("Режим ділянки","Segment mode",choice(tactical["mode"],{"vlos":("VLOS","VLOS"),"ao":("BVLOS зі спостерігачами","BVLOS with observers"),"bvlos":("BVLOS без спостерігачів","BVLOS without observers"),"mixed":("Різні режими","Mixed modes")})),
                ("Тактичні заходи","Tactical mitigation",tactical["summary"]),("Вимоги до ефективності тактичних заходів (TMPR)","TMPR",tactical["tmpr"]),
                ("Процедура / докази","Procedure / evidence",tactical["reference"])])
    yield "air", tr("Повітряний ризик та тактичні заходи","Air risk and tactical mitigations"), rows, notes

    rows, notes = [], []
    groups = sora.get("basis_groups")
    if groups:
        for key, uk, en in (
            ("result", "Розрахунок SAIL", "SAIL calculation"),
            ("origin", "Походження вихідних даних", "Origin of inputs"),
            ("ground", "Наземний ризик (GRC)", "Ground risk (GRC)"),
            ("air", "Повітряний ризик (ARC)", "Air risk (ARC)"),
            ("check", "Що потрібно перевірити", "What to verify"),
        ):
            lines = list(groups.get(key, []))
            if key == "check":
                lines.extend(step["text"] for step in sora.get("calculation_steps", []))
            if lines:
                rows.append((uk, en, "\n".join(lines)))
    else:
        notes.extend(sora.get("basis_notes", []))
    rows.append(("Режим вибору SAIL","SAIL selection",choice(sora.get("input_mode"),{"auto":("Використати розрахунок","Use calculated level"),"manual":("Власне значення","Operator entry")})))
    if not groups:
        rows.append(("SAIL за розрахунком","Calculated SAIL",sora["calculated_sail"]))
    if sora.get("input_mode") == "manual" or sora.get("operator_sail"):
        rows.append(("SAIL оператора","Operator SAIL",sora["operator_sail"]))
        if sora.get("override_reason"):
            rows.append(("Підстава вибору оператора","Basis for operator selection",sora["override_reason"]))
    rows.extend([("SAIL для C2","SAIL used for C2",sora["sail"]),("Вимоги до обґрунтування цілі операційної безпеки № 06 (OSO № 06)","OSO #06 robustness",sora["oso06_required_robustness"]),
            ("Метод оцінки","Assessment method",sora["rules_version"]),("Матеріали оцінки SORA","SORA reference",sora["assessment_reference"])])
    rows.extend(sora.get("assurance_refs", []))
    yield "sora", tr("SAIL та вимоги до C2","SAIL and C2 requirements"), rows, notes

    rows, notes = [], []
    if not sora.get("mission_requirements"):
        notes.append(tr("Вимоги для цієї місії ще не вказано.", "Mission-specific requirements have not been entered."))
    for requirement in sora.get("mission_requirements", []):
        rows.extend([("Формулювання","Requirement",requirement["title"]),
                ("Походження","Origin",requirement["source"]),
                ("Першоджерело","Source link",requirement["url"])] if requirement["url"] else
               [("Формулювання","Requirement",requirement["title"]), ("Походження","Origin",requirement["source"])])
        rows.extend([("Підстава для місії","Mission basis",requirement["basis"]),
                ("Наведені матеріали","Cited material","\n".join(requirement.get("evidence", [])) or tr("Матеріали ще не вказано.","No material cited yet.")),
                ("Що можна оцінити","Scope of review",requirement.get("finding")),
                ("Наступна дія","Next action","\n".join(requirement.get("actions", [requirement["next_action"]])))])
    yield "requirements", tr("Вимоги, які розглядає оператор", "Requirements under operator review"), rows, notes

    rows, notes = [], []
    types = {"manual":("Опис в інструкції","Manual description"),"limit":("Документована часова вимога","Documented time limit"),"observation":("Запис події та пульта","Event and controller recording")}
    rows.extend([("Наявні матеріали","Available evidence",", ".join(choice(k,types) for k in sora["alert_evidence_types"])),
            ("Інструкція, редакція і сторінка","Manual, revision and page",sora["manual_reference"]),
            ("Що побачить або почує пілот","What the pilot sees or hears",sora["pilot_indication"]),
            ("Походження опису","Description source",choice(sora.get("indication_origin"),{"manual":("Ручний ввід","Operator entry"),"manufacturer":("Інструкція виробника","Manufacturer manual")})),
            ("Процедура екіпажу","Crew procedure",sora["procedure_reference"]),
            ("Предмет звірки OSO №06","OSO #06 review topic",sora.get("review_topic")),
            ("Обґрунтована межа часу, мс","Documented time limit, ms",sora["alert_limit_ms"]),
            ("Джерело межі","Time limit source",sora["alert_limit_source"]),
            ("Спостереження на пульті","Controller observation",rec.get("pilot_observation_reference")),
            ("Виміряний час до індикації, мс","Observed event-to-alert time, ms",rec.get("alert_elapsed_ms"))])
    yield "indication", tr("Індикація на пульті та процедура екіпажу","Controller indication and crew procedure"), rows, notes

    rows, notes = [], []
    if report.get("report_type") == "ground":
        yield "recording", tr("Наземні приймання","Ground receptions"), [("Файл","File",report["dataset_name"]),("SHA-256","SHA-256",report["dataset_hash"]),("Рядків","Rows",report["sample_count"])], []
        return
    if report.get("report_type") == "blackbox":
        rows = [("Файл", "File", report["dataset_name"]), ("SHA-256", "SHA-256", report["dataset_hash"])]
        if report.get("reconstructed"):
            rows.append(("Походження", "Origin", tr("Реконструкція бортового запису для експерименту.", "Onboard recording reconstructed for this experiment.")))
        yield "recording", "Blackbox (Betaflight / INAV)", rows, []
        return
    if report.get("report_type") == "mission_documents":
        return
    radio = "states" in report
    inputs = report.get("inputs", {})
    recording = [("Файл","File",report["dataset_name"]),("SHA-256","SHA-256",report["dataset_hash"]),
                 ("Тип вхідних даних","Log type",tr("Стани радіолінії","Radio states") if radio else tr("Окремі повідомлення телеметрії","Telemetry messages")),
                 ("Записів / тривалість, с","Records / duration, s",f"{report['sample_count']} / {report['duration_s']:g}"),
                 ("Охоплення та умови запису","Recording coverage and conditions",rec["conditions"]),
                 ("Джерело або примітка","Recording reference or note",rec["source_or_note"])]
    if not radio:
        recording.extend([("Тип або назва потоку","Stream name or type",rec.get("stream")),
                          ("Очікувана частота, Гц","Expected rate, Hz",inputs["f_up_hz"]),
                          ("Джерело очікуваної частоти","Expected rate source",rec.get("rate_source")),
                          ("Нумерація повідомлень","Message numbering",choice(rec.get("sequence"),{"single":("Один потік із послідовним лічильником","Sequential counter for one stream")})),
                          ("Профіль тесту","Test profile",report["requirements"][0]["scenario"]),
                          ("Тестовий поріг L₉₅, мс","L₉₅ test threshold, ms",inputs["l_threshold_ms"])])
        if inputs.get("recording_gap_s") is not None:
            recording.extend([("Межа тривалого бортового інтервалу, с", "Long onboard interval threshold, s", inputs["recording_gap_s"]),
                              ("Підстава межі інтервалу", "Interval threshold basis", inputs.get("recording_gap_reference") or tr("Інженерна умова тесту", "Engineering test condition"))])
        if inputs.get("gnss_mode"):
            recording.append(("Режим GNSS","GNSS mode",inputs["gnss_mode"] if ua else inputs["gnss_mode"].replace(" м)", " m)")))
    recording.append(("Початкове число Монте-Карло","Monte Carlo seed",report["radio_monte_carlo"]["seed"] if radio else inputs["seed"]))
    rows.extend(recording)
    yield "recording", tr("Вхідні дані та умови перевірки","Recording and test conditions"), rows, notes


def criterion_rows(items, ua):
    def tr(uk, en):
        return uk if ua else en
    unknown = tr("Поки невідомо", "Unknown")
    rows = [(tr("Показник і джерело порога","Measurement and threshold source"),tr("Виміряно","Measured"),tr("Поріг","Threshold"),tr("Результат","Result"))]
    for row in items:
        def formatted(value):
            if value is None:
                return unknown
            return f"{value*100 if row['unit']=='fraction' else value:.3f}".rstrip("0").rstrip(".") + (tr(" мс", " ms") if row["unit"]=="ms" else "%")
        role = "" if row["role"]=="gate" else tr(" (довідково)", " (context)")
        rows.append((row["measurement"]+role+" · "+row["source"],formatted(row["value"]),
                     ("≤ " if row["comparison"]=="max" else "≥ ")+formatted(row["limit"]),verdict_text(row["verdict"], ua)))
    return rows


def review_rows(report, ua):
    def tr(uk, en):
        return uk if ua else en
    flags = report["reviewer_confirmations"]
    rows = []
    if report.get("reviewer"):
        rows.append(("Рецензент","Reviewer",report["reviewer"]))
    if report.get("review_notes"):
        rows.append(("Коментарі","Notes",report["review_notes"]))
    for uk,en,k in [("Джерела та застосовність","Sources and applicability","regulatory_review"),("Часове вікно та SHA-256","Recording window and SHA-256","log_window_and_hash"),("Фіксоване початкове число","Fixed random seed","fixed_seed")]:
        if any(flags.values()):
            rows.append((uk,en,tr("Підтверджено","Confirmed") if flags[k] else tr("Без підтвердження","Unconfirmed")))
    if not any(flags.values()):
        rows.append(("Підтвердження рецензента","Reviewer confirmations",tr("Джерела, часове вікно та відтворюваність очікують перевірки.","Sources, recording window and repeatability await review.")))
    return rows


def radio_state_rows(report, ua):
    def tr(uk, en):
        return uk if ua else en
    rows = [(tr("Борт","Air"),tr("Земля","Ground"),tr("Записів","Samples"),tr("Оцінка часу, с","Estimated time, s"))]
    rows.extend((s["air_status"],s["ground_status"],s["samples"],s["estimated_seconds"]) for s in report["states"])
    return rows


# Fills sampled from EASA application form Issue 2 (downloads/137931/en).
# Semantic assignments belong to this report, not to the reference form.
ROW_COLOURS = {"known": "#FFFFFF", "gap": "#D9D9D9", "action": "#DBE5F1"}
ROW_NAMES = {"known": ("Наявні дані", "Available information"),
             "gap": ("Бракує даних", "Missing information"),
             "action": ("Наступна дія", "Next action")}


def report_row_role(label, value):
    if value is None or value in ("", "Поки невідомо", "Unknown", "Поки не знаю", "I don’t know yet",
                                  "Матеріали ще не вказано.", "No evidence cited yet.", "No material cited yet.",
                                  "Поля немає в експорті.", "Field absent from export."):
        return "gap"
    if label in ("Бракує даних", "Чого бракує", "Missing information", "Обмеження оцінки", "Assessment limitation"):
        return "gap"
    if label in ("Перша дія", "First action", "Наступна дія", "Next action", "Наступні дії", "Next actions",
                 "Для розрахунку SAIL", "For calculated SAIL"):
        return "action"
    return "known"
