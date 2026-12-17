"""Optional paired command events on a common time scale in a session CSV."""
from report_language import verdict_text
import numpy as np
import pandas as pd

MOC = "https://www.easa.europa.eu/en/downloads/140814/en"
COLUMNS = ["command_id", "command_sent_ms", "command_executed_ms"]


def command_rows(frame, ua, confirmed, reference, documented, manual, rationale='', error_ms=None, doc_sign='≤', manual_sign='≤'):
    def tr(uk, en):
        return uk if ua else en

    rows = []
    def add(uk, en, value):
        rows.append((uk, en, value))

    if reference:
        add("Джерело та умови", "Reference and scope", reference)
    if manual is not None and rationale.strip():
        add("Підстава межі оператора", "Operator limit rationale", rationale.strip())
    if not set(COLUMNS).issubset(frame.columns):
        add("Наступна дія", "Next action", tr("Зіставте команди пульта з бортовими подіями виконання. Потрібні колонки CSV", "Match controller commands with onboard execution events. CSV columns") + " · " + ", ".join(COLUMNS))
        return rows
    events = frame[COLUMNS].dropna(how="all")
    ids = events.command_id.astype("string").str.strip()
    start = pd.to_numeric(events.command_sent_ms, errors="coerce")
    end = pd.to_numeric(events.command_executed_ms, errors="coerce")
    delay = end - start
    if (events.empty or ids.fillna("").eq("").any() or ids.duplicated().any()
            or not np.isfinite(start).all()
            or ((events.command_executed_ms.notna()) & ~np.isfinite(end)).any()
            or delay.lt(0).any()):
        add("Перевірка даних", "Data check", tr("Перевірте унікальність номерів команд і часові мітки. Один рядок на видану команду.", "Check unique command IDs and timestamps. Supply one row per issued command."))
        return rows
    add("Видано / зафіксовано виконання", "Issued / execution recorded", f"{len(events)} / {end.count()}")
    if not confirmed:
        add("Наступна дія", "Next action", tr("Підтвердьте спільну шкалу часу, повноту переліку команд та подію виконання.", "Confirm the common time base, issued command list and execution event."))
        return rows
    unit = tr("мс", "ms")
    worst_id = None
    if end.count():
        worst = delay.idxmax()
        worst_id = ids.loc[worst]
        add("Найдовший виміряний час", "Longest measured time", f"{worst_id} · {delay.max():g} {unit}")
        add("Мітки команди й виконання", "Issue and execution timestamps",
            f"{worst_id} · {events.at[worst, 'command_sent_ms']} → {events.at[worst, 'command_executed_ms']} {unit}")
        if error_ms is not None:
            low = max(0, delay.max() - error_ms)
            high = delay.max() + error_ms
            add("Інтервал часу найповільнішої команди", "Slowest command time interval",
                f"{low:g}–{high:g} {unit} (±{error_ms:g} {unit})")
    actions = []
    if end.isna().any():
        missing = ids[end.isna()]
        sample = ", ".join(missing.iloc[:3])
        actions.append(tr(f"Знайдіть бортову мітку виконання для {sample}.",
                          f"Locate onboard execution evidence for {sample}."))
    for limit, sign, label in [(documented, doc_sign, ("Межа документа", "Document limit")), (manual, manual_sign, ("Порівняльна межа оператора", "Operator comparison limit"))]:
        if limit is None:
            continue
        margin = 0 if error_ms is None else error_ms
        lower, upper = delay - margin, delay + margin
        late = int((lower.ge(limit) if sign == "<" else lower.gt(limit)).sum())
        within = int((upper.lt(limit) if sign == "<" else upper.le(limit)).sum())
        ambiguous = int(end.count()) - within - late
        status = "FAIL" if late else ("PASS" if end.notna().all() else tr("Бракує даних", "Incomplete"))
        if ambiguous and not late:
            status = tr("Невизначено через похибку", "Indeterminate due to timing uncertainty")
        if error_ms is None:
            if status == "PASS":
                status = tr("У межах за мітками", "Within limit by timestamps")
            elif status == "FAIL":
                status = tr("Поза межею за мітками", "Outside limit by timestamps")
            status += tr(" · за мітками, похибку не задано", " · nominal timestamps, uncertainty unspecified")
        if label[1] == "Document limit" and not reference.strip():
            status = tr("Вкажіть документ і пункт", "Supply the document and section")
            actions.append(status + ".")
        result = f"{sign} {limit:g} {unit} · {verdict_text(status, ua)}"
        if late:
            excess = delay.max() - margin - limit
            result += tr(f" · перевищень {late} із {len(events)} виданих · {worst_id} на {excess:g} мс",
                         f" · {late} exceedances in {len(events)} issued · {worst_id} by {excess:g} ms")
            action = tr(f"Звірте {worst_id} у наземному й бортовому записах та повторіть перевірку на відповідній ділянці.",
                        f"Compare {worst_id} in the ground and onboard records and repeat the check on the relevant segment.")
            if action not in actions:
                actions.append(action)
            if excess == 0:
                result += tr(" (рівність виключено)", " (equality excluded)")
            elif margin:
                result += tr(" щонайменше", " at minimum")
        else:
            result += tr(f" · у межах {within} із {len(events)} виданих",
                         f" · {within} within limit out of {len(events)} issued")
        if ambiguous:
            result += tr(f" · невизначених результатів: {ambiguous}", f" · {ambiguous} interval(s) straddle the limit")
            action = tr("Уточніть похибку узгодження годинників за контрольними подіями цього сеансу.",
                        "Refine the timestamp alignment bound using reference events from this session.")
            if action not in actions:
                actions.append(action)
        add(*label, result)
    if not actions:
        if documented is None and manual is None:
            actions.append(tr("Визначте межу та її джерело для цієї ділянки.", "Define the limit and its source for this segment."))
        else:
            actions.append(tr("Звірте охоплення випробування з умовами запланованої ділянки.", "Check the trial coverage against the planned segment conditions."))
    add("Перша дія", "First action", " ".join(actions))
    return rows


