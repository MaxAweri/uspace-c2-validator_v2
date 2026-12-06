"""Elapsed time since a ground reception, on the receiver clock."""
from base64 import b64encode, b64decode
from io import BytesIO

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from zone_conditions import KINDS


def ground_wait(frame, settings, ua):
    """Intersect observed inter-arrival intervals and their excess tails with the window."""
    tr = lambda uk, en: uk if ua else en
    times = pd.to_numeric(frame["timestamp_server_ms"], errors="coerce").to_numpy(dtype=float)
    if len(times) < 2 or not np.isfinite(times).all() or times.max() <= times.min():
        return {"error": tr("Потрібні щонайменше дві різні скінченні мітки приймання в мс.",
                            "Supply at least two distinct finite reception timestamps in ms.")}
    order = np.argsort(times, kind="stable")
    origin = float(times[order[0]])
    times = times[order] - origin
    window = settings["window"]
    if window is None:
        start, end = 0., float(times[-1])
    elif any(v is None or not np.isfinite(v) for v in window) or window[1] <= window[0]:
        return {"error": tr("Вкажіть початок і кінець ділянки за годинником приймача.",
                            "Enter the window start and end on the receiver clock.")}
    else:
        start, end = (float(v) * 1000 for v in window)
    threshold = settings["limit_s"]
    if threshold is not None and (not np.isfinite(threshold) or threshold <= 0):
        return {"error": tr("Вкажіть додатну межу в секундах.", "Enter a positive threshold in seconds.")}
    limit = threshold * 1000 if threshold is not None else None
    if "ground_segment_id" in frame:
        segments = frame["ground_segment_id"].iloc[order]
        if segments.isna().any():
            return {"error": tr("Укажіть ground_segment_id у кожному рядку.", "Supply ground_segment_id in every row.")}
        groups = np.split(np.arange(len(times)), np.flatnonzero(segments.to_numpy()[1:] != segments.to_numpy()[:-1]) + 1)
        if len(groups) != segments.nunique():
            return {"error": tr("Перевірте порядок міток та ідентифікатори сеансів реєстратора.",
                                "Check recorder segment identifiers and timestamp order.")}
    else:
        groups = [np.arange(len(times))]
    fresh = settings["fresh"]
    if fresh:
        ids = pd.to_numeric(frame["seq_id"], errors="coerce").iloc[order]
        if ids.isna().any() or not np.isfinite(ids).all() or not (ids % 1 == 0).all():
            return {"error": tr("Для відбору нових повідомлень потрібен цілий послідовний лічильник.",
                                "New-message analysis requires an integer sequence counter.")}
    intervals = []
    coverage = 0.
    longest_wait = longest_excess = 0.
    peak_at = None
    episodes = []
    ignored = 0
    previous_id = None
    for group in groups:
        stamps = times[group]
        resets = stamps
        if fresh:
            group_ids = ids.iloc[group].to_numpy()
            high = np.maximum.accumulate(group_ids)
            advances = np.r_[previous_id is None or group_ids[0] > previous_id, group_ids[1:] > high[:-1]]
            if previous_id is not None:
                advances &= group_ids > previous_id
            previous_id = high[-1] if previous_id is None else max(previous_id, high[-1])
            ignored += int((~advances).sum())
            resets = stamps[advances]
        # Coverage ends at the last recorder event, even when that event is stale.
        for last, following in zip(resets, np.r_[resets[1:], stamps[-1]]):
            left, right = max(start, last), min(end, following)
            if right <= left:
                continue
            age = right - last
            intervals.append((left, right, last))
            coverage += right - left
            if age > longest_wait:
                longest_wait, peak_at = age, right
            if limit is not None:
                tail = max(left, last + limit)
                if right > tail:
                    episodes.append((float(tail), float(right)))
                    longest_excess = max(longest_excess, right - tail)
    total = sum(b-a for a,b in episodes) / 1000
    measured = coverage > 0 and limit is not None
    return dict(origin_ms=origin, window_s=[start / 1000, end / 1000], covered_s=coverage / 1000,
                unknown_s=max(0., end-start-coverage) / 1000, limit_s=threshold, basis=settings["basis"],
                fresh=fresh, ignored_in_file=ignored, peak_s=longest_wait / 1000 if coverage else None,
                peak_at_s=peak_at / 1000 if peak_at is not None else None,
                episodes=[(a/1000,b/1000) for a,b in episodes] if measured else None, count=len(episodes) if measured else None,
                excess_s=total if measured else None, longest_excess_s=longest_excess / 1000 if measured else None,
                percent=total * 100000 / coverage if measured else None,
                plot=wait_plot(intervals, start, end, limit, longest_wait, ua))


