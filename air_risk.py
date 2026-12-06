"""Initial air risk screening for a single airspace environment, EASA S.4.4."""
import streamlit as st
from config import SORA_TABLE_14, sora_step_url


# Each branch follows the EASA ARC assignment diagram in S.4.4.3.
TREE = {
    "atypical": ("Чи є простір нетиповим за S.4.4.4?", "Is this atypical airspace under S.4.4.4?", "ARC-a", "above_fl600"),
    "above_fl600": ("Операція вище FL600?", "Is the operation above FL600?", "ARC-b", "aerodrome"),
    "aerodrome": ("Це середовище аеродрому чи вертодрому?", "Is this an airport or heliport environment?", "bcd", "height"),
    "bcd": ("Простір класу B, C або D?", "Is this class B, C or D airspace?", "ARC-d", "ARC-c"),
    "height": ("Висотний діапазон операції", "Operation altitude band", None, None),
    "tmz_low": ("У межах Mode C veil або TMZ?", "Inside a Mode C veil or TMZ?", "ARC-c", "controlled_low"),
    "tmz_high": ("У межах Mode C veil або TMZ?", "Inside a Mode C veil or TMZ?", "ARC-d", "controlled_high"),
    "controlled_low": ("Простір контрольований?", "Is the airspace controlled?", "ARC-c", "urban_low"),
    "controlled_high": ("Простір контрольований?", "Is the airspace controlled?", "ARC-d", "urban_high"),
    "urban_low": ("Місцевість під польотом", "Area beneath the operation", "ARC-c", "ARC-b"),
    "urban_high": ("Місцевість під польотом", "Area beneath the operation", "ARC-c", "ARC-c"),
}
MAP_LABEL = ("Чи є офіційна карта ризику зіткнень для місця й висоти операції?",
             "Is there an official collision risk map for the operation location and altitude?")
MAP_CLASS = ("Початковий ARC за картою", "Initial ARC from the map")


