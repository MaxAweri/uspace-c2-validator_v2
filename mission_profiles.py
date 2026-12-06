"""Optional planning examples. Flight activities describe the operator's plan."""
import streamlit as st

TASKS = {
    "inspection": ("Огляд споруди зблизька", "Close inspection of a structure"),
    "survey": ("Картографування ділянки", "Site mapping"),
    "delivery": ("Доставка вантажу", "Cargo delivery"),
}
PHASES = {
    "inspection": {"hold": ("Утримання біля точки огляду", "Holding near an inspection point"), "pass": ("Прохід уздовж об’єкта", "Pass along the structure")},
    "survey": {"line": ("Знімальний прохід", "Survey line"), "turn": ("Перехід між проходами", "Transition between survey lines")},
    "delivery": {"transit": ("Переліт за маршрутом", "En-route flight"), "arrival": ("Підхід до місця доставки", "Approach to the delivery point")},
}
ROLES = {
    "control": ("Керує рухом вручну", "Controls the aircraft manually"),
    "updates": ("Стежить за телеметрією", "Monitors telemetry updates"),
    "alert": ("Стежить за попередженнями на пульті", "Monitors controller alerts"),
}
QUESTIONS = {
    "control": ("Чи фіксував борт порушення приймання команд?", "Did the aircraft record any interruption in command reception?"),
    "updates": ("Чи були перерви в надходженні оновлень на наземну станцію?", "Were there gaps in updates received at the ground station?"),
    "alert": ("Скільки часу минуло від контрольної події до попередження на пульті?", "How long elapsed between the reference event and the controller alert?"),
}
GUIDES = {
    "control": ("У пробному бортовому записі знайдіть час і ознаку стану приймача з відомим значенням. Самі положення каналів не встановлюють втрату приймання.", "Check the trial onboard log for timestamps and a receiver status flag with a documented meaning. Channel positions alone cannot establish loss of reception."),
    "updates": ("Перевірте, що наземний запис містить час приймання оновлень одного потоку. Для порівняння з очікуваним інтервалом звірте налаштування частоти.", "Check that the ground recording timestamps updates from one stream on receipt. Check the configured rate before comparing with an expected interval."),
    "alert": ("Запишіть контрольну подію і появу попередження на пульті на спільній часовій шкалі. Для оцінки своєчасності також потрібна обґрунтована межа часу.", "Record the reference event and the controller alert on a common timeline. Assessing timeliness also requires a justified time limit."),
}
SOURCES = {
    "inspection": ("FHWA · MnDOT", "https://www.fhwa.dot.gov/innovation/innovator/issue73/issue73.cfm"),
    "survey": ("USGS · West Whidbey Island", "https://www.usgs.gov/data/aerial-imagery-and-structure-motion-data-products-uas-survey-intertidal-zone-west-whidbey"),
    "delivery": ("Port of Rotterdam · Pioneering Spirit", "https://www.portofrotterdam.com/en/news-and-press-releases/premier-drone-delivers-package-vessel-port-rotterdam-first-time"),
}


def planning_fields(ua):
    i = 0 if ua else 1

    def pick(label, choices, key):
        options = {"unknown": ("Поки невідомо", "Not yet known"), **choices, "other": ("Свій варіант…", "Other…")}
        value = st.selectbox(label[i], options, format_func=lambda code: options[code][i], key=key)
        if value == "other":
            return value, st.text_input(("Свій варіант · " if ua else "Other · ") + label[i], key=key + "_custom").strip()
        return value, "" if value == "unknown" else options[value][i]

    with st.expander("Типові завдання місії" if ua else "Typical mission tasks", key="mission_profile_panel"):
        task, objective = pick(("Вид робіт", "Type of operation"), TASKS, "mission_task")
        phase = role = question = ""
        if task in TASKS or task == "other":
            _, phase = pick(("Ділянка для перевірки", "Phase to assess"), PHASES.get(task, {}), "mission_phase_" + task)
            role_id, role = pick(("Основна дія пілота на ділянці", "Main pilot activity during this phase"), ROLES, "mission_role")
            if role_id in QUESTIONS:
                use = st.checkbox(QUESTIONS[role_id][i], key="mission_use_" + role_id,
                                  help="Додати це питання до місії." if ua else "Include this question in the mission.")
                if use:
                    question = QUESTIONS[role_id][i]
        return task, objective, phase, role, question
