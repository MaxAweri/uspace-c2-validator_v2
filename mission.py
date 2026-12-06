"""Operator-supplied descriptions of a mission and the equipment used for a recording."""

import streamlit as st
from config import OSO06_ROBUSTNESS, SORA_RULE_VERSION, SORA_TABLE_14, sora_step_url

ANNEX_E = ("https://www.easa.europa.eu/en/document-library/easy-access-rules/online-publications/"
           "easy-access-rules-unmanned-aircraft-systems?erules-id=ERULES-1963177438-24088")

COMPONENTS = {
    "aircraft": ("БАС", "UAS"),
    "radio": ("Радіомодуль C2", "C2 radio"),
    "antennas": ("Комплект антен", "Antenna set"),
    "ground_station": ("Наземна станція", "Ground station"),
}

COUNTRIES = {
    "NL": ("Нідерланди", "Netherlands"),
    "DE": ("Німеччина", "Germany"),
    "PL": ("Польща", "Poland"),
    "UA": ("Україна", "Ukraine"),
    "FR": ("Франція", "France"),
    "CZ": ("Чехія", "Czechia"),
}

# Radio and controller are editable manufacturer examples for the planned aircraft.
AIRCRAFT = {
    "DJI FlyCart 30": (("вантажний", "cargo"), "DJI O3 — Pigeon (with DDR)-2T4R", "DJI RC Plus",
                       "https://www.dji.com/support/product/flycart-30"),
    "DJI FlyCart 100": (("вантажна доставка", "cargo delivery"), "DJI O4", "DJI TKPL 2",
                        "https://www.dji.com/flycart-100/specs"),
    "DJI Matrice 30": (("обстеження інфраструктури", "infrastructure inspection"), "DJI OcuSync (O3)", "DJI RC Plus",
                       "https://www.dji.com/support/product/matrice-30"),
    "DJI Matrice 30T": (("пошук людей з тепловізором", "thermal search and rescue"), "DJI OcuSync (O3)", "DJI RC Plus",
                        "https://www.dji.com/support/product/matrice-30"),
    "DJI Mavic 3E": (("для обстежень", "survey"), "DJI O3 Enterprise Transmission", "DJI RC Pro Enterprise",
                     "https://enterprise.dji.com/mavic-3-enterprise/specs"),
    "DJI Mini 4 Pro": (("легкий", "lightweight"), "DJI O4", "DJI RC 2",
                       "https://www.dji.com/support/product/mini-4-pro"),
}


INDICATIONS = {
    "DJI FlyCart 30": ("DJI User Manual · FlyCart 30 v1.1 · p. 22",
        "https://dl.djicdn.com/downloads/DJI_FlyCart_30/20250709/DJI_FlyCart_30_User_Manual_v1.1_0709.pdf#page=22",
        "Під час польоту DJI Pilot 2 показує повідомлення про слабкий сигнал передачі.",
        "During flight DJI Pilot 2 displays a prompt when the transmission signal is weak."),
    "DJI FlyCart 100": ("DJI User Manual · FlyCart 100 v1.0 · p. 44",
        "https://dl.djicdn.com/downloads/DJI_FlyCart_100/20251127/DJI_FlyCart_100_User_Manual_v1.0_en_i.pdf#page=44",
        "Перед зльотом DJI Delivery може показати підказку про слабке з’єднання. Цей пункт описує передпольотну перевірку.",
        "DJI Delivery may prompt for a weak link before takeoff. This section covers the preflight check."),
    "DJI Matrice 30": ("DJI User Manual · Matrice 30 Series v2.2 · p. 96 §6",
        "https://dl.djicdn.com/downloads/matrice-30-series/20241022UM/Matrice30_Series_User_Manual_v2.2_ENI.pdf#page=96",
        "Якість відео та зв’язку з пультом: три зелені, дві жовті або одна червона точка. При втраті сигналу — червоний значок роз’єднання.",
        "Video and controller link quality: three green, two yellow or one red dot. A red disconnected icon indicates signal loss."),
    "DJI Mini 4 Pro": ("DJI User Manual · Mini 4 Pro · 2024-01 · p. 90",
        "https://dl.djicdn.com/downloads/DJI_Mini_4_Pro/20240115/DJI_Mini_4_Pro_User_Manual-EN.pdf#page=90",
        "Під час польоту DJI Fly показує повідомлення про слабкий сигнал передачі.",
        "DJI Fly displays a weak transmission signal prompt during flight."),
    "DJI Mavic 3E": ("DJI User Manual · Mavic 3 Enterprise Series · 2025-09 · p. 65 §6",
        "https://dl.djicdn.com/downloads/DJI_Mavic_3_Enterprise/20250916/DJI_Mavic_3_Enterprise_Series_User_Manual_EN.pdf#page=65",
        "Якість відео та керування: три білі, дві жовті або одна червона точка. При втраті сигналу — червоний значок роз’єднання.",
        "Video and control signal quality: three white, two yellow or one red dot. Signal loss shows a red disconnected icon."),
}
INDICATIONS['DJI Matrice 30T'] = INDICATIONS['DJI Matrice 30']


def mission_focus(key):
    if st.session_state.get(key):
        st.session_state.mission_help = key
    elif st.session_state.get("mission_help") == key:
        st.session_state.mission_help = None


def country_field(label, help_text, key, ua):
    manual = "Інша країна…" if ua else "Other country…"
    options = {code: names[0 if ua else 1] for code, names in COUNTRIES.items()}
    options["manual"] = manual
    with st.expander(label, expanded=True, key=f"{key}_group", on_change=mission_focus, args=(f"{key}_group",)):
        selected = st.selectbox(label, options, label_visibility="collapsed", on_change=lambda: setattr(st.session_state, "mission_help", f"{key}_group"), index=None, format_func=options.get, key=f"{key}_choice",
                                help=help_text, placeholder="Почніть вводити назву країни" if ua else "Type a country name")
        if selected == "manual":
            value = st.text_input("Введіть назву країни" if ua else "Enter the country name", key=f"{key}_custom")
            return value.strip() or None, None
    return options.get(selected), selected


def planned_equipment(ua):
    lang = 0 if ua else 1
    choices = {"unknown": "Модель ще не обрана" if ua else "Model not yet selected"}
    for model in AIRCRAFT:
        choices[model] = model
    choices["manual"] = "Ручний ввід" if ua else "Manual entry"
    with st.container(border=True, key="fields_aircraft"):
        choice = st.selectbox("Модель безпілотника" if ua else "Aircraft model", choices,
                              format_func=choices.get, key="mission_aircraft_choice",
                              help=("Оберіть дрон для цієї місії. Точну назву та версію можна знайти на табличці корпусу "
                                    "або в документації виробника. Для власної збірки оберіть ручний ввід. "
                                    "Якщо ще підбираєте дрон, продовжуйте з невизначеною моделлю."
                                    if ua else "Select the aircraft for this mission. Check the nameplate or manual for "
                                    "the model and version. Use manual entry for a custom build. If you are still choosing "
                                    "an aircraft, continue with the model not yet selected."))
        model = choice if choice in AIRCRAFT else None
        if choice == "manual":
            model = st.text_input("Назва моделі або власної збірки" if ua else "Model or custom build name",
                                  key="mission_aircraft_custom").strip() or None
        preset = AIRCRAFT.get(choice)
        prefix = f"mission_kit_{choice}_{model or ''}"
    with st.container(border=True, key="fields_radios"):
        kits = {}
        if preset:
            _, radio, controller, source = preset
            kits["stock"] = (radio, controller)
            if model == "DJI FlyCart 30":
                kits["dual"] = (radio, "2 × DJI RC Plus (Dual Operator)")
            if model == "DJI Mini 4 Pro":
                kits["rc_n2"] = (radio, "DJI RC-N2")
        labels = {code: pair[1] for code, pair in kits.items()}
        labels["other"] = "Інша комплектація…" if ua else "Other configuration…"
        kit_key = f"{prefix}_configuration"
        default = next(iter(labels))
        if preset and kit_key not in st.session_state:
            # Older mission files store the components directly.
            previous = (st.session_state.get(f"{prefix}_radio", radio),
                        st.session_state.get(f"{prefix}_controller", controller))
            default = next((code for code, pair in kits.items() if pair == previous), "other")
        kit = st.selectbox("Комплектація зв’язку" if ua else "Link configuration", list(labels),
                           index=None if kit_key in st.session_state else list(labels).index(default),
                           format_func=labels.get, key=kit_key,
                           help="Оберіть комплект за пультом або вкажіть власне обладнання."
                                if ua else "Choose the configuration by controller or enter your own equipment.")
        description = None
        if kit in kits:
            radio, controller = kits[kit]
            st.write(f"{COMPONENTS['radio'][lang]} · {radio}")
            st.write(f"{COMPONENTS['ground_station'][lang]} · {controller}")
            st.caption(f"[{'Дані виробника' if ua else 'Manufacturer specifications'}]({source})")
        else:
            description = st.text_input("Назва або опис вашої комплектації" if ua else "Custom configuration name or description",
                                        key=f"{prefix}_description").strip() or None
            radio = st.text_input(COMPONENTS["radio"][lang], key=f"{prefix}_radio")
            controller = st.text_input(COMPONENTS["ground_station"][lang], key=f"{prefix}_controller")
    modes = {"stock": "Штатні антени" if ua else "Stock antennas",
             "other": "Інші антени" if ua else "Other antennas",
             "unknown": "Поки невідомо" if ua else "Not yet known"}
    if not model:
        del modes["stock"]
    antenna_index = None if f"{prefix}_antennas" in st.session_state else list(modes).index("stock" if preset else "unknown")
    with st.container(border=True, key="fields_antennas"):
        mode = st.selectbox(COMPONENTS["antennas"][lang], modes, index=antenna_index,
                            format_func=modes.get, key=f"{prefix}_antennas")
        antennas = None
        if mode == "stock" and model:
            antennas = f"{modes['stock']} {model}"
        elif mode == "other":
            antennas = st.text_input("Модель або опис встановлених антен" if ua else "Installed antenna model or description",
                                     key=f"{prefix}_custom_antennas").strip() or None
    equipment = {"aircraft": model, "radio": radio.strip() or None, "ground_station": controller.strip() or None,
                 "antennas": antennas}
    if description:
        equipment["configuration_description"] = description
    return equipment, mode, preset[3] if kit in kits else None