def air_risk_block(panel, active, ua):
    lang = 0 if ua else 1
    unknown = "Поки не знаю" if ua else "I do not know yet"
    choices = {"yes": "Так" if ua else "Yes", "no": "Ні" if ua else "No"}
    inputs = panel.container(border=True, key="fields_initial_arc")
    answers = {}

    def ask(key, label, options):
        labels = {**options, "unknown": unknown}
        answer = inputs.selectbox(label, list(labels), index=None, format_func=labels.get,
                                 placeholder="Оберіть відповідь" if ua else "Select an answer", key=f"iarc_{key}")
        answers[key] = answer
        return answer

    map_answer = ask("official_map", MAP_LABEL[lang], choices)
    question = MAP_LABEL[lang]
    response = map_answer
    arc = reference = None
    status = "unanswered"
    if map_answer == "yes":
        question = MAP_CLASS[lang]
        response = ask("map_class", question, {f"ARC-{c}": f"ARC-{c}" for c in "abcd"})
        reference = inputs.text_input("Карта, видавець і редакція або посилання" if ua else
                                     "Map, publisher and revision or link", key="iarc_source").strip()
        if response and response != "unknown":
            if reference:
                arc = response
            else:
                status = "missing_source"
    elif map_answer == "no":
        node = "atypical"
        while node in TREE:
            uk, en, yes, no = TREE[node]
            question = (uk, en)[lang]
            options = choices
            if node == "height":
                options = {"low": "< 500 ft AGL", "high": "> 500 ft AGL, < FL600",
                           "other": "Межа або кілька діапазонів" if ua else "Boundary or multiple bands"}
            elif node.startswith("urban"):
                options = {"yes": "Міська" if ua else "Urban", "no": "Сільська" if ua else "Rural"}
            response = ask(node, question, options)
            if response in (None, "unknown"):
                break
            if response == "other":
                status = "review"
                break
            node = ("tmz_" + response) if node == "height" else (yes if response == "yes" else no)
        if node.startswith("ARC-"):
            arc = node
    if arc:
        status = "screened"
    elif response == "unknown":
        status = "operator_unknown"

    if arc:
        summary = f"iARC · {arc}"
    elif status == "operator_unknown":
        summary = f"{question} — {unknown}"
    elif status == "missing_source":
        summary = "Додайте джерело значення з карти." if ua else "Add the map reference."
    elif status == "review":
        summary = "Уточніть межі об’єму та оцініть кожне середовище окремо." if ua else "Review the boundaries and assess each environment separately."
    else:
        summary = f"{question} — " + ("відповідь ще не внесено" if ua else "not answered")
    if active:
        st.header("Початковий повітряний ризик · iARC" if ua else "Initial air risk · iARC")
        st.markdown((f"**iARC (initial Air Risk Class)** — початковий клас повітряного ризику. [На кроці 4 SORA]({sora_step_url(4)}) оцінюють, "
                     "наскільки ймовірно, що БАС зустріне пілотоване повітряне судно. Шкала від ARC-a до ARC-d відображає "
                     "зростання ризику. Оцінка охоплює весь запланований об’єм польоту, включно з простором для дій у разі відхилення."
                     if ua else f"**iARC (initial Air Risk Class)** describes the initial air risk. [SORA step 4]({sora_step_url(4)}) considers how likely "
                     "the aircraft is to encounter crewed traffic. The classes run from ARC-a to ARC-d in order of increasing risk. "
                     "Assess the whole operational volume, including the space needed for contingency procedures.")
                    + f" [EASA · AMC1 Article 11 · S.4.4]({SORA_TABLE_14})")
        st.info(summary)
        if arc and map_answer == "yes":
            st.text(("Джерело початкового класу · " if ua else "Initial class source · ") + reference)
        elif arc:
            st.caption("Клас визначено за вашими відповідями та деревом рішень EASA для обраного середовища."
                       if ua else "The class follows from your answers and the EASA decision tree for this environment.")
        st.markdown(("**З чого почати?** На сайті авіаційного органу країни польоту або провайдера аеронавігаційного "
                     "обслуговування перевірте, чи опублікована карта ризику зіткнень із позначеннями ARC. Звірте місце, "
                     "діапазон висот і редакцію карти. Якщо карта дає початковий ARC, перенесіть його та вкажіть джерело. "
                     "Позначення *residual ARC* означає залишковий клас після врахування заходів."
                     if ua else "**Where to start?** Check the aviation authority or air navigation service provider for an official "
                     "collision risk map showing ARC values. Check the location, altitude range and map revision. If the map gives "
                     "an initial ARC, enter it with its source. A value labelled *residual ARC* already accounts for mitigations.")
                    + f" [EASA · S.4.4.3]({SORA_TABLE_14})")
        st.markdown(("**Якщо карти немає**, оберіть «Ні». Застосунок поставить запитання про висоту, середовище аеродрому "
                     "чи вертодрому, тип повітряного простору та місцевість і сам визначить клас за потрібною гілкою. "
                     "Якщо умови змінюються вздовж маршруту, розгляньте кожне середовище окремо. Якщо бракує відомостей, "
                     "оберіть «Поки не знаю» — це питання потрапить до звіту."
                     if ua else "**If there is no map**, select No. The app asks about altitude, airport or heliport environment, "
                     "airspace and terrain as needed, then assigns the class from the corresponding branch. Assess each environment "
                     "separately if conditions change along the route. Select ‘I do not know yet’ to record an open question in the report.")
                    + f" [EASA · S.4.4.3–S.4.4.4]({SORA_TABLE_14})")
        st.caption(f"[На кроці 5]({sora_step_url(5)}) обґрунтовують можливе зниження ARC. Для визначення SAIL використовують залишковий ARC разом із кінцевим GRC."
                   if ua else f"[Step 5]({sora_step_url(5)}) considers any justified ARC reduction. SAIL uses the residual ARC together with the final GRC.")
    return {"initial_arc": arc, "status": status, "answers": answers, "map_reference": reference,
            "summary": summary, "rules": "EASA SORA 2.5 / S.4.4 / June 2026", "source": SORA_TABLE_14}


def air_choice(panel, label, options, key, ua, help_text):
    labels = {**options, "unknown": "Поки не знаю" if ua else "I do not know yet"}
    return panel.selectbox(label, list(labels), index=None, format_func=labels.get, key=key,
                           placeholder="Оберіть відповідь" if ua else "Select an answer", help=help_text)