def timing_card(panel, frame, digest, ua):
    def tr(uk, en):
        return uk if ua else en
    with panel.expander(tr("Що саме перевіряємо за часом?", "Which timing question are we checking?"), key="timing_panel"):
        labels = [tr("Додаткова затримка телеметрії", "Excess telemetry delay"), tr("Паузи між оновленнями на землі", "Ground reception gaps"), tr("Від команди пілота до виконання", "Pilot command to aircraft execution"), tr("Від події до попередження на пульті", "Event to controller alert")]
        import streamlit as st
        topic = st.selectbox(tr("Властивість", "Property"), ["packet","gap","command","alert"], format_func=dict(zip(["packet","gap","command","alert"],labels)).get, key="timing_topic")
        if topic != "command":
            st.caption({"packet":tr("У профілі тесту задайте межу для L₉₅ після корекції базового зсуву. Наприклад, 500 мс – інженерна умова порівняння записів.", "Use the profile limit for baseline-corrected L₉₅. For example, 500 ms is a recording comparison setting."),
                        "gap":tr("Відкрийте «Очікування оновлень на землі». Виберіть застосовну межу з картки місії або введіть власне значення.", "Open Waiting for ground updates. Select an applicable mission limit or enter your own value."),
                        "alert":tr("У розділі SAIL відкрийте індикацію пілота. Зіставте подію та запис екрана пульта.", "Open pilot indication under SAIL. Match the event with the controller screen recording.")}[topic])
            return []
        st.caption(tr("У CSV додайте колонки подій. Один запис на кожну видану команду, мітки у мс на спільній шкалі. Для інших рядків залиште три клітинки порожніми. Команду подано на 10000 мс, режим змінився на 10320 мс – виміряно 320 мс. Якщо виконання не встановлене, залиште кінцеву мітку порожньою.", "Add event columns to the session CSV, one event per issued command, with timestamps in ms on one clock. Leave the three cells empty on other rows. Sent at 10000 ms and mode changed at 10320 ms gives 320 ms. Leave execution blank when unknown."))
        st.code(",".join(COLUMNS))
        st.markdown(f"[EASA · SAIL III MoC OSO 06 · p. 14]({MOC})")
        st.caption(tr("На с. 14 фінального MoC EASA наведено приклад обґрунтованої заявником межі транзакції < 0,5 с. Перенесіть із вашого документа значення та знак межі для тієї самої пари подій.", "In the EASA example the applicant derives a transaction time < 0.5 s. Use the value and comparison sign specified for the same pair of events in your document."))
        reference = st.text_input(tr("Документ, пункт, подія виконання та умови", "Document, section, execution event and scope"),key="cmd_reference")
        documented = st.number_input(tr("Максимум за документом, мс (за наявності)", "Documented maximum, ms (if applicable)"), min_value=0.001,value=None,key="cmd_doc_ms")
        manual = st.number_input(tr("Максимум оператора для порівняння, мс", "Operator comparison maximum, ms"),min_value=0.001,value=None,key="cmd_manual_ms")
        doc_sign = st.selectbox(tr("Знак межі в документі", "Document comparison sign"), ["≤", "<"], key="cmd_doc_sign") if documented is not None else "≤"
        manual_sign = st.selectbox(tr("Знак межі оператора", "Operator comparison sign"), ["≤", "<"], key="cmd_manual_sign") if manual is not None else "≤"
        rationale = st.text_input(tr("Чим обґрунтовано межу оператора для цієї ділянки? (необов’язково)",
                                     "What justifies the operator limit for this segment? (optional)"),
                                  key="cmd_rationale") if manual is not None else ""
        error_ms = st.number_input(tr("Максимальна похибка різниці часових міток, мс",
                                      "Maximum error in the timestamp difference, ms"),
                                   min_value=0.0, value=None, format="%.3f", key="cmd_error_ms_"+digest,
                                   help=tr("Введіть обґрунтовану межу для різниці часу в цьому записі. Якщо вона невідома, залиште поле порожнім.",
                                           "Enter a supported error bound on the time difference for this recording. Leave blank if unknown."))
        confirmed = st.checkbox(tr("Цей CSV містить усі видані команди ділянки, час синхронізовано, виконання визначено за зміною стану борту", "This CSV covers all issued commands for the segment, clocks are aligned and execution is identified by aircraft state change"),key="cmd_scope_"+digest)
        rows = command_rows(frame,ua,confirmed,reference,documented,manual,rationale,error_ms,doc_sign,manual_sign)
        for uk,en,value in rows:
            st.write(f"{tr(uk,en)} · {value}")
        return rows