def wait_plot(intervals, start, end, limit, peak, ua):
    tr = lambda uk, en: uk if ua else en
    image = Image.new("RGB", (1000, 318), "white")
    pen = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 17)
    except OSError:
        font = ImageFont.truetype("arial.ttf", 17)
    left, top, width, height = 75, 40, 885, 214
    ymax = max(peak, limit or 0, 1.) * 1.08
    x = lambda t: left + round(width * (t-start)/(end-start))
    y = lambda v: top + height - round(height * v/ymax)
    pen.rectangle((left,top,left+width,top+height),fill="#D9D9D9")
    for a,b,_ in intervals:
        pen.rectangle((x(a),top,x(b),top+height),fill="white")
    for v in (0, ymax/2, ymax):
        pen.line((left,y(v),left+width,y(v)),fill="#CAD3DD")
        pen.text((left-5,y(v)),f"{v/1000:.3g}",fill="black",font=font,anchor="rm")
    previous_end = None
    previous_age = 0.
    for a,b,t in intervals:
        if previous_end == a and t == a:
            pen.line((x(a),y(previous_age),x(a),y(0)),fill="#23558A")
        previous_end, previous_age = b, b-t
        pen.line((x(a),y(a-t),x(b),y(b-t)), fill="#23558A",width=2)
        if limit is not None and b-t > limit:
            tail=max(a,t+limit)
            pen.polygon([(x(tail),y(limit)),(x(tail),y(tail-t)),(x(b),y(b-t)),(x(b),y(limit))],fill="#D58080")
    if limit is not None:
        for px in range(left,left+width,14):
            pen.line((px,y(limit),min(px+7,left+width),y(limit)),fill="#923A40",width=2)
    for t in (start,(start+end)/2,end):
        pen.text((x(t),top+height+5),f"{t/1000:g}",fill="black",font=font,anchor="mt")
    pen.text((left,8),tr("Очікування, с","Waiting time (s)"),fill="black",font=font)
    pen.text((left+width/2,296),tr("Час від першого приймання, с","Time since first reception (s)"),fill="black",font=font,anchor="mm")
    output=BytesIO()
    image.save(output,format="PNG")
    return b64encode(output.getvalue()).decode("ascii")


def wait_summary(item, ua):
    if "error" in item:
        return item["error"]
    if item["peak_s"] is None:
        return ("Для цієї ділянки бракує безперервного наземного запису." if ua else
                "Continuous receiver coverage is missing for this window.")

    def number(value):
        text = f"{value:.6g}"
        return text.replace(".", ",") if ua else text

    peak = number(item["peak_s"])
    lines = [f"Найдовше очікування оновлення — {peak} с." if ua else f"Longest wait for an update: {peak} s."]
    if item["limit_s"] is None:
        lines.append("Для оцінки перевищень виберіть межу очікування." if ua else
                     "Select a waiting-time limit to assess exceedances.")
    else:
        limit, excess, share = (number(item[key]) for key in ("limit_s", "excess_s", "percent"))
        count = item["count"]
        lines.append(f"Межа — {limit} с. Кількість перевищень — {count}." if ua else
                     f"Waiting limit: {limit} s. Exceedance count: {count}.")
        lines.append(f"Сумарно понад межу — {excess} с ({share} % оціненого часу)." if ua else
                     f"Total above the limit: {excess} s ({share}% of assessed time).")
    if item["unknown_s"] > 0:
        unknown = number(item["unknown_s"])
        lines.append(f"Без оцінки — {unknown} с ділянки." if ua else f"Unassessed time: {unknown} s.")
    return " ".join(lines)


def wait_rows(item, ua):
    tr = lambda uk, en: uk if ua else en
    if "error" in item:
        return [(tr("Для розрахунку","Needed to calculate"),item["error"])]
    sec=tr("с","s")
    a,b=item["window_s"]
    rows=[(tr("Ділянка за наземним часом","Receiver-clock window"),f"[{a:g}, {b:g}) {sec}"),
          (tr("Оцінено / невідомо","Assessed / unknown"),f"{item['covered_s']:g} / {item['unknown_s']:g} {sec}"),
          (tr("Подія оновлення","Update event"),tr("Новий номер потоку","New stream sequence number") if item["fresh"] else tr("Кожне записане приймання","Each recorded reception"))]
    if item["fresh"]:
        rows.append((tr("Повторні або старі номери в усьому файлі","Duplicate or older sequence numbers in file"),str(item["ignored_in_file"])))
    if item["peak_s"] is not None:
        rows.append((tr("Найдовше очікування / момент за наземним часом","Maximum wait / receiver time"),
                     f"{item['peak_s']:g} {sec} / {item['peak_at_s']:g} {sec}"))
    basis = {"demo":tr("Інженерний приклад","Engineering example"), "manual":tr("Інженерна межа оператора","Operator engineering limit")}.get(item["basis"],item["basis"])
    if item["limit_s"] is None:
        rows.append((tr("Для підрахунку перевищень","To measure exceedances"),tr("Виберіть межу очікування та її підставу.","Select a waiting-time limit and its basis.")))
    else:
        rows.append((tr("Межа та підстава","Limit and basis"),f"{item['limit_s']:g} {sec} · {basis}"))
    if item["count"] is not None:
        rows.extend([(tr("Епізоди понад межу","Episodes over limit"),str(item["count"])),
                     (tr("Сумарно понад межу / частка оціненого часу","Total over limit / share of assessed time"),f"{item['excess_s']:g} {sec} / {item['percent']:.2f} %"),
                     (tr("Найдовше перевищення","Longest excess duration"),f"{item['longest_excess_s']:g} {sec}")])
        if item["episodes"]:
            a,b=max(item["episodes"],key=lambda ab: ab[1]-ab[0])
            rows.append((tr("Межі найдовшого перевищення","Longest exceedance window"),f"[{a:g}, {b:g}) {sec}"))
    return rows


