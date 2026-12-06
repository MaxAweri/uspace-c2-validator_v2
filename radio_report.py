import json

import numpy as np
import pandas as pd
import streamlit as st
from config import RESEARCH_WEIGHTS, TOOL_VERSION


STATUS_COLUMNS = ("airLinkStatus", "groundLinkStatus")


def show_recording_help(ua):
    with st.expander("Як підготувати дані для перевірки?" if ua else "How do I collect the missing evidence?"):
        st.markdown(
            """**Betaflight**

1. У Betaflight App відкрийте **Blackbox**. Виберіть носій, який має ваш польотний контролер: **Flash** — вбудована пам’ять плати, **SD** — карта в контролері. Збережіть налаштування. У режимі **NORMAL** запис починається під час армування; саме підключення USB не створює польотного запису.
2. Після короткого контрольного сеансу збережіть оригінал із вкладки Blackbox або скопіюйте файл з папки `LOG` карти. Декодуйте один сеанс через **blackbox_decode** з часом у мікросекундах.
3. Для першого сеансу приклад команди — `blackbox_decode --index 1 --unit-frame-time us flight.bbl`. Підставте назву свого файлу та номер потрібного сеансу. Виберіть основний CSV з `loopIteration` і `time (us)`. Залиште штатні заголовки й додаткові колонки.
4. До місії перевірте короткий CSV: щонайменше два рядки, час строго зростає. Для приймання команд знайдіть `rxSignalReceived` і `rxFlightChannelsValid` зі значеннями 0 або 1. За відсутності поля висновок про цей стан залишиться відкритим. `loopIteration` рахує цикли контролера; для повноти послідовності радіопакетів потрібен лічильник повідомлень.

[Betaflight · Blackbox](https://betaflight.com/docs/wiki/guides/current/Black-Box-logging-and-usage) · [blackbox_decode](https://github.com/betaflight/blackbox-tools)

**INAV**

1. В INAV Configurator увімкніть функцію **BLACKBOX**, якщо її показує ваша версія. Виберіть носій контролера. Для плати з флешпам’яттю у CLI перевірте `get blackbox_device`; значення для вбудованої пам’яті — `SPIFLASH`, для підтримуваної карти — `SDCARD`. Збережіть вибір.
2. Зробіть короткий запис, вивантажте його з плати або карти та відкрийте в INAV Blackbox Explorer. Декодуйте один сеанс через **blackbox_decode з проєкту INAV**. У файлі є заголовок з описом полів і кадри різних типів: основні кадри містять час та номер циклу, а кадри S — стани приймача.
3. Для першого сеансу приклад команди — `blackbox_decode --index 1 --unit-frame-time us flight.bbl`. Підставте назву свого файлу та номер потрібного сеансу. Виберіть основний CSV з `loopIteration` і `time (us)`. Залиште штатні заголовки й додаткові колонки.
4. До місії перевірте короткий CSV: щонайменше два рядки, час строго зростає. Для приймання команд знайдіть `rxSignalReceived` і `rxFlightChannelsValid` зі значеннями 0 або 1. За відсутності поля висновок про цей стан залишиться відкритим. `loopIteration` рахує цикли контролера; для повноти послідовності радіопакетів потрібен лічильник повідомлень.

[INAV · Blackbox](https://github.com/iNavFlight/inav/blob/master/docs/Blackbox.md) · [INAV · blackbox_decode](https://github.com/iNavFlight/blackbox-tools)

**ArduPilot · Mission Planner**

1. У параметрах Mission Planner перевірте **LOG_BACKEND_TYPE** (куди записувати) та **LOG_BITMASK** (що записувати). Для файлового запису на SD має бути вибраний файловий backend. За типової конфігурації бортовий запис починається при першому армуванні.
2. У **DataFlash Logs → Download DataFlash Log Via MAVLink** збережіть бортовий **.BIN**. Окремо збережіть наземний **.tlog** того самого підключення. У BIN записи **FMT** описують структуру типів повідомлень; наприклад, **RCIN** містить бортовий час **TimeUS** і значення вхідних каналів **C1, C2, …**.
3. **Що містить штатний експорт.** У CSV одного типу `RCIN` з DataFlash перевірте `TimeUS` (мкс від запуску борту) та `C1`, `C2` (значення каналів). Для `.tlog` приклад перегляду одного потоку: `mavlogdump.py --format csv --types GLOBAL_POSITION_INT --source-system 1 --source-component 1 flight.tlog`. Підставте ID борту й компонента. Заголовок містить `timestamp` (час наземного запису в секундах) і `GLOBAL_POSITION_INT.time_boot_ms` (час на борту в мс).
4. **Що завантажити у валідатор.** Ці штатні експорти збережіть як першоджерела. Для пакетного аналізу потрібен окремий CSV: `timestamp_board_ms,timestamp_server_ms,seq_id`. Зіставте те саме повідомлення, переведіть наземний час у мс і збережіть справжній номер пакета. `time_boot_ms` у повідомленні позиції описує час даних; для оцінки фізичної затримки передавання потрібна відома мітка відправлення. Звичайний CSV цього типу з mavlogdump не містить номера пакета. Номер рядка не підходить. Без придатної пари міток або номера збережіть оригінал і позначте прогалину.

[pymavlink · mavlogdump](https://github.com/ArduPilot/pymavlink/blob/master/tools/mavlogdump.py) · [ArduPilot · DataFlash](https://ardupilot.org/copter/docs/common-downloading-and-analyzing-data-logs-in-mission-planner.html) · [RCIN](https://ardupilot.org/copter/docs/logmessages.html#rcin) · [Mission Planner · TLOG](https://ardupilot.org/planner/docs/mission-planner-telemetry-logs.html)"""
            if ua else
            """**Betaflight**

1. In Betaflight App open **Blackbox** and select the storage fitted to the flight controller: **Flash** is onboard memory and **SD** is the card in the controller. Save the settings. **NORMAL** recording starts at arming; connecting USB alone does not create a flight recording.
2. After a short check session, download the original from Blackbox or copy the file from the card’s `LOG` directory. Decode one session with **blackbox_decode** using microsecond timestamps.
3. For the first session, use `blackbox_decode --index 1 --unit-frame-time us flight.bbl`. Substitute your filename and session index. Select the main CSV containing `loopIteration` and `time (us)`. Keep the original headers and extra columns.
4. Check a short CSV before the mission: at least two rows with strictly increasing timestamps. For command reception look for `rxSignalReceived` and `rxFlightChannelsValid` with values 0 or 1. A missing field leaves that observation open. `loopIteration` counts controller loops; packet sequence completeness requires a message counter.

[Betaflight · Blackbox](https://betaflight.com/docs/wiki/guides/current/Black-Box-logging-and-usage) · [blackbox_decode](https://github.com/betaflight/blackbox-tools)

**INAV**

1. In INAV Configurator enable **BLACKBOX** if your version exposes this feature switch. Select the controller’s storage. In the CLI, inspect `get blackbox_device`; use `SPIFLASH` for onboard flash or `SDCARD` for a supported card. Save the choice.
2. Make a short recording, retrieve it from the controller or card and open it in INAV Blackbox Explorer. Decode one session with **blackbox_decode from the INAV project**. The file has a field-definition header and several frame types: main frames include time and loop index, while S frames carry receiver states.
3. For the first session, use `blackbox_decode --index 1 --unit-frame-time us flight.bbl`. Substitute your filename and session index. Select the main CSV containing `loopIteration` and `time (us)`. Keep the original headers and extra columns.
4. Check a short CSV before the mission: at least two rows with strictly increasing timestamps. For command reception look for `rxSignalReceived` and `rxFlightChannelsValid` with values 0 or 1. A missing field leaves that observation open. `loopIteration` counts controller loops; packet sequence completeness requires a message counter.

[INAV · Blackbox](https://github.com/iNavFlight/inav/blob/master/docs/Blackbox.md) · [INAV · blackbox_decode](https://github.com/iNavFlight/blackbox-tools)

**ArduPilot · Mission Planner**

1. In Mission Planner parameters, check **LOG_BACKEND_TYPE** (storage destination) and **LOG_BITMASK** (what to record). For SD file logging, select the file backend. By default onboard logging starts at first arming.
2. Under **DataFlash Logs → Download DataFlash Log Via MAVLink**, save the onboard **.BIN**. Keep the ground **.tlog** from the same connection separately. In the BIN, **FMT** records describe the message layouts; for example, **RCIN** contains onboard **TimeUS** and input channel values **C1, C2, …**.
3. **What the standard export contains.** For a single-type DataFlash `RCIN` CSV check `TimeUS` (microseconds since onboard startup) and `C1`, `C2` (channel values). To inspect a single stream in a `.tlog`, use `mavlogdump.py --format csv --types GLOBAL_POSITION_INT --source-system 1 --source-component 1 flight.tlog`. Substitute your system and component IDs. The header includes `timestamp` (ground recording time in seconds) and `GLOBAL_POSITION_INT.time_boot_ms` (onboard time in milliseconds).
4. **What to upload.** Retain these standard exports as sources. Packet analysis requires a separate CSV: `timestamp_board_ms,timestamp_server_ms,seq_id`. Match the same message, convert ground time to milliseconds and preserve the actual packet sequence number. Position message `time_boot_ms` dates the data; physical transmission delay requires a known send timestamp. The ordinary mavlogdump CSV for this type omits packet sequence numbers. A row index cannot supply them. If a suitable timestamp pair or sequence number is missing, keep the original and record the evidence gap.

[pymavlink · mavlogdump](https://github.com/ArduPilot/pymavlink/blob/master/tools/mavlogdump.py) · [ArduPilot · DataFlash](https://ardupilot.org/copter/docs/common-downloading-and-analyzing-data-logs-in-mission-planner.html) · [RCIN](https://ardupilot.org/copter/docs/logmessages.html#rcin) · [Mission Planner · TLOG](https://ardupilot.org/planner/docs/mission-planner-telemetry-logs.html)"""
        )
        st.markdown(
            """**Як записати телеметрію на землі?**

**Якщо у вас Betaflight і пульт з EdgeTX.** Переконайтеся, що на пульті оновлюються значення датчиків. У налаштуваннях моделі відкрийте **Special Functions**, призначте **SD Logs** на перемикач і виберіть інтервал запису. Увімкніть перемикач перед тестом, вимкніть після нього й скопіюйте CSV з папки `LOGS` на SD-карті пульта. Він показує, що бачив оператор у моменти опитування. Навіть за інтервалу 0,1 с час рядка означає момент запису показів. Для визначення часу отримання кожного повідомлення потрібен реєстратор пакетів. [EdgeTX · SD Logs](https://manual.edgetx.org/color-radios/model-settings/special-functions)

**Якщо наземний модуль передає телеметрію на комп’ютер через UDP.** Це варіант для вимірювання до входу комп’ютера. Перед тестом уточніть у документації модуля порт і формат повідомлень. У Wireshark виберіть мережевий інтерфейс, до якого підключено модуль, і почніть запис. Переконайтеся, що видно вхідні пакети від модуля на потрібний порт. Після тесту зупиніть запис і збережіть `.pcapng`. У меню **View → Time Display Format → Seconds Since Epoch** можна побачити час захоплення пакета. Для `timestamp_server_ms` помножте це значення на 1000. [Wireshark · часові мітки](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkTimeFormatsSection.html)

**Як зібрати один CSV для валідатора**

1. Виберіть один сеанс, джерело й напрямок «борт → земля». Перевірте на кількох повідомленнях, що протокол дозволяє прочитати номер повідомлення. Бортовий час відправлення візьміть із самого повідомлення або з бортового журналу передавання, де є той самий номер.
2. Зіставте записи за номером повідомлення в межах цього потоку. Наприклад, якщо борт відправив №42 у 12500 мс, а наземний реєстратор зафіксував саме №42 у 12538 мс за узгодженим годинником, рядок CSV буде `12500,12538,42` під заголовком `timestamp_board_ms,timestamp_server_ms,seq_id`. Це умовний приклад. Збережіть пропуски номерів. Якщо лічильник повторюється, використовуйте однозначну ділянку або врахуйте перехід через його межу. У MAVLink лічильник спільний для різних типів повідомлень одного каналу. [MAVLink · нумерація пакетів](https://mavlink.io/en/guide/packet_loss.html)
3. Якщо маєте лише Blackbox і звичайний CSV пульта, збіг часу чи значення датчика не ідентифікує пакет. Для такого сеансу залиште затримку невизначеною. Для наступного тесту оберіть режим або реєстратор, який зберігає номери повідомлень і часові мітки на обох кінцях.

Абсолютна одностороння затримка потребує відомої похибки синхронізації годинників. Валідатор показує P95 після корекції базового зсуву. Для оцінки саме в повітрі збережіть також підтверджені час зльоту й посадки та їхню часову шкалу."""
            if ua else
            """**How do I record telemetry on the ground?**

**Betaflight with an EdgeTX radio.** First check that sensor values update on the radio. In the model settings, open **Special Functions**, assign **SD Logs** to a switch and select a logging interval. Turn it on before the test, turn it off afterwards and copy the CSV from the radio SD card’s `LOGS` folder. Each row records the sensor values visible at a sampling instant. Even at a 0.1 s interval, a row timestamp is a sampling time. Individual message arrival times require a packet recorder. [EdgeTX · SD Logs](https://manual.edgetx.org/color-radios/model-settings/special-functions)

**Ground module forwarding telemetry to a computer over UDP.** This measures arrival at the computer. Check the module documentation for its port and message format. In Wireshark select the network interface connected to the module and start a capture. Verify that incoming packets from the module appear on the expected port. After the test, stop and save the `.pcapng`. Select **View → Time Display Format → Seconds Since Epoch** to view packet capture times. Multiply by 1000 for `timestamp_server_ms`. [Wireshark · timestamps](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkTimeFormatsSection.html)

**How to prepare one CSV for the validator**

1. Select one session, source and direction (air to ground). Check several messages to confirm that their sequence numbers can be decoded. Obtain the onboard send time from the message itself or from an onboard transmit log containing the same message number.
2. Match records by message number within that stream. For example, if the board sent message 42 at 12500 ms and the ground recorder captured that message at 12538 ms on an aligned clock, the CSV row is `12500,12538,42` under `timestamp_board_ms,timestamp_server_ms,seq_id`. These are illustrative values. Preserve gaps. If the counter repeats, use an unambiguous segment or account for wraparound. MAVLink shares the sequence counter across message types on a channel. [MAVLink · packet numbering](https://mavlink.io/en/guide/packet_loss.html)
3. With only Blackbox and a standard radio CSV, similar timestamps or sensor values cannot identify individual packets. Leave delay unassessed for that session. For another test, select a logging mode or recorder that preserves message numbers and timestamps at both ends.

Absolute one-way delay requires a known clock alignment uncertainty. The validator reports P95 after baseline correction. For an airborne assessment, also keep confirmed take-off and landing times and their time reference."""
        )