def residual_air_risk(panel, active, ua, initial):
    def tr(uk, en):
        return uk if ua else en

    start = initial["initial_arc"]
    options = {"same": tr("Залишаю початковий ARC", "Keep the initial ARC"),
               "assessment": tr("Маю оцінку стратегічних заходів", "Use a strategic mitigation assessment"),
               "map": tr("Маю офіційну карту залишкового ARC", "Use an official residual ARC map")}
    inputs = panel.container(border=True, key="fields_residual_arc")
    mode = air_choice(inputs, tr("На чому ґрунтується залишковий ARC?", "What is the basis for residual ARC?"),
                      options, "residual_basis", ua, tr("Виберіть підставу, яка стосується всього оцінюваного об’єму.",
                                                       "Choose a basis covering the assessed volume."))
    example = None
    if mode == "assessment":
        example = inputs.selectbox(tr("Який захід оцінено?", "Which restriction was assessed?"), ["time", "volume", "other"], index=None, key="residual_example",
                                   format_func={"time": tr("Обмеження часу польоту", "Time restriction"), "volume": tr("Обмеження об’єму польоту", "Volume restriction"), "other": tr("Інший захід", "Other measure")}.get)
    result = source = reported = None
    if mode == "same":
        result = start
    elif mode in ("assessment", "map"):
        reported = inputs.selectbox(tr("Клас у джерелі", "Class in source"), [f"ARC-{c}" for c in "abcd"],
                                   index=None, key=f"residual_class_{mode}_{start}")
        source = inputs.text_input(tr("Назва, редакція і пункт документа або шар карти", "Document title, revision and section or map layer"),
                                  key=f"residual_ref_{mode}_{start}").strip()
        if source and reported and (mode == "map" or (start and reported <= start)):
            result = reported
    if result:
        summary = f"{tr('Залишковий ARC', 'Residual ARC')} · {result} ({options[mode]})"
    elif mode == "unknown":
        summary = tr("Підстава для залишкового ARC — Поки не знаю.", "Basis for residual ARC — I do not know yet.")
    elif mode is None:
        summary = tr("Підставу для залишкового ARC ще не вказано.", "Residual ARC basis not answered.")
    elif mode != "map" and not start:
        summary = tr("Спершу визначте iARC для цього об’єму.", "Determine iARC for this volume first.")
    elif mode == "assessment" and reported and reported > start:
        summary = tr("Клас у документі перевищує початковий. Звірте об’єм та вихідну оцінку.", "The documented class exceeds the initial class. Check the volume and initial assessment.")
    else:
        summary = tr("Укажіть клас та його джерело.", "Enter the class and its source.")
    if active:
        if mode:
            messages = {"same": tr("Залишаєте початковий клас. Перевірте результат iARC.", "Retain the initial class. Check the iARC result."),
                        "assessment": tr("Вкажіть клас з оцінки та дані про пілотований рух для обраного часу й об’єму. Сам вибір обмеження не знижує клас.", "Cite the assessed class and traffic evidence for the time and volume. Selecting a restriction alone confers no reduction."),
                        "map": tr("Звірте позначку residual ARC, висоту, межі та редакцію шару.", "Check the residual ARC designation, altitude, footprint and layer revision."),
                        "unknown": tr("Підстава залишається відкритим питанням у звіті.", "The basis remains an open question in the report.")}
            st.info(messages[mode])
        st.header(tr("Залишковий повітряний ризик", "Residual air risk"))
        st.markdown(tr(
            "**Залишковий ARC (Air Risk Class)** — клас повітряного ризику, який залишається для операції після врахування стратегічних заходів. "
            f"[На кроці 5 SORA]({sora_step_url(5)}) оператор пояснює, чи зменшують заплановані умови польоту ймовірність зустрічі з пілотованим повітряним судном.",
            "**Residual ARC (Air Risk Class)** is the air risk class remaining for the operation after strategic mitigations. "
            f"[At SORA step 5]({sora_step_url(5)}), explain whether the planned operating conditions reduce the likelihood of encountering crewed traffic.")
            + f" [EASA · AMC1 Article 11 · S.4.5]({SORA_TABLE_14})")
        if start:
            st.write(f"iARC · {start}")
        st.info(summary)
        with st.expander(tr("Яку відповідь обрати?", "Which answer should I choose?"), expanded=mode is None):
            st.markdown(tr(
                "**Залишаю початковий ARC.** Оберіть цей варіант, якщо не заявляєте зниження. Застосунок перенесе клас із вкладки iARC. "
                "Наприклад, початковий ARC-c дає залишковий ARC-c.",
                "**Keep the initial ARC.** Choose this when you claim no reduction. The app copies the class from the iARC tab. "
                "For example, initial ARC-c gives residual ARC-c."))
            st.markdown(tr(
                "**Маю оцінку стратегічних заходів.** Наприклад, ви обмежили час польоту. В оцінці за додатком C вкажіть, які дані про рух "
                "підтверджують меншу ймовірність зустрічі саме в цей час і в цьому об’ємі. У форму перенесіть обґрунтований клас та пункт документа.",
                "**Use a strategic mitigation assessment.** For a time restriction, for example, the Annex C assessment should identify the traffic "
                "evidence supporting a lower encounter rate in that time window and volume. Enter the substantiated class and document section.")
                + f" [EASA · S.4.5.3]({SORA_TABLE_14})")
            st.markdown(tr(
                "**Маю офіційну карту залишкового ARC.** Перевірте, що шар авіаційного органу або провайдера аеронавігаційного обслуговування "
                "позначено як *residual ARC* і він охоплює місце та висоти операції. Вкажіть клас, видавця, шар і редакцію карти.",
                "**Use an official residual ARC map.** Check that the authority or air navigation service provider labels the layer *residual ARC* "
                "and that it covers the operation’s location and altitudes. Record the class, publisher, layer and revision.")
                + f" [EASA · S.4.4.3]({SORA_TABLE_14})")
            st.markdown(tr("**Поки не знаю.** Це фіксує відкрите питання у звіті. Залишковий клас можна внести пізніше.",
                           "**I do not know yet.** This records an open question in the report. You can supply the residual class later."))
        st.caption(tr("Для BVLOS без спостерігачів за залишковим ARC визначають вимогу до тактичних заходів (TMPR). "
                      f"[На кроці 7]({sora_step_url(7)}) залишковий ARC разом із кінцевим GRC визначає SAIL.",
                      "For BVLOS without airspace observers, residual ARC determines the tactical mitigation performance requirement (TMPR). "
                      f"[At step 7]({sora_step_url(7)}), residual ARC together with final GRC determines SAIL.")
                   + f" [EASA · S.4.6–S.4.7]({SORA_TABLE_14})")
    return dict(basis=mode, measure=example, initial_arc=start, reported_class=reported, residual_arc=result, reference=source,
                summary=summary, rules="EASA SORA 2.5 / S.4.5 / June 2026", source=SORA_TABLE_14)


