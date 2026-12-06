"""Plan a C2 trial and record the scope of one uploaded recording."""
import hashlib

import streamlit as st

TOPICS = {
    "receiver": ("Приймання команд на борту", "Onboard command reception"),
    "updates": ("Інтервали оновлень на землі", "Ground update intervals"),
    "monitor": ("Час до попередження на пульті", "Time to controller alert"),
    "other": ("Свій варіант", "Other"),
}
PATHS = {
    "unknown": ("Поки невідомо", "Not yet known"),
    "open": ("Відкрита радіотраса", "Unobstructed radio path"),
    "screened": ("Можливе екранування забудовою", "Possible screening by buildings"),
    "network": ("Залежність від покриття мережі", "Network coverage dependent"),
    "other": ("Свій варіант", "Other"),
}
GUIDE = {
    "receiver": ("Запишіть бортовий стан приймача на перевіреній комплектації. Для Betaflight та INAV збережіть Blackbox з двома прапорцями RX і часом. Позначте початок і кінець ділянки. Отримаєте час і кількість зареєстрованих змін стану.",
                 "Record onboard receiver status on the tested configuration. For Betaflight or INAV retain timestamps and both Blackbox RX flags. Mark the phase boundaries to locate and count recorded state changes."),
    "updates": ("На дозволеній ділянці з відповідними умовами радіозв’язку запишіть надходження одного потоку на тій самій наземній станції. Для Mission Planner збережіть TLOG, ID джерела, тип повідомлення, налаштовану частоту та мітки ділянки. Результат — розподіл інтервалів і найбільша пауза.",
                "On an authorised test segment with relevant link conditions, record one incoming stream at the same ground station. For Mission Planner retain the TLOG, source ID, message type, configured rate and phase markers. Evaluate update intervals and the longest gap."),
    "monitor": ("Спершу перевірте на стенді контрольну подію й появу попередження на цьому пульті. Запишіть обидва моменти на спільній часовій шкалі. Для висновку про роботу екіпажу позначте відповідну ділянку дозволеного випробування.",
                "First record the reference event and alert on this controller during a bench test on a common time base. To assess crew operation, mark the relevant phase of an authorised trial."),
}


def configuration_history(panel, digest, ua):
    prefix = f"recording_{digest}"
    def tr(uk, en):
        return uk if ua else en
    with panel.expander(tr("Комплектація під час запису", "Configuration at recording"), key="config_history"):
        labels = {"unknown": tr("Поки невідомо", "Unknown"), "no": tr("Ні", "No"), "yes": tr("Так", "Yes")}
        changed = st.selectbox(tr("Після запису змінювали борт або наземне обладнання?", "Was aircraft or ground equipment changed after recording?"),
                               list(labels), format_func=labels.get, key=prefix+"_changed")
        rows = [("Зміни після запису зі слів оператора", "Changes after recording reported by operator", labels[changed])]
        if changed == "yes":
            detail = st.text_input(tr("Що випробували й що змінили?", "What was tested and what changed?"), key=prefix+"_change_detail")
            retest = st.text_input(tr("Повторний сеанс · файл, SHA-256 або номер протоколу", "Repeat session · file, SHA-256 or protocol ID"), key=prefix+"_retest")
            rows += [("Випробувана комплектація та зміна", "Tested configuration and change", detail or tr("Уточніть зміну", "Describe the change")),
                     ("Повторний сеанс зі слів оператора", "Operator-supplied repeat session", retest or tr("Потрібен запис зміненої комплектації", "Recording of changed configuration required"))]
        return changed, rows


def trial_card(panel, mission, uploaded, ua):
    i = 0 if ua else 1
    rows = []

    def add(uk, en, value):
        if value:
            rows.append((uk, en, value))

    def select(labels, choices, key):
        return st.selectbox(labels[i], choices, format_func=lambda k: choices[k][i], key=key)

    def radio_path(key, labels):
        code = select(labels, PATHS, key)
        if code == "other":
            return code, st.text_input(("Опишіть · " if ua else "Describe · ") + labels[i], key=key+"_custom").strip()
        return code, PATHS[code][i]

    with panel.expander("Який пробний запис потрібен для цієї місії?" if ua else "Which trial recording does this mission need?", key="trial_panel"):
        if not st.checkbox("Підготувати план випробування" if ua else "Prepare a trial plan", key="trial_enabled"):
            return []
        reqs = mission["sora"].get("mission_requirements", [])
        suggested = reqs[0]["id"] if reqs else {"control":"receiver","updates":"updates","alert":"monitor"}.get(st.session_state.get("mission_role"))
        choices = {"mission": ("За карткою місії", "From the mission card"), **TOPICS}
        selected = select(("Що перевірити","What to assess"), choices, "trial_topic")
        topic = suggested if selected == "mission" else selected
        add("Питання випробування", "Trial question", mission.get("c2_question") if selected == "mission" else None)
        if topic in GUIDE:
            add("Властивість для перевірки", "Property to assess", TOPICS[topic][i])
        else:
            add("Властивість для перевірки", "Property to assess", st.text_input("Своє завдання випробування" if ua else "Your trial objective", key="trial_custom_topic"))
        phase = mission.get("phase") or st.text_input("Ділянка для перевірки" if ua else "Phase to assess", key="trial_phase")
        add("Ділянка для перевірки", "Phase to assess", phase)
        planned, desc = radio_path("trial_path", ("Радіотраса запланованої місії","Planned radio path"))
        add("План місії · радіотраса","Planned mission · radio path",desc)
        if topic in GUIDE:
            add("Що записати та виміряти","What to record and measure",GUIDE[topic][i])
        if uploaded is not None:
            prefix = "trial_log_" + hashlib.sha256(uploaded.getbuffer()).hexdigest()
            actual, desc = radio_path(prefix+"_path", ("Радіотраса під час запису","Radio path during recording"))
            add("Умови запису зі слів оператора · радіотраса","Recording conditions supplied by operator · radio path", desc)
            vis = select(("Видимість БАС під час випробування","Aircraft visibility during trial"),
                         {"unknown": PATHS["unknown"], "vlos":("VLOS","VLOS"), "bvlos":("BVLOS","BVLOS")},prefix+"_visual")
            add("Умови запису · видимість БАС","Recording conditions · aircraft visibility",vis.upper() if vis!="unknown" else PATHS["unknown"][i])
            note = st.text_area("Що охопив запис? Комплектація, ділянка, час і відмінності" if ua else
                                "What did the recording cover? Configuration, phase, time and differences",key=prefix+"_scope")
            add("Охоплення за записом оператора","Scope recorded by operator",note)
            if planned in ("open","screened","network") and actual in ("open","screened","network") and planned != actual:
                add("Застосовність до місії","Applicability to the mission",
                    ("Вимірювання характеризують радіотрасу випробування. Для висновку про заплановану радіотрасу потрібне обґрунтування перенесення або окремий запис у відповідних умовах.",
                     "Measurements characterise the trial radio path. Extending them to the planned path requires a transfer rationale or a recording under relevant conditions.")[i])
        return rows