def recording_positions(frame):
    if not {"lat", "lon"}.issubset(frame.columns):
        return pd.DataFrame(columns=["lat", "lon"])
    positions = frame[["lat", "lon"]].apply(pd.to_numeric, errors="coerce")
    return positions[positions.lat.between(-90, 90) & positions.lon.between(-180, 180)]


def radio_plot_data(times, states):
    """Equal elapsed-time bins. Attribute each interval to its starting label."""
    seconds = (times - times.iloc[0]).dt.total_seconds().to_numpy()
    gaps = np.diff(seconds)
    different = states["airLinkStatus"].ne(states["groundLinkStatus"]).to_numpy()[:-1]
    cumulative = np.r_[0.0, np.cumsum(gaps * different)]
    edges = np.linspace(0, seconds[-1], min(120, len(gaps)) + 1)
    duration_by_bin = np.diff(np.interp(edges, seconds, cumulative))
    # A gap is plotted at the end of its observed interval, including the last sample.
    bins = np.searchsorted(edges[1:-1], seconds[1:], side="right")
    peak = np.zeros(len(edges) - 1)
    np.maximum.at(peak, bins, gaps)
    return dict(edges_s=edges.tolist(),
                different_pct=np.clip(100 * duration_by_bin / np.diff(edges), 0, 100).tolist(),
                max_gap_s=[float(x) if x > 0 else None for x in peak],
                different_runs=int(np.count_nonzero(different & ~np.r_[False, different[:-1]])),
                different_seconds=float(cumulative[-1]))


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
        "radio_plot": radio_plot_data(times, states),
        "state_duration_method": "attribute_interval_to_starting_observation",
        "states": summary,
        "status": "NOT ASSESSABLE",
        "unavailable": {
            "one_way_packet_latency": "no_paired_packet_timestamps",
            "packet_completeness": "no_packet_sequence_numbers",
            "airborne_availability": "flight_phase_boundaries_unknown",
        },
    }