def tactical_measures(panel, active, ua, residual, visibility):
    def tr(uk, en):
        return uk if ua else en

    modes = {"vlos": "VLOS", "ao": tr("BVLOS зі спостерігачами повітряного простору", "BVLOS with airspace observers"),
             "bvlos": tr("BVLOS без спостерігачів", "BVLOS without airspace observers"),
             "mixed": tr("Різні режими на ділянках", "Mixed segments")}
    inputs = panel.container(border=True, key="fields_tactical")
    mode = air_choice(inputs, tr("Режим оцінюваної ділянки", "Operating mode of assessed segment"), modes, "tactical_mode", ua,
                      tr("VLOS — пілот підтримує пряму видимість. Для BVLOS зі спостерігачами потрібні покриття спостереження та зв’язок із пілотом.",
                         "VLOS means direct visual contact. BVLOS with airspace observers requires observation coverage and communication with the pilot."))
    arc = residual["residual_arc"]
    levels = {"ARC-a": "No requirement", "ARC-b": "Low", "ARC-c": "Medium", "ARC-d": "High"}
    level = levels.get(arc) if mode == "bvlos" else None
    reference = None
    if mode in ("vlos", "ao", "bvlos"):
        reference = inputs.text_input(tr("Процедура або докази · документ і пункт", "Procedure or evidence · document and section"),
                                     key=f"tactical_ref_{mode}_{arc}",
                                     help=tr("Вкажіть, де описано спосіб виявлення, відповідальних та критерії дії екіпажу.",
                                             "Cite the detection method, crew responsibilities and decision criteria.")).strip()
    if mode in ("vlos", "ao"):
        summary = modes[mode] + tr(" · Опишіть, хто виявляє рух і за якими критеріями екіпаж уникає конфлікту.",
                                   " · Document who detects traffic and the crew’s avoidance decision criteria.")
        if mode == "ao":
            summary += tr(" Вкажіть покриття, спосіб зв’язку й фразеологію спостерігачів.", " Specify observer coverage, communications and phraseology.")
    elif level:
        summary = f"BVLOS · {arc} → TMPR · {level}"
    elif mode == "bvlos":
        summary = tr("Для визначення TMPR потрібен залишковий ARC.", "Residual ARC is needed to determine TMPR.")
    elif mode == "mixed":
        summary = tr("Оцініть кожну ділянку за її режимом. Загальний TMPR ще не визначено.", "Assess each segment in its own mode. No overall TMPR assigned.")
    elif mode == "unknown":
        summary = tr("Режим ділянки — Поки не знаю.", "Segment operating mode — I do not know yet.")
    else:
        summary = tr("Режим ділянки ще не вказано.", "Segment operating mode not answered.")
    if active:
        st.header(tr("Тактичні заходи під час польоту", "Tactical mitigations during flight"))
        st.write(tr(f"[Крок 6]({sora_step_url(6)}). Як екіпаж виявить інше повітряне судно й вчасно уникне конфлікту? Виберіть режим для ділянки з однаковими умовами.",
                    f"[Step 6]({sora_step_url(6)}). How will the crew detect other aircraft and avoid a conflict in time? Select the mode for one consistent segment."))
        if visibility in ("yes", "no"):
            st.caption(tr("Пряма видимість упродовж усієї місії", "Direct visual contact throughout the mission") + " · " +
                       (tr("Так", "Yes") if visibility == "yes" else tr("Ні", "No")))
        st.info(summary)
        with st.expander(tr("Як обрати режим і що підготувати?", "Which mode applies and what should I document?"),
                         expanded=mode is None):
            st.markdown(tr(
                "**VLOS — пілот бачить БАС.** У керівництві з експлуатації або процедурі екіпажу знайдіть пункт, де описано, "
                "як пілот виявляє інші повітряні судна та за якими ознаками вирішує, що потрібна дія для уникнення конфлікту.",
                "**VLOS — the pilot has direct visual contact with the aircraft.** Cite the operations manual or crew procedure "
                "describing how the pilot detects traffic and what triggers an avoidance decision."))
            st.markdown(tr(
                "**BVLOS зі спостерігачами.** Вкажіть, хто спостерігає за повітряним простором на кожній ділянці, "
                "як повідомляє пілоту про рух і які узгоджені фрази використовує. Доказом може слугувати схема розміщення спостерігачів разом із процедурою зв’язку.",
                "**BVLOS with airspace observers.** Identify who watches each segment, how traffic alerts reach the pilot "
                "and which agreed phrases the crew uses. An observer coverage plan and communication procedure can support this description."))
            st.markdown(tr(
                "**BVLOS без спостерігачів.** Застосунок бере залишковий ARC і за таблицею 6 визначає TMPR "
                "(Tactical Mitigation Performance Requirement) — потрібний рівень ефективності тактичних заходів. "
                "Наприклад, ARC-c дає Medium. За розділом 5 додатка D звірте критерії для цього рівня з документацією системи "
                "та матеріалами випробувань. У полі доказів укажіть назву, редакцію й конкретний пункт документа.",
                "**BVLOS without observers.** The app uses residual ARC and Table 6 to identify the Tactical Mitigation Performance "
                "Requirement (TMPR). For example, ARC-c gives Medium. Compare the criteria for that level in Annex D, section 5, "
                "with the system documentation and test evidence. Enter the document title, revision and section."))
            st.markdown(tr(
                "**Різні режими на ділянках.** Позначте, де змінюється спосіб спостереження. Опишіть візуальну процедуру для відповідних "
                "ділянок і визначте TMPR для ділянок BVLOS без спостерігачів. Якщо режим ще невідомий, оберіть «Поки не знаю» — відповідь збережеться у звіті.",
                "**Mixed segments.** Identify where the observation method changes. Document the visual procedure where applicable "
                "and determine TMPR for BVLOS segments without observers. Select ‘I do not know yet’ to record an unresolved mode in the report."))
        st.caption(tr("Рівень TMPR показує, що потрібно обґрунтувати. Докази виконання оператор зазначає окремо.",
                      "The TMPR level identifies what must be substantiated. Record supporting evidence separately.")
                   + f" [EASA · AMC1 Article 11 · S.4.6.3–S.4.6.4 · Table 6]({SORA_TABLE_14})")
    return dict(mode=mode, residual_arc=arc, tmpr=level, reference=reference, summary=summary,
                compliance="not_assessed", rules="EASA SORA 2.5 / S.4.6 / June 2026", source=SORA_TABLE_14)