BLOCK_LABELS = {
    "mission": ("Місія", "Mission"),
    "equipment": ("БАС і комплектація", "Aircraft and equipment"),
    "sora": ("SAIL і докази C2", "SAIL and C2 evidence"),
    "recording": ("Журнал зв’язку", "Link recording"),
    "analysis": ("Перевірка зв’язку за журналом", "Check the link recording"),
    "report": ("Звіт місії", "Mission report"),
}


def select_block(name):
    if st.session_state[f"block_{name}"]:
        st.session_state.active_block = name
        for other in BLOCK_LABELS:
            if other != name and st.session_state.get(f"block_{other}"):
                st.session_state[f"block_{other}"] = False
    elif st.session_state.get("active_block") == name:
        st.session_state.active_block = None


def focus_risk_group(selected=None):
    if selected is None or st.session_state[f"group_{selected}"]:
        for other in ("ground", "air", "tactical", "indication"):
            if other != selected:
                st.session_state[f"group_{other}"] = False


def sidebar_blocks(ua):
    st.session_state.setdefault("active_block", "mission")
    panels = {}
    for name, labels in BLOCK_LABELS.items():
        panels[name] = st.sidebar.expander(labels[0 if ua else 1], expanded=name == "mission",
                                          key=f"block_{name}", on_change=select_block, args=(name,))
    parent = panels["sora"]
    panels["sora"] = parent.container(border=True, key="fields_sail")
    active = st.session_state.active_block
    groups = [
        ("ground", "Наземний ризик (GRC)" if ua else "Ground risk (GRC)", ("iGRC", "GRC"), ("igrc", "grc")),
        ("air", "Повітряний ризик (ARC)" if ua else "Air risk (ARC)", ("iARC", "Залишковий ARC" if ua else "Residual ARC"), ("iarc", "residual")),
        ("tactical", "Тактичні заходи · крок 6" if ua else "Tactical mitigations · step 6", (), ()),
    ]
    for key, title, names, keys in groups:
        group = parent.expander(title, key=f"group_{key}", on_change=focus_risk_group, args=(key,))
        if key == "tactical":
            group.caption(f"[Крок 6 у послідовності SORA]({sora_step_url(6)})" if ua else
                         f"[Step 6 in the SORA process]({sora_step_url(6)})")
        if names:
            tab_key = f"step_{key}"
            if key == "air" and st.session_state.get(tab_key) in ("Залишковий ARC", "Residual ARC"):
                st.session_state[tab_key] = names[1]
            panels.update(zip(keys, group.tabs(names, key=tab_key, on_change="rerun")))
            selected = keys[names.index(st.session_state[tab_key])]
        else:
            panels[key] = group
            selected = key
        if active == "sora" and group.open:
            active = selected
    return active, panels


from mission_profiles import planning_fields


def mission_card(ua, panels):
    with panels["mission"]:
        task, task_name, phase, role, suggested = planning_fields(ua)
        objective = st.text_input(
            "Що плануєте зробити?" if ua else "What operation are you planning?",
            placeholder="Доставити комутатор із берегового складу на судно." if ua else
            "Deliver a network switch from a shoreside warehouse to a ship.",
            key="mission_objective",
        )
        question = st.text_input(
            "Яке питання про C2 хочете перевірити? (необов’язково)" if ua else
            "Which C2 question would you like to investigate? (optional)",
            key="mission_c2_question",
            help="Власне формулювання має перевагу над вибраним типовим питанням." if ua else "Your wording takes precedence over the selected example question.",
            placeholder="Чи були перерви в телеметрії під час підходу до судна?" if ua else
            "Were there gaps in telemetry during the approach to the ship?",
        )
        registered, registered_code = country_field(
            "Країна реєстрації оператора" if ua else "Operator registration country",
            "Де ви або ваша організація зареєстровані як оператор БАС? Подивіться в документі про реєстрацію."
            if ua else "Where are you or your organisation registered as a UAS operator? Check your registration document.",
            "mission_registered", ua)
        country, country_code = country_field(
            "Країна польоту" if ua else "Country of operation",
            "У якій країні відбудеться політ? Вона може відрізнятися від країни реєстрації."
            if ua else "In which country will the flight take place? It can differ from the country of registration.",
            "mission_country", ua)
        with st.expander("Місце та маршрут" if ua else "Location and route", expanded=True, key="fields_route", on_change=mission_focus, args=("fields_route",)):
            conditions = st.text_input("Місце й заплановані умови" if ua else "Location and planned conditions",
                                       key="mission_conditions", on_change=lambda: setattr(st.session_state, "mission_help", "fields_route"))
            distance = st.number_input("Відстань в один бік, км" if ua else "One-way distance (km)",
                                       min_value=0.0, value=None, step=0.1, key="mission_distance_km",
                                       help="Довжина шляху від старту до призначення. Можна вказати приблизно або залишити порожнім."
                                       if ua else "Distance along the route from start to destination. An estimate is fine, or leave it blank.")
            visibility_labels = {"unknown": "Поки невідомо" if ua else "Not yet known",
                                 "yes": "Так" if ua else "Yes", "no": "Ні" if ua else "No"}
            visibility = st.radio("Чи бачитиме пілот дрон упродовж усього маршруту?" if ua else
                                  "Will the pilot see the aircraft throughout the route?", visibility_labels,
                                  format_func=visibility_labels.get, horizontal=True, key="mission_visual_contact",
                                  help="Йдеться про спостереження за самим дроном власними очима."
                                  if ua else "This refers to the pilot seeing the aircraft directly with their own eyes.")
    with panels["equipment"]:
        equipment, antenna_choice, preset_source = planned_equipment(ua)
        note = st.text_input("Примітка до запланованої конфігурації" if ua else "Planned configuration notes",
                             key=f"mission_note_{equipment['aircraft'] or ''}")
    return {
        **({"task": task_name, "phase": phase, "pilot_role": role} if task_name or phase or role else {}),
        "objective": objective.strip() or task_name or None, "c2_question": question.strip() or suggested or None, "registration_country": registered,
        "registration_country_code": registered_code, "operation_country": country, "operation_country_code": country_code,
        "conditions": conditions.strip() or None, "one_way_route_km": distance, "pilot_visual_contact": visibility,
        "antenna_choice": antenna_choice, "equipment_preset_source": preset_source,
        "equipment": equipment, "note": note.strip() or None,
    }


SAIL_ROWS = {
    2: ("I", "II", "IV", "VI"),
    3: ("II", "II", "IV", "VI"),
    4: ("III", "III", "IV", "VI"),
    5: ("IV", "IV", "IV", "VI"),
    6: ("V", "V", "V", "VI"),
    7: ("VI", "VI", "VI", "VI"),
}