def calculate_radio_session(df, dataset_name, context, seed):
    report = session_report(df, dataset_name, context["recording"]["dataset_hash"])
    positions = recording_positions(df)
    if not positions.empty:
        report["positions"] = positions.to_numpy().tolist()
    report["tool_version"] = TOOL_VERSION
    report["evidence_context"] = context
    weights = RESEARCH_WEIGHTS
    report["packet_model"] = {"weights": dict(zip(("A", "C", "L", "I"), weights)),
                              "index_pct": None, "status": "NOT ASSESSABLE"}

    # Sample observed 60-second windows uniformly in elapsed time. Integrating
    # the step function preserves the irregular spacing of the recorder.
    window_s = 60
    mc = {"method": "uniform_observed_time_windows", "window_s": window_s, "seed": seed,
          "samples": 0, "metric": "pct_time_both_statuses_track"}
    report["radio_monte_carlo"] = mc
    if report["duration_s"] <= window_s:
        mc["unavailable"] = "recording_too_short"
        return report
    states = df.loc[:, list(STATUS_COLUMNS)]
    if not states.isin(["init", "track"]).all().all():
        mc["unavailable"] = "unsupported_status_labels"
        return report
    times = pd.to_datetime(df["time"])
    seconds = (times - times.iloc[0]).dt.total_seconds().to_numpy()
    tracked = states.eq("track").all(axis=1).to_numpy()
    accumulated = np.r_[0.0, np.cumsum(np.diff(seconds) * tracked[:-1])]
    starts = np.random.default_rng(seed).uniform(0, seconds[-1] - window_s, size=1000)
    tracked_seconds = np.interp(starts + window_s, seconds, accumulated) - np.interp(starts, seconds, accumulated)
    samples = np.clip(100 * tracked_seconds / window_s, 0, 100)
    counts, edges = np.histogram(samples, bins=np.linspace(0, 100, 11))
    mc.update(samples=len(samples), median_pct=float(np.median(samples)), bin_edges_pct=edges.tolist(),
              window_counts=counts.tolist())
    return report


