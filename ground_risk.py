"""EASA SORA 2.5, S.4.2.3. Single-multirotor screening."""

import streamlit as st
from config import SORA_TABLE_14, sora_step_url

ANNEX_B = ("https://www.easa.europa.eu/en/document-library/easy-access-rules/online-publications/"
           "easy-access-rules-unmanned-aircraft-systems?erules-id=ERULES-1963177438-24083")

LIMITS = ((1, 25), (3, 35), (8, 75), (20, 120), (40, 200))
MATRIX = (
    (1, 1, 2, 3, 3),  # Controlled ground area
    (2, 3, 4, 5, 6),
    (3, 4, 5, 6, 7),
    (4, 5, 6, 7, 8),
    (5, 6, 7, 8, 9),
    (6, 7, 8, 9, 10),
    (7, 8, None, None, None),
)
DENSITY_LIMITS = (5, 50, 500, 5000, 50000)


def evaluate(dimension, speed, area, density):
    if dimension is None or speed is None or area is None:
        return "missing", None, None, None
    column = next((i for i, (d, v) in enumerate(LIMITS) if dimension <= d and speed <= v), None)
    if column is None:
        return "outside_table", None, None, None
    row = 0
    if area == "density":
        if density is None:
            return "missing", None, None, None
        if density == 50000:
            return "boundary", None, None, None
        row = next((i for i, limit in enumerate(DENSITY_LIMITS, 1) if density < limit), 6)
    value = MATRIX[row][column]
    return ("assessed" if value is not None else "outside_sora"), value, row, column


# Catalogue masses are for the configurations named below. Mini has only a published upper bound.
AIRCRAFT_SPECS = {
    "DJI FlyCart 100": dict(mass=None, upper=None, speed=20.0, dimension=3.904,
                            note=("Введіть фактичну злітну масу з батареями, підвісом і вантажем. DJI наводить масу базової системи без батарей. Габарит 3,904 м виміряно між кінцями лопатей.",
                                  "Enter take-off mass including batteries, lifting equipment and cargo. DJI lists base system weights without batteries. The 3.904 m span is tip to tip."),
                            source="https://www.dji.com/flycart-100/specs"),
    **{model: dict(mass=3770.0, upper=None, speed=23.0, dimension=1.0744,
                   note=("З двома батареями, 3770 ± 10 г. Габарит розраховано за діагоналлю між осями 0,668 м і діаметром [штатного пропелера 1671](https://store.dji.com/product/1671-propeller) 16 дюймів.",
                         "With two batteries, 3770 ± 10 g. Span calculated from the 0.668 m diagonal wheelbase and 16-inch [stock 1671 propeller](https://store.dji.com/product/1671-propeller) diameter."),
                   source="https://enterprise.dji.com/matrice-30/specs")
       for model in ("DJI Matrice 30", "DJI Matrice 30T")},
    "DJI FlyCart 30": dict(mass=65000.0, upper=None, speed=20.0, dimension=3.575,
                          note=("Два DB2000, без вантажу. Габарит за діаметром ротора та діагоналлю між осями (1,375 + 2,2 м).",
                                "Two DB2000 batteries, no cargo. Span from rotor diameter and diagonal wheelbase (1.375 + 2.2 m)."),
                          source="https://www.dji.com/flycart-30/specs"),
    "DJI Mavic 3E": dict(mass=915.0, upper=None, speed=21.0, dimension=None,
                         note=("Стандартна версія з пропелерами, без аксесуарів. Вкажіть габарит між кінцями лопатей.",
                               "Standard version with propellers, no accessories. Enter the blade-tip span."),
                         source="https://enterprise.dji.com/mavic-3-enterprise/specs"),
    "DJI Mini 4 Pro": dict(mass=None, upper=249.0, speed=16.0, dimension=None,
                           note=("Стандартний акумулятор, пропелери та microSD. Для Battery Plus або додаткового обладнання введіть фактичну масу.",
                                 "Standard battery, propellers and microSD. Enter the actual mass for Battery Plus or additional equipment."),
                           source="https://www.dji.com/mini-4-pro/specs"),
}


