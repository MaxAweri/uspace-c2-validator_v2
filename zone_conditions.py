"""Operator-selected local conditions, with a source for each concrete provision."""
from report_language import verdict_text
import streamlit as st

RULE = "https://eur-lex.europa.eu/eli/reg_impl/2021/664/2026-02-22/eng"
KINDS = {
    "capability": ("Можливості та характеристики БАС", "UAS capabilities and performance"),
    "service": ("Характеристики сервісу U-space", "U-space service performance"),
    "operating": ("Операційні умови, погода або процедури", "Operational conditions, weather or procedures"),
    "airspace": ("Межі, постійні або тимчасові обмеження простору", "Airspace limits, permanent or temporary restrictions"),
    "weather_service": ("Додатковий сервіс погоди", "Additional weather service"),
    "conformance": ("Додатковий моніторинг відповідності авторизації", "Additional conformance monitoring service"),
    "other": ("Інша опублікована умова", "Other published condition"),
}


GAP_MODES = {
    "source": ("Межа з документа для цієї операції", "Limit from the applicable document"),
    "unknown": ("Межу не визначено", "Limit unspecified"),
    "manual": ("Власна інженерна межа", "Custom engineering limit"),
}


def zone_card(panel, ua, uploaded):
    i = 0 if ua else 1
    with panel.expander(("Опубліковані умови зони U-space", "Published U-space zone conditions")[i], key="zone_panel"):
        st.caption(("Мережеву ідентифікацію, геоінформування, польотну авторизацію та інформацію про рух передбачає ст. 3(2). Нижче виберіть місцеві умови з публікації для вашої зони.",
                    "Article 3(2) covers network identification, geo-awareness, flight authorisation and traffic information. Select local conditions from the publication for your zone.")[i])
        st.markdown(f"[EU 2021/664 · Art. 3–6]({RULE})")
        kinds = st.multiselect(("Які умови знайшов оператор?", "Which conditions did the operator find?")[i],
                               KINDS, format_func=lambda k: KINDS[k][i], key="zone_kinds")
        if not kinds:
            return {}
        zone = st.text_input(("Назва зони та дата операції","Zone name and operation date")[i],key="zone_location")
        entries = []
        for k in kinds:
            with st.container(border=True):
                st.write(KINDS[k][i])
                terms = st.text_area(("Вимога, адресат, умови застосування","Provision, addressee and applicability")[i],key="zone_terms_"+k)
                ref = st.text_input(("Офіційне джерело · пункт, редакція, дата дії","Official source · section, version and effective date")[i],key="zone_ref_"+k)
                entry = dict(kind=k, terms=terms.strip(), source=ref.strip())
                if k in ("capability","operating","other") and st.checkbox(
                        ("Перевірити максимальну паузу між прийманнями на землі",
                         "Check the maximum ground reception gap")[i], key="zone_gap_enabled_"+k):
                    mode_key = "zone_gap_mode_" + k
                    if st.session_state.get(mode_key) == "demo":
                        st.session_state[mode_key] = "unknown"
                    mode = st.selectbox(("Джерело межі паузи","Gap limit basis")[i], GAP_MODES,
                                        format_func=lambda code: GAP_MODES[code][i],key=mode_key)
                    st.caption(("Пауза – час між двома послідовними прийманнями обраного потоку на землі. Зазначте межу з публікації для цієї зони або оберіть власну інженерну межу. Ст. 8(3) стосується частоти сервісу мережевої ідентифікації.",
                                "A gap is the time between successive ground receptions in the selected stream. Enter the limit published for this zone or select a custom engineering limit. Article 8(3) concerns network identification service update frequency.")[i])
                    st.markdown(f"[EU 2021/664 · Art. 8(3)]({RULE})")
                    entry["gap_mode"] = mode
                    entry["limit_s"] = None if mode == "unknown" else st.number_input(("Межа паузи, с","Gap limit, s")[i],min_value=0.000001,value=None,format="%.6f",key=("zone_manual_limit_" if mode=="manual" else "zone_limit_")+k)
                    if uploaded is not None:
                        import hashlib
                        digest = hashlib.sha256(uploaded.getbuffer()).hexdigest()
                        entry["scope_confirmed"] = st.checkbox(
                            ("Підтверджую: цей CSV охоплює потрібний потік, точку приймання й ділянку",
                             "I confirm this CSV covers the specified stream, receiver and segment")[i],
                            key="zone_match_"+k+"_"+digest)
                entries.append(entry)
        return dict(zone=zone,entries=entries,framework=RULE)


def zone_rows(context, ua):
    rows = [("Зона й дата за даними оператора", "Zone and date supplied by operator", context["zone"])]
    for entry in context["entries"]:
        uk,en = KINDS[entry["kind"]]
        rows.append((uk,en,entry["terms"] or ("Потрібен текст умови" if ua else "Provision needed")))
        rows.append(("Джерело · "+uk,"Source · "+en,entry["source"] or ("Потрібне офіційне джерело" if ua else "Official source needed")))
        if "gap_mode" in entry:
            rows.append(("Походження межі паузи","Gap limit basis",GAP_MODES[entry["gap_mode"]][0 if ua else 1]))
        if entry.get("limit_s") is not None:
            rows.append(("Вибрана гранична пауза, с","Selected maximum gap, s",str(entry["limit_s"])))
    return rows


def compare_gap(context, measured, ua):
    rows = []
    for e in context.get("entries", []):
        if "limit_s" not in e:
            continue
        mode = e.get("gap_mode","source")
        basis = e["source"] if mode == "source" else GAP_MODES[mode][0 if ua else 1]
        ready = all((mode != "source" or (context.get("zone","").strip() and e["source"] and e["terms"]), e.get("scope_confirmed"),
                     e["limit_s"] is not None, measured is not None))
        label = KINDS[e["kind"]][0 if ua else 1]
        if ready:
            verdict = ("PASS" if measured <= e["limit_s"] else "FAIL")
            value = f"{verdict_text(verdict, ua)} · {measured:g} s / max {e['limit_s']:g} s · {basis}"
        elif mode != "source":
            value = ("Вкажіть межу, підтвердьте охоплення CSV й виміряйте паузу." if ua else "Enter the limit, confirm CSV scope and measure the gap.")
        else:
            value = ("Для порівняння вкажіть зону й дату, умову, джерело та межу; потрібні виміряна пауза й підтверджене охоплення CSV." if ua else
                     "Comparison needs a zone and date, provision, source, limit, measured gap and confirmed CSV scope.")
        rows.append((label,value))
    return rows