def show_weights(weights, ua):
    labels = (("Отримані пакети", "Безперервність запису", "Затримка", "Повнота послідовності")
              if ua else ("Received packets", "Recording continuity", "Delay", "Sequence completeness"))
    st.markdown("**Ваги пакетної моделі C2**" if ua else "**C2 packet model weights**")
    st.write(" · ".join(f"{label} {weight:.0%}" for label, weight in zip(labels, weights)))


def radio_scope(report, ua):
    n, duration = report["sample_count"], report["duration_s"]
    return (f"{n} спостережень за {duration:g} с. Можна оцінити час у зареєстрованих станах борту та землі. Для P95 затримки потрібні парні часові мітки повідомлень, для повноти послідовності — їхні номери."
            if ua else f"{n} observations over {duration:g} s. The recorded air and ground states support time-in-state estimates. Delay P95 needs paired message timestamps and sequence completeness needs message numbers.")


def sampling_check_text(check, ua):
    limit = check["limit_s"]
    unit = "с" if ua else "s"
    bound = f"≤ {limit:g} {unit}" if limit is not None else ("межу не задано" if ua else "limit missing")
    if check["mode"] == "custom":
        source = ("Межа оператора" if ua else "Operator limit") + " · " + (check["reference"] or ("вкажіть підставу" if ua else "supply the basis"))
    else:
        source = "Навчальний інженерний критерій" if ua else "Illustrative engineering criterion"
    return f"{check['verdict']} · {check['measured_s']:g} {unit} ({bound}). {source}."