def ground_risk_block(panel, active, ua, aircraft):
    def tr(uk, en):
        return uk if ua else en

    # Bind aircraft characteristics to the selected model so they cannot carry over to another.
    prefix = f"igrc_{aircraft or 'unspecified'}"
    with panel.container(border=True, key="fields_grc_aircraft"):
        profile = AIRCRAFT_SPECS.get(aircraft)
        legacy = st.session_state.get(prefix + "_scope") is True
        mode = "manual"
        if profile:
            st.markdown(f"**{aircraft}**")
            modes = {"model": tr("Дані моделі", "Model specifications"), "manual": tr("Власні значення", "Custom values")}
            mode_key = prefix + "_spec_mode"
            if mode_key not in st.session_state:
                has_inputs = any(st.session_state.get(prefix + suffix) is not None
                                 for suffix in ("_mass_g", "_dimension", "_speed", "_type"))
                st.session_state[mode_key] = "manual" if has_inputs else "model"
            mode = st.selectbox(tr("Характеристики БАС", "Aircraft specifications"), modes,
                                format_func=modes.get, key=mode_key)
        elif aircraft:
            st.markdown(f"**{aircraft}**")
        auto = mode == "model"
        types = {"single_multirotor": tr("Один мультикоптер", "Single multirotor"),
                 "other": tr("Інший випадок", "Other operation")}
        if auto:
            aircraft_type = "single_multirotor"
            st.write(tr("Тип БАС · один мультикоптер", "Aircraft type · single multirotor"))
        else:
            aircraft_type = st.selectbox(tr("Тип БАС", "Aircraft type"), types, format_func=types.get,
                                         index=0 if profile or legacy else None, key=prefix + "_type")
        def number(suffix, label, default, unit, help_text):
            if auto and default is not None:
                st.write(f"{label} · {default:g} {unit}")
                return default
            key = prefix + suffix
            return st.number_input(f"{label}, {unit}", min_value=0.000001,
                                   value=None if key in st.session_state else default,
                                   format="%g", key=key, help=help_text)
        upper = profile["upper"] if auto else None
        if upper is not None:
            mass = None
            st.write(tr("Маса стандартної комплектації", "Standard configuration mass") + f" · < {upper:g} g")
        else:
            mass = number("_mass_g", tr("Злітна маса", "Take-off mass"), profile["mass"] if profile else None,
                          tr("г", "g"), tr("Врахуйте батарею, вантаж і встановлене обладнання.",
                                           "Include battery, payload and installed equipment."))
        dimension = number("_dimension", tr("Максимальний характерний габарит", "Maximum characteristic dimension"),
                           profile["dimension"] if profile else None, tr("м", "m"),
                           tr("Вкажіть максимальну відстань між кінцями лопатей.", "Enter the maximum blade-tip span."))
        speed = number("_speed", tr("Максимальна швидкість", "Maximum speed"), profile["speed"] if profile else None,
                       tr("м/с", "m/s"), tr("Використайте дані розробника для вашої конфігурації.",
                                            "Use the designer specification for your configuration."))
        if profile:
            st.caption(profile["note"][0 if ua else 1] + f" [DJI]({profile['source']})")
        if auto and dimension is not None and profile["dimension"] is not None:
            source = profile["source"]
        else:
            source = st.text_input(tr("Джерело характеристик БАС", "Aircraft specification reference"), key=prefix + "_source")
        preset_mass = auto and (profile["mass"] is not None or upper is not None)
        mass_basis = ("manufacturer" if preset_mass else "operator") if mass is not None or upper is not None else (
            "legacy_above_250" if legacy else None)
        light = (upper is not None or (mass is not None and mass <= 250)) and speed is not None and speed <= 25
    with panel.container(border=True, key="fields_ground_area"):
        assembly = None
        if light:
            options = {"no": tr("Ні", "No"), "yes": tr("Так", "Yes")}
            assembly = st.selectbox(tr("Чи заплановано політ над скупченням людей?", "Will the aircraft fly over an assembly of people?"),
                                    options, index=None, format_func=options.get, key="igrc_assembly")
        choices = {"controlled": tr("Уся територія контрольована", "Entire ground area controlled"),
                   "density": tr("За найбільшою густотою населення", "By highest population density")}
        area = st.selectbox(tr("Умови на землі в усій зоні ризику", "Ground conditions across the footprint"),
                            choices, index=None, format_func=choices.get, key="igrc_area",
                            placeholder=tr("Поки невідомо", "Not yet known"),
                            help=tr("Врахуйте проєкцію об’єму польоту, об’єму на випадок відхилення та початковий наземний буфер. Контроль означає, що на всій території допускаються тільки залучені особи.",
                                    "Include flight geography, contingency volume and the initial ground buffer. A controlled area admits only involved persons throughout."))
        density = None
        if area == "density":
            density = st.number_input(tr("Найбільша густота, осіб/км²", "Highest density, people/km²"),
                                      min_value=0.0, value=None, key="igrc_density",
                                      help=tr("Як знайти карту й перевести її дані в осіб/км², дивіться в довідці праворуч.",
                                              "See the guide on the right to find a map and convert its values to people/km²."))
        footprint = st.text_input((tr("Карта зони ризику та джерело густоти", "Footprint map and density source") if area == "density" else tr("Схема зони та план контролю доступу", "Footprint map and access control plan") if area == "controlled" else tr("Карта зони ризику", "Footprint map")), key="igrc_ground_source")
    supported = aircraft_type == "single_multirotor" and mass_basis is not None
    status, value, row, col = "scope", None, None, None
    if supported:
        if light and assembly == "no":
            status, value = "light_aircraft", 1
        elif light:
            status = "assembly" if assembly == "yes" else "assembly_unknown"
        else:
            status, value, row, col = evaluate(dimension, speed, area, density)
    if active:
        if area == "density":
            st.info(tr("Накладіть межі зони на сітку населення. Якщо в охоплених клітинках 8, 45 і 120 осіб/км², введіть 120 (навчальний приклад). Вкажіть схему меж, видавця шару, рік, розмір клітинки та посилання. Позначте клітинку з максимумом.", "Overlay the footprint on the population grid. For example, for cells with 8, 45 and 120 people/km² enter 120. Cite the footprint, publisher, year, cell size and layer link. Mark the maximum cell."))
        elif area == "controlled":
            st.info(tr("Приклад: увесь обсяг зони на землі в межах закритого полігона. Додайте схему меж та пункт плану, що визначає контроль входів і доступ залучених осіб.", "Example: the entire footprint lies inside a closed test site. Cite its boundary map and the plan controlling entry and access for involved people."))
        else:
            st.info(tr("Якщо у зону входить загальнодоступна набережна, оберіть оцінку за густотою. Для закритого майданчика перевірте контроль доступу в усьому наземному буфері.", "If the footprint includes a public quay, use population density. For a restricted site, verify access control across the entire ground buffer."))
        st.header(tr("Початковий клас наземного ризику", "Intrinsic ground risk class"))
        st.markdown(tr(
            f"[На кроці 2 SORA]({sora_step_url(2)}) **iGRC (intrinsic Ground Risk Class)** показує початковий ризик для людей на землі, якщо БАС вийде з-під контролю. "
            "Введіть зліва максимальний характерний габарит і максимальну командну повітряну швидкість із документації БАС та вкажіть умови на землі. "
            "Застосунок автоматично визначить iGRC за таблицею «Intrinsic ground risk class (GRC) determination» і покаже результат праворуч.",
            f"[At SORA step 2]({sora_step_url(2)}), **iGRC (intrinsic Ground Risk Class)** describes the initial risk to people on the ground if control of the operation is lost. "
            "Enter the maximum characteristic dimension and maximum commanded airspeed from the aircraft documentation, then specify the ground conditions. "
            "The app automatically looks up the iGRC in the ‘Intrinsic ground risk class (GRC) determination’ table and displays the result here.")
            + f" [EASA · AMC1 Article 11 · S.4.2.3(d)]({SORA_TABLE_14})")
        st.markdown(tr(
            "**Яку територію оцінити?** Врахуйте заплановану зону польоту, зону можливого відхилення й початковий наземний буфер. "
            "Оберіть «Уся територія контрольована», лише якщо забезпечуєте доступ виключно залучених осіб у всіх цих межах. "
            "Якщо контролюєте лише окремі ділянки, вкажіть найбільшу густоту населення в усій зоні ризику.",
            "**Which area counts?** Include the flight geography, contingency volume and initial ground risk buffer. "
            "Select ‘Entire ground area controlled’ only if you ensure that only involved people can be present throughout this footprint. "
            "If you control only parts of it, enter the highest population density across the whole footprint.")
            + f" [EASA · AMC1 Article 11 · S.4.2.4 · Controlled ground area]({SORA_TABLE_14})")
        with st.expander(tr("Де знайти дані про густоту населення?", "Where can I find population density data?")):
            st.markdown(tr(
                "**1. Знайдіть карту для країни польоту.** На сайті її авіаційного органу відкрийте інструкцію з оцінки наземного ризику. "
                "Якщо карту не вказано, пошукайте сітку населення на сайті національної служби статистики або державному геопорталі. "
                "Уточніть в авіаційного органу, чи приймає він цей шар для вашої операції.",
                "**1. Find a map for the country of operation.** Check its aviation authority’s ground risk guidance. "
                "If it names no map, look for a population grid from the national statistics office or government geoportal. "
                "Confirm that the aviation authority accepts the layer for your operation."))
            st.markdown(tr(
                "**2. Перевірте шар.** Звірте рік, розмір клітинки й одиниці в легенді. Для оцінки за методикою EASA "
                "порівняйте розмір клітинки з рекомендацією для максимальної висоти операційного об’єму в таблиці 4.",
                "**2. Check the layer.** Read the data year, grid size and units in the legend. When applying the EASA method, "
                "compare the grid size with the recommendation for the maximum operational volume height in Table 4.")
                + f" [EASA · S.4.2.4 · Table 4]({SORA_TABLE_14})")
            st.markdown(tr(
                "**3. Візьміть найбільшу густоту в межах усієї зони ризику.** Якщо карта показує мешканців у клітинці, поділіть "
                "їх кількість на площу клітинки в км². Наприклад, 12 людей у клітинці 100 × 100 м — це 12 / 0,01 = 1 200 осіб/км². "
                "Якщо для частини зони дані відсутні й максимум невідомий, залиште поле порожнім.",
                "**3. Take the highest density across the entire footprint.** If the layer reports people per cell, divide the count "
                "by the cell area in km². For example, 12 people in a 100 × 100 m cell gives 12 / 0.01 = 1,200 people/km². "
                "If missing cells leave the maximum unknown, leave the field blank."))
            st.markdown(tr(
                "**4. Запишіть джерело.** У полі джерела для зони ризику вкажіть видавця, назву шару, рік даних, розмір клітинки й посилання. "
                "Збережіть фрагмент карти з межами зони та клітинкою, де знайдено максимум.",
                "**4. Record the source.** In the ground reference field enter the publisher, layer name, data year, grid size and link. "
                "Keep a map extract showing the footprint and the cell with the highest density."))
            st.markdown(tr("Для попередньої оцінки в країнах, які охоплює карта EASA, доступна європейська сітка населення.",
                           "For initial screening in countries covered by the EASA map, a European population grid is available.")
                        + " [EASA · Population density](https://www.easa.europa.eu/en/domains/drones-air-mobility/operating-drone/statistical-population-density-easa-member-states)")
        if aircraft:
            st.text(aircraft)
        if row is not None:
            d, v = LIMITS[col]
            basis = choices[area] if row == 0 else f"{density:g} " + tr("осіб/км²", "people/km²")
            st.write(f"{dimension:g} m · {speed:g} m/s → ≤ {d} m / ≤ {v} m/s · {basis}")
        if status == "light_aircraft":
            st.caption(tr("iGRC 1 за характеристиками БАС та умовами польоту (S.4.2.3).",
                          "Single aircraft ≤ 250 g, speed ≤ 25 m/s, outside assemblies of people · iGRC 1."))
        if value is not None:
            st.metric(tr("Попередня оцінка за введеними даними", "Screening result from supplied inputs"), f"iGRC {value}")
            if not source.strip() or not footprint.strip():
                st.caption(tr("Для обґрунтування додайте джерела для полів, що залишилися порожніми.",
                              "Document the result by completing the empty reference fields."))
        else:
            messages = {
                "scope": tr("Для цієї оцінки потрібні один мультикоптер і відома категорія його злітної маси.",
                            "This assessment covers one multirotor with a known take-off mass category."),
                "assembly_unknown": tr("Уточніть, чи буде політ над скупченням людей.", "Specify whether the operation overflies an assembly of people."),
                "assembly": tr("Для польоту над скупченням людей потрібна окрема оцінка. Автоматичний iGRC 1 тут не застосовується.",
                               "An operation over an assembly of people needs separate assessment. The automatic iGRC 1 rule does not apply."),
                "missing": tr("Для оцінки вкажіть габарит, швидкість і умови на землі. Для оцінки за густотою введіть найбільше значення в зоні.",
                              "Enter dimension, speed and ground conditions. For a density assessment enter the highest value in the footprint."),
                "boundary": tr("Для рівно 50 000 осіб/км² опубліковані інтервали мають відкриту межу. Уточніть застосування з органом.",
                               "The published bands leave exactly 50,000 people/km² open. Clarify applicability with the authority."),
                "outside_table": tr("Характеристики перевищують межі таблиці. Потрібна окрема оцінка за додатком F.",
                                    "Aircraft characteristics exceed the table limits. Review Annex F separately."),
                "outside_sora": tr("Для такого поєднання таблиця вказує вихід за межі SORA. Зверніться до компетентного органу.",
                                   "This table cell falls outside SORA. Consult the competent authority."),
            }
            if status == "missing":
                missing = [label for item, label in ((dimension, tr("габарит", "dimension")), (speed, tr("швидкість", "speed")), (area, tr("умови на землі", "ground conditions"))) if item is None]
                if area == "density" and density is None:
                    missing.append(tr("найбільша густота, осіб/км²", "highest density, people/km²"))
                if missing:
                    messages["missing"] = tr("Залишилося вказати: ", "Still needed: ") + ", ".join(missing)
            st.info(messages[status])
    return dict(status=status, igrc=value, aircraft=aircraft, scope_confirmed=supported,
                aircraft_type=aircraft_type, takeoff_mass_g=mass, mass_basis=mass_basis,
                spec_mode=mode, mass_upper_bound_g=upper, profile_source=profile["source"] if profile else None, over_assembly=assembly,
                dimension_m=dimension, speed_m_s=speed, ground_area=area, density_per_km2=density,
                aircraft_reference=source, ground_reference=footprint, rules="EASA S.4.2 / June 2026", source=SORA_TABLE_14)


