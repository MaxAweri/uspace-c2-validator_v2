import json

import pandas as pd
import streamlit as st


STATUS_COLUMNS = ("airLinkStatus", "groundLinkStatus")


def session_report(df, dataset_name, dataset_hash):
    times = pd.to_datetime(df["time"], errors="coerce")
    if len(df) < 2 or times.isna().any() or not times.is_monotonic_increasing:
        raise ValueError("timestamps")
    gaps = times.diff().dt.total_seconds()
    if gaps.iloc[1:].le(0).any():
        raise ValueError("timestamps")

    states = df.loc[:, list(STATUS_COLUMNS)].copy()
    if states.isna().any().any():
        raise ValueError("statuses")
    # Attribute each interval to its starting observation. The final row has no interval.
    states["seconds"] = gaps.shift(-1)
    summary = []
    for (air, ground), group in states.groupby(list(STATUS_COLUMNS), sort=True):
        summary.append({
            "air_status": str(air),
            "ground_status": str(ground),
            "samples": len(group),
            "estimated_seconds": round(float(group["seconds"].sum()), 6),
        })
    return {
        "report_type": "radio_session_observations",
        "dataset_name": dataset_name,
        "dataset_hash": dataset_hash,
        "sample_count": len(df),
        "recorder_start": times.iloc[0].isoformat(),
        "recorder_end": times.iloc[-1].isoformat(),
        "duration_s": (times.iloc[-1] - times.iloc[0]).total_seconds(),
        "median_sampling_interval_s": float(gaps.median()),
        "max_sampling_interval_s": float(gaps.max()),
        "state_duration_method": "attribute_interval_to_starting_observation",
        "states": summary,
        "status": "NOT ASSESSABLE",
        "unavailable": {
            "one_way_packet_latency": "no_paired_packet_timestamps",
            "packet_completeness": "no_packet_sequence_numbers",
            "airborne_availability": "flight_phase_boundaries_unknown",
        },
    }


def show_radio_session(df, dataset_name, dataset_hash, lang_code):
    ua = lang_code == "ua"
    st.header("Журнал радіолінії" if ua else "Radio link session")
    try:
        report = session_report(df, dataset_name, dataset_hash)
    except ValueError as exc:
        if exc.args == ("statuses",):
            st.error("Пропущено стан борту або землі." if ua else "Missing air or ground status.")
        else:
            st.error("Потрібні щонайменше дві коректні мітки часу в порядку зростання."
                     if ua else "At least two valid, strictly increasing timestamps are required.")
        return

    st.write(f"{report['recorder_start']} — {report['recorder_end']}")
    count, duration, largest_gap = st.columns(3)
    count.metric("Записи" if ua else "Records", report["sample_count"])
    duration.metric("Тривалість запису, с" if ua else "Recording duration, s", report["duration_s"])
    largest_gap.metric("Найбільша пауза запису, с" if ua else "Longest recording gap, s",
                       report["max_sampling_interval_s"])
    table = pd.DataFrame(report["states"])
    table.columns = (["Стан борту", "Стан землі", "Записи", "Оцінена тривалість, с"] if ua else
                     ["Air status", "Ground status", "Records", "Estimated duration, s"])
    st.table(table)
    st.caption("Кожен інтервал віднесено до стану на його початку. Пауза між записами "
               "не встановлює тривалість розриву зв’язку."
               if ua else "Each interval is attributed to its starting state. A gap in the recording "
               "does not establish a link outage.")
    st.info("NOT ASSESSABLE · Для пакетної оцінки C2 бракує парних часових міток та номерів "
            "пакетів. Межі повітряної фази невідомі."
            if ua else "NOT ASSESSABLE · Packet timestamps and sequence numbers are unavailable. "
            "The airborne interval is unknown.")
    st.download_button(
        "Завантажити звіт сеансу (JSON)" if ua else "Download session report (JSON)",
        data=json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"radio_session_{dataset_hash}.json", mime="application/json",
    )