def show_radio_session(df, report, ua):
    if check := report.get("sampling_check"):
        st.write(("Найдовший інтервал реєстрації станів · " if ua else "Longest status sampling interval · ") + sampling_check_text(check, ua))
    st.header("Результат за журналом радіолінії" if ua else "Radio recording assessment")
    st.text(report["dataset_name"])
    st.info(radio_scope(report, ua))
    show_weights(report["packet_model"]["weights"].values(), ua)
    st.caption("Для зваженого індексу та його симуляції виберіть у тому самому полі пакетний CSV з парними мітками часу й номерами пакетів."
               if ua else "For the weighted index and its simulation, select a packet CSV in the same upload field with paired timestamps and sequence numbers.")
    observations, simulation = st.tabs(["Спостереження" if ua else "Observations",
                                        "Монте-Карло · радіостани" if ua else "Monte Carlo · radio states"])
    with simulation:
        mc = report["radio_monte_carlo"]
        if mc["samples"]:
            st.write(("1 000 випадкових 60-секундних вікон із цього запису. Для кожного оцінено частку часу, коли "
                      "обидві сторони мали стан track. Вікна можуть перетинатися. Результат описує період запису."
                      if ua else "1,000 random 60-second windows sampled from this recording. Each estimates the share "
                      "of time both sides reported track. Windows may overlap. The result describes the recorded session."))
            st.metric("Медіанна частка часу track/track" if ua else "Median share of time in track/track",
                      f"{mc['median_pct']:.1f}%")
            st.caption((f"Початкове число генератора (seed) — {mc['seed']}. Стан у проміжку між записами приймаємо рівним останньому спостереженому."
                        if ua else f"Random seed — {mc['seed']}. Between samples, the last observed state is held constant."))
            bins = mc["bin_edges_pct"]
            histogram = pd.Series(mc["window_counts"], index=[f"{a:g}–{b:g}%" for a, b in zip(bins, bins[1:])])
            st.bar_chart(histogram, sort=False, x_label="Частка часу track/track" if ua else "Share of time in track/track",
                         y_label="Кількість вікон" if ua else "Windows")
        elif mc["unavailable"] == "recording_too_short":
            st.info("Потрібен запис довший за 60 с." if ua else "A recording longer than 60 s is required.")
        else:
            st.info("Для цієї моделі підтримуються стани init і track." if ua else "This model supports init and track labels.")
    with observations:
        show_observations(df, report, ua)
    show_recording_help(ua)
    st.download_button(
        "Завантажити звіт сеансу (JSON)" if ua else "Download session report (JSON)",
        data=json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"radio_session_{report['dataset_hash']}.json", mime="application/json",
    )