def chart_note(ua):
    return ("Синя лінія — час від останнього оновлення, пунктир — межа, червоне — перевищення, сіре — невідома частина вікна. Між прийманнями одного сегмента реєстратор вважається активним."
            if ua else "Blue shows elapsed time since the last update, dashed line the limit, red the excess and grey unknown coverage. The recorder is assumed active between receptions in each segment.")


def show_wait(item, ua):
    import streamlit as st
    st.subheader("Очікування оновлень на землі" if ua else "Waiting for ground updates")
    st.table(pd.DataFrame(wait_rows(item,ua), columns=("Показник","Значення") if ua else ("Measure","Value")),hide_index=True)
    if "plot" in item:
        st.image(b64decode(item["plot"]),width="stretch")
        st.caption(chart_note(ua))

def wait_settings(panel, zone, digest, ua, has_ids, phase=None):
    import streamlit as st
    tr = lambda uk, en: uk if ua else en
    idx = 0 if ua else 1
    prefix = f"gw_{digest}_"
    limits = {}
    labels = {}
    for entry in zone.get("entries", []):
        mode = entry.get("gap_mode")
        if not entry.get("scope_confirmed") or entry.get("limit_s") is None:
            continue
        if mode == "source" and not (zone.get("zone") and entry["source"] and entry["terms"]):
            continue
        key = "zone_" + entry["kind"]
        limits[key] = (entry["limit_s"], entry["source"] if mode == "source" else mode)
        labels[key] = f"{KINDS[entry['kind']][idx]} · {entry['limit_s']:g} s"
    limits.update(unknown=(None, "unknown"), demo=(1., "demo"), manual=(None, "manual"))
    labels.update(unknown=tr("Поки невідомо", "Unknown"), demo=tr("Інженерний приклад · 1 с", "Engineering example · 1 s"),
                  manual=tr("Ввести свою межу", "Enter a limit"))
    with panel.expander(tr("Очікування оновлень на землі","Waiting for ground updates"),key="gw_panel"):
        key=prefix+"basis"
        if key in st.session_state and st.session_state[key] not in limits:
            st.session_state[key]="unknown"
        mode=st.selectbox(tr("Джерело межі очікування","Waiting-time limit basis"), list(limits), format_func=labels.get,key=key)
        limit,basis=limits[mode]
        if mode=="manual":
            limit=st.number_input(tr("Межа очікування, с","Waiting-time limit (s)"),min_value=0.000001,value=None,format="%.6f",key=prefix+"limit")
            basis=st.text_input(tr("Документ і пункт або умова випробування","Document and section or test condition"),key=prefix+"ref").strip() or "manual"
        fresh=False
        if has_ids:
            fresh=st.checkbox(tr("Рахувати лише нові номери · підтверджую один розгорнутий лічильник без скидань",
                                 "Count only new sequence numbers · I confirm one unwrapped counter without resets"),key=prefix+"fresh")
        scopes={"file":tr("Увесь запис","Full recording"),"segment":tr("Ділянка за наземним часом","Receiver-clock segment")}
        if phase and phase.get("phase_start") is not None and phase.get("phase_end") is not None:
            scopes["phase"]=tr("Оцінювана ділянка з бортового вікна","Assessed segment from onboard window")
        scope_key=prefix+"scope"
        if st.session_state.get(scope_key,"file") not in scopes:
            st.session_state[scope_key]="file"
        scope=st.selectbox(tr("Межі оцінки","Assessment window"),list(scopes),format_func=scopes.get,key=scope_key)
        window=None
        if scope=="segment":
            window=[st.number_input(tr("Початок від першого приймання, с","Start relative to first reception (s)"),value=None,key=prefix+"start"),
                    st.number_input(tr("Кінець від першого приймання, с","End relative to first reception (s)"),value=None,key=prefix+"end")]
        elif scope=="phase":
            offset=st.number_input(tr("Момент першої бортової мітки відносно першого приймання, с",
                                      "Time of first onboard timestamp relative to first reception (s)"),value=None,format="%.6f",key=prefix+"offset")
            window=[phase[k]+offset if offset is not None else None for k in ("phase_start","phase_end")]
        st.caption(tr("За межі 1 с пауза 4 с дає 3 с перевищення. Для відомих розривів роботи реєстратора вкажіть у CSV різні ground_segment_id.",
                      "At a 1 s limit a 4 s gap contributes 3 s over limit. Mark known recorder interruptions with different ground_segment_id values in the CSV."))
    return dict(limit_s=limit,basis=basis,mode=mode,window=window,fresh=fresh)