def calculate_sail(grc, arc):
    if grc is None or not 1 <= grc <= 7 or arc not in ("ARC-a", "ARC-b", "ARC-c", "ARC-d"):
        return None
    return SAIL_ROWS[max(2, grc)]["abcd".index(arc[-1])]


def missing_ground_input(initial, final, ua):
    if initial["igrc"] is None:
        location = f"Наземний ризик (GRC) → iGRC ({initial['aircraft'] or 'БАС'})" if ua else f"Ground risk (GRC) → iGRC ({initial['aircraft'] or 'UAS'})"
        missing = []
        if initial["status"] in ("assembly_unknown", "assembly"):
            return location + (" · перевірте політ над скупченням людей" if ua else " · review overflight of assemblies")
        if initial["aircraft_type"] != "single_multirotor":
            missing.append("тип БАС (оцінка одного мультикоптера)" if ua else "aircraft type (single multirotor assessment)")
        if initial["mass_basis"] is None:
            missing.append("злітна маса" if ua else "take-off mass")
        if initial["dimension_m"] is None:
            missing.append("габарит" if ua else "dimension")
        if initial["speed_m_s"] is None:
            missing.append("максимальна швидкість" if ua else "maximum speed")
        if initial["ground_area"] is None:
            missing.append("умови на землі" if ua else "ground conditions")
        elif initial["ground_area"] == "density" and initial["density_per_km2"] is None:
            missing.append("густота населення" if ua else "population density")
        return location + " · " + (", ".join(missing) or ("перевірте межі таблиці" if ua else "review table applicability"))
    if final["mode"] == "documented":
        return ("Наземний ризик (GRC) → GRC · перевірте кінцевий клас та посилання на його оцінку." if ua else
                "Ground risk (GRC) → GRC · check the documented final class and its reference.")
    return ("Наземний ризик (GRC) → GRC · оберіть, чи заявляєте зниження ризику." if ua else
            "Ground risk (GRC) → GRC · select whether you claim a reduction.")


ASSURANCE_DOCS = {
    "operator": ("Декларація оператора про досягнення потрібної цілісності", "Operator declaration of achieved integrity"),
    "designer": ("Декларація розробника про досягнення потрібної цілісності", "Designer declaration of achieved integrity"),
    "moc": ("Заява розробника за MoC для OSO №06", "Designer statement under the OSO #06 MoC"),
    "dvr": ("Звіт EASA про перевірку конструкції (DVR)", "EASA design verification report (DVR)"),
    "tc": ("Сертифікат типу або обмежений сертифікат типу EASA", "EASA type or restricted type certificate"),
}
ASSURANCE_PROFILE = {"I": (), "II": ("operator", "designer"), "III": ("operator", "moc"),
                     "IV": ("dvr",), "V": ("tc",), "VI": ("tc",)}