def show_observations(df, report, ua):
    st.write(f"{report['recorder_start']} — {report['recorder_end']}")
    count, duration, largest_gap = st.columns(3)
    count.metric("Записи" if ua else "Records", report["sample_count"])
    duration.metric("Тривалість запису, с" if ua else "Recording duration, s", report["duration_s"])
    largest_gap.metric("Найбільша пауза запису, с" if ua else "Longest recording gap, s",
                       report["max_sampling_interval_s"])
    times = pd.to_datetime(df["time"])
    gaps = pd.Series(times.diff().dt.total_seconds().to_numpy(), index=pd.DatetimeIndex(times)).iloc[1:]
    st.line_chart(gaps, x_label="Час запису" if ua else "Recorder time",
                  y_label="Інтервал між записами, с" if ua else "Time between records (s)")
    table = pd.DataFrame(report["states"])
    table.columns = (["Стан борту", "Стан землі", "Записи", "Оцінена тривалість, с"] if ua else
                     ["Air status", "Ground status", "Records", "Estimated duration, s"])
    st.table(table)
    timing = report.get("radio_plot")
    if timing:
        edges = np.asarray(timing["edges_s"])
        chart = pd.DataFrame({"s": (edges[:-1]+edges[1:])/2, "%": timing["different_pct"]})
        st.bar_chart(chart, x="s", y="%", x_label="Час від початку запису, с" if ua else "Elapsed recorder time (s)",
                     y_label="Час із різними позначками, %" if ua else "Time with different labels (%)")
    st.caption("Кожен інтервал віднесено до стану на його початку. Пауза між записами "
               "не встановлює тривалість розриву зв’язку."
               if ua else "Each interval is attributed to its starting state. A gap in the recording "
               "does not establish a link outage.")
    st.info("Файл прийнято як журнал станів радіолінії. Таблиця показує спостереження за час запису. "
            "Для пакетної оцінки потрібні парні мітки часу й номери пакетів, для оцінки в повітрі — "
            "підтверджені межі польоту (NOT ASSESSABLE)."
            if ua else "File accepted as a radio status log. The table shows observations during the recording. "
            "Packet assessment needs paired timestamps and sequence numbers. Airborne assessment needs "
            "confirmed flight boundaries (NOT ASSESSABLE).")