def final_ground_risk(panel, active, ua, initial):
    value = initial["igrc"]
    options = {
        "none": "Зниження не заявляю" if ua else "No reduction claimed",
        "documented": "Маю оцінку заходів за додатком B" if ua else "I have an Annex B mitigation assessment",
    }
    inputs = panel.container(border=True, key="fields_ground_mitigation")
    mode = inputs.selectbox("Як врахувати заходи зниження ризику?" if ua else "How are mitigations accounted for?",
                           options, index=None, format_func=options.get, key="grc_mode",
                           placeholder="Поки невідомо" if ua else "Not yet known")
    result = None
    reference = None
    example = None
    if mode == "none":
        result = value
    elif mode == "documented":
        example = inputs.selectbox("Захід у вашій оцінці" if ua else "Measure in your assessment", ["M1(B)", "M2", "other"], index=None, key="grc_example",
                                   format_func={"M1(B)": "M1(B) · операційні обмеження" if ua else "M1(B) · operational restrictions", "M2": "M2 · зменшення наслідків удару" if ua else "M2 · reduced impact effects", "other": "Інший або кілька заходів" if ua else "Other or multiple measures"}.get)
        scope = (initial["aircraft"], initial["dimension_m"], initial["speed_m_s"], initial["ground_area"], initial["density_per_km2"], value)
        reported = inputs.number_input("Кінцевий GRC з оцінки" if ua else "Final GRC from the assessment",
                                      min_value=1, max_value=10, value=None, key=f"grc_reported_{scope}")
        reference = inputs.text_input("Документ, версія й пункт із розрахунком" if ua else
                                     "Assessment document, version and calculation section", key=f"grc_reference_{scope}").strip()
        if reference and value is not None and reported is not None and reported <= value:
            result = reported
    if active:
        if mode == "none":
            st.info("Зниження не заявлено: кінцевий клас дорівнює iGRC. Заявляйте зниження, коли документована оцінка показує дію заходу для цієї зони й місії." if ua else "No credit claimed: final GRC equals iGRC. Claim a reduction when a documented assessment substantiates its effect for this footprint and operation.")
        elif example:
            st.info(("Для обраного заходу вкажіть клас та пункт документованої оцінки. Сам вибір заходу не змінює клас." if ua else "Enter the class and section of the documented assessment. Selecting a measure alone confers no credit."))
        st.header("Кінцевий клас наземного ризику" if ua else "Final ground risk class")
        st.markdown((f"**Кінцевий GRC (Ground Risk Class)** починається з iGRC. [На кроці 3]({sora_step_url(3)}) оператор вирішує, "
                     "чи враховувати мітигації — заходи, які зменшують ризик для людей на землі. "
                     "Якщо ви не заявляєте зниження, кінцевий GRC дорівнює iGRC. Наприклад, iGRC 4 дає GRC 4."
                     if ua else f"**Final GRC (Ground Risk Class)** starts from the iGRC. [At step 3]({sora_step_url(3)}) the operator decides whether "
                     "to claim credit for mitigations that reduce risk to people on the ground. Without a claimed reduction, "
                     "final GRC equals iGRC. For example, iGRC 4 gives GRC 4.")
                    + f" [EASA · AMC1 Article 11 · S.4.3.2–S.4.3.4]({SORA_TABLE_14})")
        st.markdown(("**Коли можна заявити нижчий клас?** Таблиця 5 пов’язує допустиме зниження з видом заходу "
                     "та рівнем його обґрунтованості. Наприклад, для заходу M1(B) опишіть операційне обмеження, "
                     "як воно зменшує кількість людей під ризиком і чим це підтверджено. У формі вкажіть кінцевий клас "
                     "із документованої оцінки та її конкретний пункт. Критерії до доказів наведено в додатку B."
                     if ua else "**When can a lower class be claimed?** Table 5 links the allowable credit to the mitigation "
                     "and its robustness. For M1(B), for example, describe the operating restriction, how it reduces exposure "
                     "and the evidence supporting it. Enter the final class and the section of the documented assessment. "
                     "Annex B gives the evidence criteria.")
                    + f" [EASA · Annex B to AMC1 Article 11]({ANNEX_B})")
        if value is None:
            st.info("Спочатку визначте початковий клас у вкладці iGRC." if ua else "Complete the iGRC tab first.")
        else:
            st.write(f"iGRC · {value}")
            if result is not None:
                st.metric("Кінцевий GRC" if ua else "Final GRC", result)
                st.caption((f"Заявлене зниження · {value - result}. " if ua else f"Claimed reduction · {value - result}. ")
                           + (reference or ("Заходи не заявлено." if ua else "No mitigation credit claimed.")))
                if result > 7:
                    st.warning("Кінцевий GRC понад 7 виходить за межі SORA." if ua else "A final GRC above 7 is outside SORA.")
            elif mode == "documented":
                st.info("Перенесіть результат для цієї операції та поточного iGRC з документованої оцінки за додатком B. Кінцевий клас має бути не вище початкового. Обґрунтування перевіряє рецензент."
                        if ua else "Enter the result for this operation and iGRC and cite its Annex B assessment. The final class must not exceed the initial class. A reviewer verifies the substantiation.")
            else:
                st.info("Оберіть зліва, чи заявляєте зниження ризику." if ua else "Choose whether you claim a reduction.")
    return {"initial": value, "final": result, "mode": mode, "reported": reported if mode == "documented" else None, "measure": example, "reference": reference, "source": SORA_TABLE_14}