def assurance_check(panel, mission, ua):
    sail = mission["sora"]["sail"]
    if not sail:
        return []
    i = 0 if ua else 1
    title = ("Комплектність посилань · OSO №06 Assurance", "Reference completeness · OSO #06 Assurance")[i]
    with panel.expander(title, key="assurance_panel"):
        st.markdown(f"[EASA · SORA 2.5 · Annex E · OSO №06 · Assurance]({ANNEX_E})")
        st.caption(("Вкажіть документ, редакцію та пункт, що охоплює обрану комплектацію й операцію. Наприклад, для SAIL IV — номер DVR і розділ про канал. PASS тут означає, що посилання перелічено. Зміст та чинність перевіряє людина.",
                    "Enter the document, revision and section covering this configuration and operation. For SAIL IV, for example, cite the DVR number and link section. PASS means references are listed. Content and validity require human review.")[i])
        rows = []
        required = ASSURANCE_PROFILE[sail]
        if not required:
            st.write("NR")
            return [("Комплектність посилань · OSO №06 Assurance","Reference completeness · OSO #06 Assurance","NR")]
        import hashlib
        import json
        scope = hashlib.sha256(json.dumps(mission["equipment"],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        present = 0
        for key in required:
            label = ASSURANCE_DOCS[key]
            ref = st.text_input(label[i], key=f"assurance_{key}_{scope}").strip()
            rows.append((*label, ref or ("Потрібне посилання","Reference needed")[i]))
            present += bool(ref)
        result = ("PASS" if present == len(required) else ("Бракує посилань","References missing")[i]) + f" · {present}/{len(required)}"
        st.write(result)
        rows.insert(0,("Комплектність посилань · OSO №06 Assurance","Reference completeness · OSO #06 Assurance",result))
        rows.append(("Підстава пресета","Preset source",ANNEX_E))
        return rows


def show_sail_guidance(sail, ua):
    level = OSO06_ROBUSTNESS[sail]
    st.subheader(f"SAIL {sail} · OSO №06 · {level}")
    st.markdown((f"[Крок 9 SORA]({sora_step_url(9)})" if ua else f"[SORA step 9]({sora_step_url(9)})")
                + f" · [EASA · Table 14 · OSO №06]({SORA_TABLE_14})")
    if level == "NR":
        st.write("NR означає, що демонструвати цю ціль компетентному органу не потрібно. Для власної перевірки можна записати, як пілот контролює канал і яку індикацію бачить."
                 if ua else "NR means that demonstration of this objective to the authority is not required. For your own review, record how the pilot monitors the link and what the controller displays.")
        return
    if level == "Low":
        st.write("Приклад EASA для Low — пілот бачить індикатор рівня прийнятого сигналу C2 та отримує попередження, коли сигнал стає надто слабким. Звірте обидві ознаки з керівництвом і запишіть, яка індикація передбачена у вашій комплектації."
                 if ua else "EASA’s Low example combines a C2 signal-strength display with a low-signal alert. Check both against the manual and record the indication available on your configuration.")
        st.markdown(f"[EASA · OSO №06 · Integrity · Low · Criteria #1–2, comments 3 / 2]({ANNEX_E})")
    if sail == "II":
        guidance = ("Для Low оператор і розробник декларують досягнення потрібного рівня цілісності кожен за своїм критерієм. Збережіть посилання на декларації та версію БАС. Для SAIL II EASA допускає заяву розробника без посилання на опублікований MoC.",
                    "At Low, the operator and designer each declare the required integrity for their criterion. Record the declarations and aircraft version. For SAIL II, EASA allows a designer statement without a reference to a published MoC.")
    elif sail == "III":
        guidance = ("Запросіть заяву розробника щодо відповідності MoC для OSO №06 за формою, доданою до MoC. Звірте модель, комплектацію та обмеження. Окремо вкажіть процедуру оператора для контролю зв’язку.",
                    "Request the designer’s OSO #06 MoC statement using the form attached to the MoC. Check the aircraft model, configuration and limitations. Also identify the operator’s link-monitoring procedure.")
    elif sail == "IV":
        guidance = ("Для Medium розробник отримує звіт EASA про перевірку конструкції (DVR). Запишіть номер і редакцію DVR та перевірте, чи охоплює він заявлену цілісність C2 саме вашої комплектації й умов. Процедуру контролю зв’язку визначає оператор.",
                    "At Medium, the designer obtains an EASA design verification report (DVR). Record its number and revision and review whether it covers the claimed C2 integrity for your configuration and conditions. The operator defines the monitoring procedure.")
    else:
        guidance = ("Для High звірте сертифікат типу або обмежений сертифікат типу EASA за Part 21. Перевірте охоплену конструкцію та обмеження. За критеріями цілісності High додатково перевірте використання ліцензованих частот для C2 та відповідний дозвіл.",
                    "At High, review the EASA type or restricted type certificate under Part 21, its design scope and limitations. The High integrity criteria also call for licensed C2 frequencies; check the corresponding spectrum authorisation.")
    st.write(guidance[0 if ua else 1])
    st.markdown(f"[EASA · OSO №06 · Assurance · {level} · Criteria #1–2]({ANNEX_E})")
    if sail == "III":
        st.markdown("[EASA · SAIL III · Means of Compliance · OSO №06](https://www.easa.europa.eu/en/document-library/product-certification-consultations/means-compliance-moc-design-uas-operated-sail)")
    if level == "High":
        st.markdown(f"[EASA · OSO №06 · Integrity · High · Criteria #1–2]({ANNEX_E})")


def sail_steps(initial, final, mission, ua):
    steps = []
    def add(group, tab, uk, en):
        steps.append(dict(group=group, tab=tab, text=uk if ua else en))
    if final["final"] is None:
        tab = "iGRC" if initial["igrc"] is None else "GRC"
        detail = missing_ground_input(initial, final, ua)
        if initial["ground_area"] == "density" and initial["density_per_km2"] is None:
            detail += (" · Введіть найбільшу густоту в усій зоні ризику, осіб/км², і зазначте карту або шар даних." if ua else " · Enter the maximum population density across the risk footprint in people/km² and cite the map or dataset.")
        if initial["status"] in ("outside_table", "outside_sora"):
            detail += (" · Перегляньте межі застосовності методу з компетентним органом." if ua else " · Review applicability with the competent authority.")
        add("ground", tab, detail, detail)
    elif final["final"] > 7:
        add("ground", "GRC", "Кінцевий GRC понад 7. Матриця SAIL не охоплює цей клас. Узгодьте подальшу оцінку з компетентним органом.", "Final GRC exceeds 7. Review the assessment with the authority because this class is outside the SAIL matrix.")
    residual = mission["residual"]
    if residual["residual_arc"] is None:
        initial_air = mission["iarc"]
        if initial_air["initial_arc"] is None and residual["basis"] != "map":
            detail = initial_air["summary"].rstrip(".") + "."
            add("air", "iARC", "iARC · " + detail + " Перевірте карту для місця та висоти. Якщо офіційної карти немає, оберіть «Ні» та пройдіть запитання про повітряний простір.", "iARC · " + detail + " Check the map for the location and altitude. If no official map exists, select No and complete the airspace questions.")
        add("air", "Залишковий ARC" if ua else "Residual ARC", residual["summary"] + " Якщо зниження не заявляєте, виберіть «Залишаю початковий ARC». Для офіційної карти залишкового ARC вкажіть клас і джерело.", residual["summary"] + " If no reduction is claimed, keep the initial ARC. For an official residual ARC map, enter its class and reference.")
    return steps


def open_sail_step(group, tab):
    st.session_state["group_" + group] = True
    focus_risk_group(group)
    st.session_state["step_" + group] = tab


# Each entry carries its source and the conditions under which it is useful.
LOST_LINK_FIELDS = {
    "manual": ("Поведінка за інструкцією · редакція й пункт", "Manual behaviour · revision and section"),
    "setting": ("Фактичне налаштування БАС · версія і запис перевірки", "Aircraft setting · version and check record"),
    "crew": ("Дія екіпажу · пункт процедури оператора", "Crew action · operator procedure section"),
}

C2_EXAMPLES = {
    "receiver": (("Приймання команд на борту", "Onboard command reception"),
                 ("Betaflight · Blackbox", "https://github.com/betaflight/betaflight/blob/4.5.2/src/main/blackbox/blackbox.c"),
                 ("Коли пілот керує проходом вручну, перевірте, чи приймач бачив сигнал і чи контролер вважав канали дійсними. Для INAV ці самі прапорці описані в [коді прошивки](https://github.com/iNavFlight/inav/blob/master/src/main/blackbox/blackbox.c).",
                  "During a manually controlled pass, check signal reception and flight channel validity. For INAV the same flags are documented in the [firmware](https://github.com/iNavFlight/inav/blob/master/src/main/blackbox/blackbox.c).")),
    "updates": (("Інтервали оновлення телеметрії на землі", "Ground telemetry update intervals"),
                ("MAVLink · GLOBAL_POSITION_INT", "https://mavlink.io/en/messages/common.html#GLOBAL_POSITION_INT"),
                ("Коли пілот стежить за маршрутом за наземною телеметрією, тривала пауза залишає попередню позицію на карті. Виміряйте найбільший інтервал між прийнятими повідомленнями одного типу. Допустиму паузу обґрунтуйте для цієї операції.",
                 "When the pilot uses ground telemetry to follow a route, a long gap leaves an old position on the map. Measure the longest arrival interval for one message type. Establish an acceptable interval for this operation.")),
    "lost_link": (("Повна втрата C2", "Complete loss of C2"),
                  ("EU 2019/947 · UAS.SPEC.050", "https://eur-lex.europa.eu/eli/reg_impl/2019/947"),
                  ("Зіставте передбачену виробником поведінку, налаштування конкретної БАС і процедуру екіпажу. Вкажіть редакції та етап місії, для якого їх перевірено.",
                   "Compare the documented behaviour, the setting on this aircraft and the crew procedure. Record revisions and the mission phase covered.")),
    "monitor": (("Контроль стану C2 пілотом", "Pilot monitoring of C2"),
                ("EASA · OSO №06 · Criterion #1(b)", ANNEX_E),
                ("Для етапів, де пілот контролює зв’язок, звірте індикацію та процедуру екіпажу. Приклад етапу для доставки — підхід до місця передачі вантажу.",
                 "For phases requiring pilot monitoring, check the indication and crew procedure. A delivery example is the approach to the handover point.")),
    "environment": (("Придатність C2 в умовах операції", "C2 suitability in the operating environment"),
                    ("EASA · OSO №06 · Criterion #1(a)", ANNEX_E),
                    ("Для доставки або огляду зіставте умови маршруту, характеристики зв’язку й використання спектра з керівництвом БАС.",
                     "For a delivery or inspection, compare route conditions, link performance and spectrum use with the aircraft manual.")),
    "availability": (("Наскрізна доступність послуги C2 ≥ 99,3 %", "End-to-end C2 service availability ≥ 99.3%"),
                     ("SESAR · D2.4 Appendix G · PERF.0010", "https://www.sesarju.eu/sites/default/files/documents/reports/U-space%20CONOPS%204th%20edition.pdf#page=985"),
                     ("Приклад із дослідницького документа SESAR. Для його застосування потрібна підстава в матеріалах операції та методика оцінки наскрізної доступності. Частка отриманих пакетів вимірює іншу характеристику.",
                      "Research example from SESAR. Cite an operational basis and an end-to-end service availability assessment method. Received packet fraction measures a different quantity.")),
}


def c2_requirement_inputs(panel, ua, active):
    i = 0 if ua else 1
    records = []
    labels = {k: v[0][i] for k, v in C2_EXAMPLES.items()}
    labels["manual"] = "Власна вимога оператора" if ua else "Operator-defined requirement"
    with panel.expander("Вимоги до C2 для місії" if ua else "C2 requirements for this mission",
                        key="mission_requirements_panel", on_change="rerun") as box:
        state_key = "c2_requirement_choices"
        # Mission files store stable IDs. Older live sessions may hold translated labels.
        aliases = {title: code for code, entry in C2_EXAMPLES.items() for title in entry[0]}
        aliases.update({"Власна вимога оператора": "manual", "Operator-defined requirement": "manual"})
        saved = st.session_state.get(state_key) or []
        defaults = []
        for value in saved:
            code = aliases.get(value, value)
            if code in labels and labels[code] not in defaults:
                defaults.append(labels[code])
        epoch = st.session_state.get("project_epoch", 0)
        chosen = st.multiselect("Які вимоги розглядаєте?" if ua else "Which requirements are you considering?",
                                list(labels.values()), default=defaults,
                                key=f"c2_requirement_picker_{i}_{epoch}",
                                placeholder="Поки невідомо" if ua else "Not yet known")
        by_title = {title: code for code, title in labels.items()}
        selected = [by_title[title] for title in chosen]
        st.session_state[state_key] = selected
        st.caption("Першою оберіть властивість, яка відповідає на головне питання місії. З неї почнеться висновок." if ua else
                   "Select the property that addresses the main mission question first. It will lead the conclusion.")
        for k in selected:
            with st.container(border=True):
                st.write(labels[k])
                if k == "manual":
                    title = st.text_area("Формулювання вимоги оператора" if ua else "Operator requirement wording", key="c2_requirement_text").strip()
                    source = "Введено оператором" if ua else "Entered by operator"
                    url = None
                else:
                    title = labels[k]
                    _, (source, url), info = C2_EXAMPLES[k]
                    st.markdown(f"[{source}]({url})")
                basis = st.text_input("Підстава для цієї місії · документ і пункт" if ua else "Mission basis · document and section",
                                      key="c2_requirement_basis_" + k).strip()
                gap = ("Додайте формулювання вимоги." if ua else "Enter the requirement wording.") if not title else (
                    ("Вкажіть джерело й підставу застосування до цієї місії." if ua else "Cite the source and basis for this mission.") if not basis else
                    ("Звірте наведений документ і докази виконання." if ua else "Review the cited document and supporting evidence."))
                evidence = st.text_input("Матеріал для перевірки · назва, пункт або час події" if ua else
                                         "Supporting material · title, section or event time",
                                         key="c2_requirement_evidence_" + k).strip()
                details = {}
                if k == "lost_link":
                    for field, names in LOST_LINK_FIELDS.items():
                        details[field] = st.text_input(names[i], key="lost_link_" + field).strip()
                scope = st.text_input("Межі доказу · версія або ділянка місії" if ua else "Evidence scope · version or mission segment",
                                      key="c2_requirement_scope_" + k).strip()
                review = st.text_input("Запис перевірки, якщо є · хто, коли, що звірив і результат" if ua else "Review record, if available · who, when, what was checked and result",
                                       key="c2_requirement_review_" + k).strip()
                records.append(dict(review=review, details=details, scope=scope, evidence_reference=evidence, id=k, title=title, source=source, url=url, basis=basis, next_action=gap))
    if active and box.open:
        with st.container(border=True):
            st.subheader("Вимоги до C2 для місії" if ua else "Mission C2 requirements")
            st.write("Оберіть приклади, які стосуються вашої операції, або додайте власну вимогу. Для кожної запишіть, чому вона застосовна." if ua else "Select examples relevant to this operation or add your own requirement. Record why each applies.")
            for k, (titles, (source, url), info) in C2_EXAMPLES.items():
                st.markdown(f"**{titles[i]}** · {info[i]} [{source}]({url})")
            for r in records:
                st.caption((r["title"] or labels[r["id"]]) + " · " + r["next_action"])
    return records


def c2_evidence_plan(ua, panel, active, initial_ground, final_ground, arc, mission):
    grc = final_ground["final"]
    computed = calculate_sail(grc, arc)
    outside = grc is not None and grc > 7
    if any(st.session_state.get(f"group_{key}") for key in ("ground", "air", "tactical", "indication")):
        panel.button("Підсумок SAIL" if ua else "SAIL result", on_click=focus_risk_group, key="show_sail")
    else:
        panel.markdown("**Підсумок SAIL**" if ua else "**SAIL result**")
    chain = f"GRC {grc if grc is not None else '…'} + {arc or 'ARC …'} → SAIL {computed or '…'}"
    empty_result = ("Поза матрицею SORA" if ua else "Outside SORA matrix") if outside else ("Бракує даних" if ua else "Missing inputs")
    panel.metric("Розрахований SAIL" if ua else "Calculated SAIL", f"SAIL {computed}" if computed else empty_result)
    panel.caption(chain)
    origins = {"unknown": ("Походження не уточнено", "Origin unspecified"),
               "training": ("Навчальні припущення", "Training assumptions"),
               "operation": ("Дані операції за заявою оператора", "Operational inputs as reported by the operator")}
    origin_key = panel.selectbox("Походження даних GRC та ARC" if ua else "Origin of GRC and ARC inputs",
                                 list(origins), format_func=lambda k: origins[k][0 if ua else 1], key="sail_data_origin") or "unknown"
    basis_notes = [chain, origins[origin_key][0 if ua else 1]]
    basis_groups = {"result": [chain], "origin": [basis_notes[1]], "ground": [], "air": [], "check": []}

    def add_basis(group, text):
        basis_groups[group].append(text)
        basis_notes.append(text)

    if origin_key == "training":
        add_basis("check", "Для реальної операції замініть навчальні припущення даними її маршруту." if ua else
                           "For an operational assessment replace training assumptions with route-specific data.")
    if initial_ground["ground_area"] == "density" and initial_ground["density_per_km2"] is not None:
        density = initial_ground["density_per_km2"]
        add_basis("ground", (f"Найбільша густота {density:g} осіб/км²" if ua else f"Maximum density {density:g} people/km²")
                           + " · " + (initial_ground["ground_reference"] or ("Додайте джерело густоти." if ua else "Supply the density source.")))
    if initial_ground["ground_area"] == "controlled":
        add_basis("ground", ("Контрольована територія · " if ua else "Controlled ground area · ") +
                           (initial_ground["ground_reference"] or ("Додайте план контролю доступу." if ua else "Supply the access control plan.")))
    if final_ground["mode"] == "none" and grc is not None:
        add_basis("ground", f"iGRC {initial_ground['igrc']} → GRC {grc} · " + ("зниження не заявлено." if ua else "no reduction claimed."))
    elif final_ground["reference"]:
        add_basis("ground", f"GRC {grc or '…'} · {final_ground['reference']}")
    initial_air, residual = mission["iarc"], mission["residual"]
    air_reference = None
    if initial_air["answers"].get("official_map") == "no" and residual["basis"] != "map":
        air_reference = panel.text_input("Джерело даних про повітряний простір" if ua else "Airspace data reference",
                                         key="sail_airspace_reference").strip()
        answers = initial_air["answers"]
        if answers.get("height") == "low" and answers.get("controlled_low") == "yes":
            add_basis("air", "За введеними відповідями ділянка нижче 500 ft AGL у контрольованому просторі." if ua else
                               "Operator answers place the segment below 500 ft AGL in controlled airspace.")
        if initial_air["initial_arc"]:
            add_basis("air", ("За відповідями оператора: " if ua else "From operator answers: ") + initial_air["initial_arc"])
        add_basis("air" if air_reference else "check", air_reference or ("Звірте місце, висоту й тип повітряного простору за чинним аеронавігаційним джерелом та вкажіть його." if ua else
                                            "Check location, altitude and airspace type against current aeronautical information and cite it."))
    elif initial_air["map_reference"]:
        add_basis("air", f"iARC · {initial_air['initial_arc'] or '…'} · {initial_air['map_reference']}")
    if arc:
        add_basis("air", residual["summary"] + (" · " + residual["reference"] if residual["reference"] else ""))
    steps = sail_steps(initial_ground, final_ground, mission, ua)
    for step in steps:
        panel.button(("Відкрити " if ua else "Open ") + step["tab"], key="sail_go_" + step["tab"],
                     on_click=open_sail_step, args=(step["group"], step["tab"]))
    modes = {"auto": "Використати розрахунок" if ua else "Use calculated result",
             "manual": "Власне значення" if ua else "Enter my own value"}
    if "sail_input_mode" not in st.session_state:
        st.session_state.sail_input_mode = "manual" if st.session_state.get("operation_sail") else "auto"
    mode = panel.selectbox("Який SAIL використати для C2?" if ua else "Which SAIL should be used for C2?",
                           list(modes), format_func=modes.get, key="sail_input_mode")
    operator_sail = None
    if mode == "manual":
        operator_sail = panel.selectbox("SAIL оператора" if ua else "Operator SAIL", list(OSO06_ROBUSTNESS),
                                        index=None, key="operation_sail",
                                        placeholder="Оберіть рівень I–VI" if ua else "Choose a level from I to VI") or None
    sail = None if outside else operator_sail if mode == "manual" else computed
    override_reason = None
    if sail and operator_sail and computed and operator_sail != computed:
        panel.warning((f"Розраховано SAIL {computed}. Для C2 обрано SAIL {operator_sail}." if ua else
                       f"Calculated SAIL {computed}. Selected for C2: SAIL {operator_sail}."))
        override_reason = panel.text_input("Підстава розбіжності · документ і пункт" if ua else "Reason for discrepancy · document and section",
                                           key="sail_override_reason").strip()
    origin = "outside_sora" if outside else ("operator" if mode == "manual" else "calculated") if sail else "unknown"
    if mode == "manual" and operator_sail is None and not outside:
        panel.caption("Оберіть рівень для оцінки C2." if ua else "Choose the level to use for C2.")
    robustness = OSO06_ROBUSTNESS.get(sail)
    indication_open = st.session_state.get("group_indication", False)
    if active and not indication_open:
        st.subheader("SAIL та вимоги до C2" if ua else "SAIL and C2 requirements")
        with st.container(border=True):
            for note in basis_notes:
                st.write(note)
        st.write("Маєте оцінку SORA/eSORA? Оберіть «Власне значення» та вкажіть її номер. Для розрахунку тут заповніть iGRC → кінцевий GRC і iARC → залишковий ARC."
                 if ua else "Already have a SORA/eSORA assessment? Select your own SAIL and cite it. Otherwise complete iGRC → final GRC and iARC → residual ARC.")
        if steps:
            with st.container(border=True):
                st.markdown("**Що завершити для розрахунку SAIL**" if ua else "**Next steps for calculated SAIL**")
                for index, step in enumerate(steps, 1):
                    st.write(f"{index}. {step['text']}")
                st.caption("Опис індикації та журнал використовуються для перевірки C2 після вибору рівня. Вони не задають GRC або ARC." if ua else "The indication description and recording support the C2 review. They do not determine GRC or ARC.")
        st.caption(f"iGRC → кінцевий GRC · iARC → залишковий ARC. Тактичні заходи описують окремо [на кроці 6]({sora_step_url(6)})."
                   if ua else f"iGRC → final GRC · iARC → residual ARC. Tactical mitigations are documented separately [at step 6]({sora_step_url(6)}).")
        if outside:
            st.warning("Кінцевий GRC понад 7 виходить за межі матриці SORA." if ua else
                       "Final GRC exceeds 7 and is outside the SORA matrix.")
        elif computed is None:
            missing = [name for name, value in (("GRC", grc), ("ARC", arc)) if value is None]
            st.write(("Для розрахунку бракує: " if ua else "Missing for calculation: ") + ", ".join(missing))
        if operator_sail and not outside:
            st.write(("Оператор вказав для оцінки C2: SAIL " if ua else "Operator selection for C2: SAIL ") + operator_sail)
        if robustness is None and not outside:
            st.info("SAIL ще не визначено. Можна перевірити журнал зараз і повернутися з результатом SORA/eSORA."
                    if ua else "SAIL is unknown. You can check the recording now and return with your SORA/eSORA result.")
        elif robustness:
            show_sail_guidance(sail, ua)
        with st.expander("Як визначають SAIL?" if ua else "How is SAIL determined?"):
            st.write("SAIL (Specific Assurance and Integrity Level) — рівень впевненості в тому, що операція залишатиметься під контролем. "
                     f"[На кроці 7 SORA]({sora_step_url(7)}) його визначають за кінцевим класом наземного ризику (GRC) та залишковим класом повітряного ризику (ARC). "
                     "Застосунок оновлює розрахунок зі зміною цих класів."
                     if ua else "SAIL (Specific Assurance and Integrity Level) expresses confidence that the operation will remain under control. "
                     f"[SORA step 7]({sora_step_url(7)}) uses final GRC and residual ARC. The app updates the calculated result when these classes change.")
            st.caption("Таблиця описує метод EASA для specific category. Застосовність до конкретної операції й країни потребує окремої перевірки."
                       if ua else "The table describes EASA’s specific-category method. Check applicability to the operation and country separately.")
            st.markdown(f"[EASA · SORA 2.5 · Table 14]({SORA_TABLE_14}) · "
                        f"[EASA · Annex E]({ANNEX_E}) · "
                        "[EASA · IAM Hub / eSORA](https://www.easa.europa.eu/en/downloads/144393/en#page=22)")
    requirements = c2_requirement_inputs(panel, ua, active)
    with panel.expander("Посилання на матеріали місії" if ua else "Mission evidence references", key="references_panel"):
        assessment = st.text_input("Номер або посилання на оцінку SORA/eSORA" if ua else "SORA/eSORA assessment reference",
                                   key="sora_reference")
    with panel.expander("Як пілот помітить погіршення зв’язку?" if ua else "How will the pilot notice link degradation?",
                        key="group_indication", on_change=focus_risk_group, args=("indication",)):
        labels = {"manual": ("Опис в інструкції", "Manual description"),
                  "limit": ("Документована часова вимога", "Documented time requirement"),
                  "observation": ("Запис події та пульта", "Event and controller recording")}
        if "alert_evidence_types" not in st.session_state:
            state = st.session_state
            legacy = []
            if state.get("manual_reference") or state.get("pilot_indication"):
                legacy.append("manual")
            if state.get("alert_limit_ms") is not None or state.get("alert_limit_source"):
                legacy.append("limit")
            if any(k.startswith("recording_") and k.endswith(("_pilot_observation", "_alert_ms"))
                   and state[k] not in (None, "") for k in state):
                legacy.append("observation")
            state["alert_evidence_types"] = legacy
        evidence_types = st.multiselect("Які відомості про попередження у вас є?" if ua else "What alert evidence do you have?",
                                        list(labels), key="alert_evidence_types",
                                        format_func=lambda code: labels[code][0 if ua else 1],
                                        placeholder="Поки невідомо" if ua else "Unknown for now",
                                        help="Оберіть усі наявні джерела. Порожній вибір означає «Поки невідомо»."
                                        if ua else "Choose all available sources. An empty selection means unknown.")
        if "observation" in evidence_types:
            st.caption("Додайте посилання на запис і вимірювання у блоці «Журнал зв’язку»."
                       if ua else "Enter the recording reference and observation in the link recording section.")
        topics = {}
        if robustness == "Low":
            topics["signal_alert"] = ("Індикатор рівня прийнятого сигналу C2 і попередження про слабкий сигнал", "C2 signal strength and low-signal alert")
        if sail == "III":
            topics["designer_statement"] = ("Заява розробника за MoC OSO №06", "Designer statement against the OSO #06 MoC")
        elif robustness == "Medium":
            topics["dvr"] = ("Звіт EASA про перевірку конструкції (DVR)", "EASA design verification report (DVR)")
        elif robustness == "High":
            topics["tc"] = ("Сертифікат типу EASA або обмежений сертифікат типу", "EASA type or restricted type certificate")
        selected_topic = None
        if topics:
            selected_topic = st.selectbox("Що звірити за OSO №06 для цього SAIL?" if ua else "What should be reviewed for this SAIL under OSO #06?",
                                          list(topics), index=None, format_func=lambda code: topics[code][0 if ua else 1],
                                          key=f"oso06_review_{sail}",
                                          placeholder="Оберіть підказку" if ua else "Choose guidance")
            st.caption(f"[EASA · SORA 2.5 · Annex E · OSO №06]({ANNEX_E})")
            if selected_topic == "signal_alert":
                st.info("Приклад EASA для Low. Звірте в інструкції, який індикатор бачить пілот і що викликає попередження."
                        if ua else "EASA example for Low. Check the manual for the displayed indicator and alert trigger.")
            elif selected_topic:
                st.info("Звірте охоплену комплектацію та обмеження в документі. Вибір підказки лише позначає предмет перевірки."
                        if ua else "Check the configuration and limitations in the document. Choosing guidance only identifies what to review.")
        st.caption("Для перевірки своєчасності запишіть час контрольної події та появи попередження на пульті на спільній часовій шкалі. Зазначте пропущені попередження й джерело граничного часу."
                   if ua else "Record the test event and controller alert on a common clock. Document missed alerts and the source of the time limit.")
        if sail == "III":
            st.markdown("[EASA · SAIL III MoC OSO №06 · C2 Link](https://www.easa.europa.eu/en/downloads/140814/en)")
        aircraft = mission["equipment"]["aircraft"]
        controller = mission["equipment"]["ground_station"]
        scope = f"{aircraft}_{controller}_{mission['equipment']['radio']}"
        reference = INDICATIONS.get(aircraft) if mission["equipment_preset_source"] else None
        indication_origin = "manual"
        with st.container(border=bool(evidence_types), key="fields_indication") if evidence_types else st.container():
            if "manual" in evidence_types and reference:
                mode_key = f"indication_mode_{scope}"
                indication_origin = st.selectbox("Джерело опису" if ua else "Description source",
                                      ("manufacturer", "manual"), key=mode_key,
                                      index=None if mode_key in st.session_state else 1 if st.session_state.get(f"indication_reference_{scope}") else 0,
                                      format_func=lambda v: (("За інструкцією виробника" if ua else "Manufacturer manual") if v == "manufacturer" else ("Ввести вручну" if ua else "Enter manually")))
            auto = indication_origin == "manufacturer"
            manual = ""
            if auto:
                manual = reference[0] + " · " + reference[1]
                st.markdown(f"[{reference[0]}]({reference[1]})")
            elif "manual" in evidence_types:
                manual = st.text_input("Інструкція розробника · версія і сторінка про індикацію C2" if ua else
                                       "Designer manual · version and page describing the C2 indication", key=f"indication_reference_{scope}",
                                       help="Шукайте розділ про екран пульта або попередження зв’язку для вашої комплектації."
                                       if ua else "Look for the controller display or link warning section for your configuration.")
            indication = ""
            if auto:
                indication = reference[2 if ua else 3]
                st.write(indication)
            elif evidence_types:
                indication = st.text_input("Що саме пілот побачить або почує при цій події?" if ua else
                                           "What will the pilot see or hear for this event?", key=f"indication_text_{scope}")
            limit_ms, limit_source = None, ""
            if "limit" in evidence_types:
                limit_ms = st.number_input("Граничний час від події до індикації, мс" if ua else "Event-to-alert time limit, ms",
                                           min_value=0.0, value=None, key="alert_limit_ms",
                                           help="Вкажіть межу для описаного попередження. Якщо її ще не обґрунтували, залиште порожнім."
                                           if ua else "Enter the limit for the alert described above. Leave blank if unknown.")
                limit_source = st.text_input("Обґрунтування межі · документ і пункт" if ua else "Time limit basis · document and section",
                                             key="alert_limit_source")
        procedure = st.text_input("Процедура оператора · документ і пункт про контроль C2 та реакцію пілота" if ua else
                                  "Operator procedure · document and section covering C2 monitoring and pilot response",
                                  key="monitoring_procedure", help="Вкажіть, де екіпажу описано, що контролювати та як діяти при попередженні."
                                  if ua else "Identify where the crew is told what to monitor and how to respond to a warning.")
    if active and indication_open:
        st.header("Як пілот помітить погіршення зв’язку?" if ua else "How will the pilot notice link degradation?")
        if reference:
            st.info(reference[2 if ua else 3])
            st.markdown(f"[{reference[0]}]({reference[1]})")
        st.write("Для власної комплектації виберіть ручний ввід і вкажіть точну версію інструкції та вигляд попередження. Процедура оператора — посилання на власне керівництво екіпажу, наприклад «Керівництво з експлуатації, §4.2, контроль зв’язку при заході». Якщо процедури ще немає, залиште поле порожнім." if ua else "For a custom configuration choose manual entry and cite the exact manual revision and alert indication. For the operator procedure cite your crew manual, e.g. Operations Manual §4.2, link monitoring on approach. Leave blank if unavailable.")
        st.write("Для числової оцінки з’ясуйте, що вимірює приймач на борту або на землі. Потужність прийнятого сигналу може бути вказана в dBm (дБм відносно 1 мВт). RSSI також може мати власну шкалу виробника. Якщо на пульті лише смуги, запишіть їхню кількість, назву індикатора й умову попередження з інструкції. Для переведення у dBm потрібна документована відповідність."
                 if ua else "Identify what the airborne or ground receiver measures. Received power may be reported in dBm relative to 1 mW. RSSI may also use a device-specific scale. For display bars, record the label, number of bars and documented alert trigger. Converting to dBm requires a documented mapping.")
        st.caption("[MAVLink · RADIO_STATUS · rssi / remrssi](https://mavlink.io/en/messages/common.html#RADIO_STATUS)")
        st.write("**Інструкція БАС.** Знайдіть опис індикації саме для вашого пульта й версії ПЗ. Внесіть назву документа, версію, сторінку, умову появи сигналу і що саме побачить або почує пілот."
                 if ua else "**Aircraft manual.** Find the indication for your controller and software version. Enter the document, revision, page, trigger and what the pilot sees or hears.")
        st.markdown(f"[EASA · OSO №06 · Integrity · Criterion #2(b), comment 2]({ANNEX_E})")
        st.write("**Процедура екіпажу.** Вкажіть пункт, за яким пілот стежить за зв’язком і діє при попередженні. Перевірте, чи ця процедура придатна на всіх відповідних етапах місії."
                 if ua else "**Crew procedure.** Identify the section covering link monitoring and the pilot’s response. Check that it applies throughout the relevant mission phases.")
        st.markdown(f"[EASA · OSO №06 · Integrity · Criterion #1(b), comment 3]({ANNEX_E})")
        st.write("**Як перевірити своєчасність.** Як інженерний тест, зіставте час контрольної події з часом появи попередження на записі екрана. Використайте спільну часову шкалу. Зафіксуйте найбільший виміряний час, пропущені попередження та джерело обраної межі. P95 пакетного журналу описує доставку повідомлень до приймача."
                 if ua else "**How to test timeliness.** As an engineering check, compare the event timestamp with the alert on a screen recording using a common clock. Record the longest observed delay, missed alerts and the basis for the limit. Packet P95 describes message delivery to the receiver.")
        if sail:
            show_sail_guidance(sail, ua)
        else:
            st.info("Опис індикації можна заповнити зараз. Пояснення щодо доказів з’явиться після визначення SAIL." if ua else
                    "You can describe the indication now. Level-specific evidence guidance appears once SAIL is known.")
    return {"sail": sail, "input_mode": mode, "calculated_sail": computed, "operator_sail": operator_sail, "override_reason": override_reason, "sail_basis": origin, "oso06_required_robustness": robustness, "source": SORA_TABLE_14,
            "sail_data_origin": origin_key, "basis_notes": basis_notes, "basis_groups": basis_groups, "airspace_reference": air_reference, "mission_requirements": requirements, "calculation_steps": steps, "rules_version": SORA_RULE_VERSION, "assessment_reference": assessment.strip() or None,
            "manual_reference": manual.strip() or None, "pilot_indication": indication.strip() or None,
            "alert_evidence_types": evidence_types, "alert_limit_ms": limit_ms, "alert_limit_source": limit_source.strip() or None,
            "indication_origin": indication_origin if manual or indication else None, "procedure_reference": procedure.strip() or None, "monitoring_source": ANNEX_E,
            "review_topic": topics[selected_topic][0 if ua else 1] if selected_topic else None,
            "jurisdiction_applicability": "not_assessed",
            "compliance": "not_assessed"}


def link_requirement_evidence(mission, recording, ua):
    """Build the same evidence notes for the active form, JSON and PDF."""
    def tr(uk, en):
        return uk if ua else en

    plan = mission["sora"]
    for item in plan["mission_requirements"]:
        key = item["id"]
        evidence = []
        gaps = []
        def cite(label, value):
            if value:
                evidence.append(label + " · " + value)

        cite(tr("Джерело вказав оператор", "Source cited by operator"), item["evidence_reference"])
        cite(tr("Охоплення за даними оператора", "Scope stated by operator"), item.get("scope"))
        cite(tr("Запис перевірки зі слів оператора", "Review record supplied by operator"), item.get("review"))
        if item["evidence_reference"] and not item.get("scope"):
            gaps.append(tr("Уточніть версію обладнання або ділянку місії, яку охоплює матеріал.", "Identify the equipment version or mission segment covered."))
        if not item["title"] or not item["basis"]:
            gaps.append(item["next_action"])
        if key == "monitor":
            cite(tr("Інструкція", "Manual"), plan["manual_reference"])
            cite(tr("Опис індикації", "Indication description"), plan["pilot_indication"])
            cite(tr("Процедура екіпажу", "Crew procedure"), plan["procedure_reference"])
            cite(tr("Посилання на спостереження", "Observation reference"), recording.get("pilot_observation_reference"))
            if not (plan["manual_reference"] and plan["pilot_indication"]):
                gaps.append(tr("Вкажіть сторінку інструкції та опишіть індикацію C2.", "Cite the manual page and describe the C2 indication."))
            if not plan["procedure_reference"]:
                gaps.append(tr("Додайте пункт процедури про контроль зв’язку й реакцію екіпажу.", "Cite the crew procedure for monitoring and response."))
            finding = tr("Наведені документи можна звірити з етапами місії. Час появи індикації потребує окремого спостереження.", "Review the cited material against the mission phases. Alert timing requires a separate observation.")
        elif key == "environment":
            cite(tr("Заплановані умови", "Planned conditions"), mission["conditions"])
            cite(tr("Умови запису", "Recording conditions"), recording.get("conditions"))
            finding = tr("Опис маршруту визначає умови для порівняння з експлуатаційними обмеженнями БАС.", "The route description identifies conditions to compare with the aircraft operating limits.")
            if not item["evidence_reference"]:
                gaps.append(tr("Вкажіть розділ керівництва з умовами роботи C2, характеристиками та спектром для цієї комплектації.", "Cite the manual section covering C2 operating conditions, performance and spectrum for this configuration."))
        elif key == "lost_link":
            finding = tr("Зіставлення документів і налаштувань щодо повної втрати зв’язку.", "Comparison of lost-link documentation and configuration.")
            for field, names in LOST_LINK_FIELDS.items():
                value = item.get("details", {}).get(field)
                label = names[0 if ua else 1]
                if value:
                    cite(tr("Вказав оператор", "Operator entry") + " · " + label, value)
                else:
                    gaps.append(tr("Додайте матеріал", "Supply evidence") + " · " + label)
        elif key == "availability":
            if not item["basis"]:
                gaps.append(tr("Знайдіть у матеріалах операції потрібну доступність і метод її визначення або уточніть їх з відповідальним за оцінку. Частка пакетів з CSV цього питання не закриває.", "Identify the availability target and assessment method in the operational basis or clarify them with the assessment owner. CSV packet fraction cannot establish service availability."))
            finding = tr("Для оцінки потрібне вимірювання наскрізної доступності за визначеною методикою.", "Assessment requires end-to-end service availability measured using a defined method.")
            if not item["evidence_reference"]:
                gaps.append(tr("Додайте протокол із кінцевими точками, періодом оцінки й ознакою доступності послуги.", "Cite a protocol defining endpoints, assessment period and service availability criterion."))
        else:
            finding = tr("Предмет перевірки визначає формулювання оператора.", "The operator’s wording defines what is to be checked.")
            if not item["evidence_reference"]:
                gaps.append(tr("Вкажіть документ або запис і місце, де можна перевірити цю вимогу.", "Identify a document or recording and where it addresses this requirement."))
        if recording and key in ("monitor", "availability", "environment"):
            kind = tr("стани радіолінії", "radio states") if recording["log_type"] == "radio_status" else tr("повідомлення телеметрії", "telemetry messages")
            if recording["data_origin"] == "synthetic":
                kind += tr(" · синтетичний тест", " · synthetic test")
            cite(kind, recording["dataset_name"])
        if not gaps:
            gaps.append(tr("Звірте зміст і охоплення наведених матеріалів з вимогою та умовами операції.", "Review the content and coverage of the cited material against the requirement and operation."))
        item.update(evidence=evidence, finding=finding, actions=gaps)


def show_requirement_evidence(plan, ua):
    for item in plan["mission_requirements"]:
        with st.container(border=True):
            st.write(item["title"] or ("Власна вимога" if ua else "Operator requirement"))
            for note in item["evidence"]:
                st.text(note)
            if not item["evidence"]:
                st.caption("Матеріали ще не вказано." if ua else "No material cited yet.")
            st.write(item["finding"])
            for action in item["actions"]:
                st.write("→ " + action)


def show_evidence_gaps(context, ua):
    plan = context["mission"]["sora"]
    mission, recording = context["mission"], context["recording"]
    if mission.get("iarc"):
        st.subheader("Повітряний ризик операції" if ua else "Operation air risk")
        for step in ("iarc", "residual", "tactical"):
            if step in mission:
                st.write(mission[step]["summary"])
                if mission[step].get("reference"):
                    st.text(mission[step]["reference"])
    st.subheader("Докази C2 для цієї місії" if ua else "C2 evidence for this mission")
    show_requirement_evidence(plan, ua)
    if mission.get("c2_question"):
        st.write(("Питання оператора про C2" if ua else "Operator C2 question") + " · " + mission["c2_question"])
    scope = [mission["objective"], mission["equipment"]["aircraft"], mission["operation_country"]]
    if mission["one_way_route_km"] is not None:
        km = mission["one_way_route_km"]
        scope.append(f"{km:g} км в один бік" if ua else f"{km:g} km one way")
    if any(scope):
        st.text(" · ".join(part for part in scope if part))
    if plan["sail"]:
        st.caption(f"SAIL {plan['sail']} · OSO №06 · {plan['oso06_required_robustness']}")
        if plan["oso06_required_robustness"] == "NR":
            st.caption("Для SAIL I картка слугує добровільній технічній перевірці." if ua else
                       "For SAIL I this card supports a voluntary technical review.")
    manual = plan["manual_reference"]
    indication = plan["pilot_indication"]
    procedure = plan["procedure_reference"]
    observed = recording["pilot_observation_reference"]
    st.markdown("**Розробник БАС · індикація на пульті (критерій 2)**" if ua else
                "**UAS designer · indication on the controller (criterion 2)**")
    if manual:
        st.text(("Джерело: " if ua else "Reference: ") + manual)
    else:
        st.write("Знайдіть у керівництві сторінку з описом індикації C2. Якщо опису бракує, запросіть його в розробника."
                 if ua else "Find the C2 display description in the manual. If it is missing, request it from the designer.")
    if indication:
        st.text(("За введеними даними: " if ua else "As entered: ") + indication)
    else:
        st.write("Уточніть, що саме бачить або чує пілот при погіршенні зв’язку." if ua else
                 "Identify what the pilot sees or hears when the link degrades.")
    st.markdown("**Оператор · процедура екіпажу (критерій 1)**" if ua else "**Operator · crew procedure (criterion 1)**")
    if procedure:
        st.text(("Процедура для звірки: " if ua else "Procedure to review: ") + procedure)
    else:
        st.write("Вкажіть пункт процедури, де описано контроль індикації та дії пілота при попередженні."
                 if ua else "Identify the procedure section covering monitoring the indication and responding to a warning.")
    st.markdown("**Спостереження під час випробування**" if ua else "**Test observations**")
    st.text(recording["dataset_name"])
    if context["equipment_comparison"]["status"] == "changed_after_recording":
        st.caption("Запис охоплює попередню комплектацію." if ua else "This recording covers the previous configuration.")
    else:
        st.caption("Для оцінки прийнято комплектацію з картки місії." if ua else
               "This assessment assumes the configuration specified in the mission card.")
    if recording["data_origin"] == "synthetic":
        st.write("Синтетичні дані для перевірки застосунку." if ua else "Synthetic data for testing the application.")
    elif recording["log_type"] == "radio_status":
        st.write("CSV містить стани борту й землі. Для перевірки індикації на пульті потрібне окреме спостереження."
                 if ua else "The CSV contains air and ground radio states. A separate observation is needed to review the display.")
    else:
        st.write("CSV містить час і номери повідомлень телеметрії. Індикацію на пульті звіряють окремо."
                 if ua else "The CSV contains telemetry timestamps and sequence numbers. Review the controller indication separately.")
    if observed:
        st.text(("Для звірки з журналом: " if ua else "To cross-check with the log: ") + observed)
    else:
        st.write("Для перевірки показів пульта вкажіть протокол або запис екрана з часом події цього сеансу."
                 if ua else "To review the display, reference a test record or screen recording with the event time from this session.")
    st.markdown("**Умови застосування результату**" if ua else "**Conditions for applying the result**")
    if not plan["sail"]:
        st.write("• Визначте SAIL у SORA/eSORA, щоб обрати рівень OSO №06." if ua else
                 "• Obtain SAIL from SORA/eSORA to identify the OSO #06 robustness level.")
    elif not plan["assessment_reference"]:
        st.write("• Вкажіть оцінку операції, з якої взято SAIL." if ua else "• Reference the assessment that established SAIL.")
    if recording["conditions"]:
        st.text(("Умови запису для порівняння: " if ua else "Recording conditions to compare: ") + recording["conditions"])
    else:
        st.write("Вкажіть у картці запису, яку ділянку охопило випробування і за яких умов." if ua else
                 "In the recording details, identify the segment tested and the test conditions.")
    st.caption(("Посилання й спостереження вніс оператор. Звірте зміст документів та умови випробування з описом місії. "
                if ua else "References and observations are operator entries. Review the documents and compare test conditions with the mission description. ")
               + f"[EASA · Annex E · OSO №06]({ANNEX_E})")


def recording_context(mission, dataset_name, dataset_hash, ua, panel):
    prefix = f"recording_{dataset_hash}"
    with panel.expander("Умови запису та спостереження пілота" if ua else "Recording conditions and pilot observations", key="recording_conditions_panel"):
        with st.container(border=True, key="fields_recording_conditions"):
            conditions = st.text_input("Де й за яких умов зроблено запис?" if ua else
                                       "Where and under what conditions was it recorded?", key=f"{prefix}_conditions")
            note = st.text_input("Джерело відомостей або примітка про невизначеність" if ua else
                                 "Recording reference or note on uncertainty", key=f"{prefix}_note")
        observation, elapsed_ms = "", None
        if "observation" in mission["sora"]["alert_evidence_types"]:
            observation = st.text_input("Індикація на пульті · протокол або запис екрана і час події" if ua else
                                        "Controller indication · test record or screen recording and event time",
                                        key=f"{prefix}_pilot_observation",
                                        help="Якщо покази пульта не фіксували, залиште поле порожнім."
                                        if ua else "Leave blank if the controller display was not recorded.")
            elapsed_ms = st.number_input("Виміряний час від події до індикації на пульті, мс" if ua else "Observed event-to-alert time, ms",
                                         min_value=0.0, value=None, key=f"{prefix}_alert_ms",
                                         help="Для однієї події відніміть час події від часу появи попередження на спільній шкалі. Вище вкажіть запис і позначку події. Якщо вимірювання відсутнє, залиште порожнім."
                                         if ua else "For one event, subtract its time from the alert time on the same clock. Identify the event in the reference above. Leave blank if unknown.")
    return {
        "mission": mission,
        "recording": {"dataset_hash": dataset_hash, "dataset_name": dataset_name, "equipment": mission["equipment"].copy(),
                      "alert_elapsed_ms": elapsed_ms, "pilot_observation_reference": observation.strip() or None, "conditions": conditions.strip() or None,
                      "source_or_note": note.strip() or None},
        "equipment_comparison": {"status": "assumed_same_as_planned"}, "conditions_comparison": "not_assessed",
    }
