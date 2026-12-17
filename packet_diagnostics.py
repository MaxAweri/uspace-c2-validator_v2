"""Diagnostics of observed packet timing. All thresholds refer to excess delay."""
import numpy as np


def delay_extremes(delays, ids, board_ms):
    values = np.asarray(delays, dtype=float)
    times = np.asarray(board_ms, dtype=float)
    index = int(values.argmax())
    peak = float(values[index])
    q95, q99 = np.percentile(values, [95, 99])
    return dict(l_p95_ms=float(q95), l_p99_ms=float(q99), max_delay_ms=peak,
                first_max_seq=int(np.asarray(ids)[index]),
                first_max_elapsed_s=float(times[index] - times[0]) / 1000,
                max_count=int(np.count_nonzero(values == peak)))


def delay_advice(item, gap, ua):
    above = item["count"]
    if not above:
        return ("Усі зареєстровані затримки в межах заданого значення. Перевірте також інтервали між прийманнями."
                if ua else "All recorded delays are within the limit. Check the reception gaps as well.")
    passed = item["l_p95_ms"] <= item["threshold_ms"]
    if ua:
        verdict = "виконано" if passed else "не виконано"
        return (f"Критерій для L₉₅ {verdict}. Кількість окремих перевищень становить {above} із {item['n']}. "
                f"Найдовше очікування оновлення тривало {gap:g} с. Перевірте, чи допустима така пауза під час маневру.")
    verdict = "met" if passed else "exceeded"
    return (f"L₉₅ limit {verdict}. {above} of {item['n']} messages exceeded the limit individually. "
            f"Check whether the longest reception gap of {gap:g} s is acceptable for the manoeuvre.")


def event_note(ua):
    return ("Кількість перевищень описує окремі записані повідомлення. Щоб перевірити критерій затримки, програма порівнює з межею значення L₉₅. За однакової довжини серій вказано першу."
            if ua else "The count covers individual recorded messages. The delay verdict compares L₉₅ with the limit. The first longest run is shown in a tie.")


def corrected_delays(raw, baseline=None):
    baseline = float(np.percentile(raw, 5)) if baseline is None else float(baseline)
    return np.maximum(np.asarray(raw, dtype=float) - baseline, 1.0), baseline


def exceedances(delays, ids, threshold, sequence_known):
    """A missing sequence number breaks a run. Ties retain the first run."""
    above = np.asarray(delays) > threshold
    n = len(above)
    count = int(np.count_nonzero(above))
    longest = start_id = end_id = None
    if sequence_known:
        longest = 0
        indices = np.flatnonzero(above)
        if len(indices):
            # Group only observed adjacent rows with consecutive counters.
            counters = np.asarray(ids)[indices]
            breaks = np.flatnonzero((np.diff(indices) != 1) | (np.diff(counters) != 1)) + 1
            starts = np.r_[0, breaks]
            lengths = np.diff(np.r_[starts, len(indices)])
            best = int(np.argmax(lengths))
            longest = int(lengths[best])
            start_id = int(counters[starts[best]])
            end_id = int(counters[starts[best] + longest - 1])
    return dict(n=n, threshold_ms=float(threshold), count=count, fraction=count / n,
                longest_run=longest, first_seq=start_id, last_seq=end_id)


def compare_phases(frame, windows, threshold, sequence_known):
    """Half-open elapsed onboard-time windows. The whole-file score is independent."""
    board = frame["timestamp_board_ms"].to_numpy()
    elapsed = (board - board[0]) / 1000
    starts = [windows["reference_start"], windows["phase_start"]]
    ends = [windows["reference_end"], windows["phase_end"]]
    if any(v is None or not np.isfinite(v) for v in starts + ends):
        return dict(error="bounds")
    if any(not 0 <= a < b <= elapsed[-1] for a, b in zip(starts, ends)):
        return dict(error="bounds")
    if max(starts) < min(ends):
        return dict(error="overlap")
    ref, phase = [frame.loc[(elapsed >= a) & (elapsed < b)] for a, b in zip(starts, ends)]
    if min(len(ref), len(phase)) < 2:
        return dict(error="sample")
    raw = phase["timestamp_server_ms"] - phase["timestamp_board_ms"]
    ref_raw = ref["timestamp_server_ms"] - ref["timestamp_board_ms"]
    _, common = corrected_delays(ref_raw)
    rows = {}
    for mode, base in (("local", None), ("reference", common)):
        delay, used = corrected_delays(raw, base)
        rows[mode] = dict(baseline_ms=used, p95_ms=float(np.percentile(delay, 95)),
                          **exceedances(delay, phase["seq_id"], threshold, sequence_known))
    return dict(windows=windows, origin_board_ms=float(board[0]), reference_n=len(ref),
                phase_n=len(phase), max_reception_gap_s=float(np.diff(np.sort(phase["timestamp_server_ms"])).max() / 1000),
                **rows)


def series_text(item, ua):
    label = lambda uk, en: uk if ua else en
    run = item["longest_run"]
    series = (label("Підтвердьте послідовну нумерацію одного потоку.", "Confirm sequential numbering for one stream.")
              if run is None else str(run))
    if run:
        series += f" (seq_id {item['first_seq']}–{item['last_seq']})"
    return series


def delay_correction_rows(raw_ms, baseline_ms, corrected_ms, ua):
    """Display the three independently calculated values in the same order in each report."""
    labels = (
        ("Різниця часових міток до корекції (рівень 95 %)", "Timestamp difference before correction (95% level)"),
        ("Базовий рівень (P₀₅)", "Baseline (P₀₅)"),
        ("Додаткова затримка після корекції (L₉₅)", "Excess delay after correction (L₉₅)"),
    )
    rows = []
    for (uk, en), value in zip(labels, (raw_ms, baseline_ms, corrected_ms), strict=True):
        text = f"{value:g}"
        rows.append((uk, text.replace(".", ",") + " мс") if ua else (en, text + " ms"))
    return rows


def diagnostic_rows(item, gap, ua):
    label = lambda uk, en: uk if ua else en
    rows = []
    if "max_delay_ms" in item:
        unit = label(" мс", " ms")
        rows = [
            (label("Додаткова затримка для 95 % повідомлень (L₉₅)", "Excess delay at 95% (L₉₅)"), f"{item['l_p95_ms']:g}" + unit),
            (label("Додаткова затримка для 99 % повідомлень (L₉₉)", "Excess delay at 99% (L₉₉)"), f"{item['l_p99_ms']:g}" + unit),
            (label("Максимальна додаткова затримка", "Maximum excess delay"), f"{item['max_delay_ms']:g}" + unit),
            (label("Перший максимум за бортовим часом від початку запису", "First peak, elapsed onboard time"),
             f"№ {item['first_max_seq']} · {item['first_max_elapsed_s']:g}" + label(" с", " s")),
            (label("Повідомлень із такою затримкою", "Messages at maximum delay"), str(item["max_count"])),
        ]
    return rows + [(label("Записані повідомлення понад межу", "Recorded messages above the limit"),
             f"{item['count']} / {item['n']} ({item['fraction']:.2%}) · > {item['threshold_ms']:g} " + label("мс", "ms")),
            (label("Найдовша серія за порядком відправлення", "Longest run in transmission order"), series_text(item, ua)),
            (label("Найдовша пауза між прийманнями", "Longest reception gap"), f"{gap:g} " + label("с", "s"))]


def phase_rows(phase, ua):
    tr = lambda uk, en: uk if ua else en
    if "error" in phase:
        reason = {
            "bounds": tr("Вкажіть початок і кінець обох вікон у межах запису.", "Enter both start and end times within the recording."),
            "overlap": tr("Виберіть два вікна без перекриття.", "Select two non-overlapping windows."),
            "sample": tr("Потрібні щонайменше дві мітки в кожному вікні.", "Each window needs at least two observations."),
            "quality": tr("Усуньте помилки контролю якості даних.", "Resolve the blocking recording quality checks."),
        }[phase["error"]]
        return [(tr("Порівняння ділянок", "Phase comparison"), reason)]
    w = phase["windows"]
    def interval(key):
        return f"[{w[key+'_start']:g}, {w[key+'_end']:g}) " + tr("с", "s")
    rows = [(tr("Контрольна / оцінювана ділянки", "Reference / assessed windows"),
             f"{interval('reference')} (n={phase['reference_n']}) / {interval('phase')} (n={phase['phase_n']})"),
            (tr("Початок відліку за бортом", "Onboard time origin"), f"{np.format_float_positional(phase['origin_board_ms'], trim='-')} " + tr("мс", "ms"))]
    for mode, label in [("local", tr("P₀₅ оцінюваної ділянки", "Assessed-window P₀₅")),
                        ("reference", tr("P₀₅ контрольної ділянки", "Reference-window P₀₅"))]:
        row = phase[mode]
        rows.append((label, f"{row['baseline_ms']:g} " + tr("мс", "ms") +
                     f" · L₉₅ {row['p95_ms']:g} " + tr("мс", "ms") +
                     f" · > {row['threshold_ms']:g} " + tr("мс", "ms") + f": {row['count']} / {row['n']}"))
    for mode, label in [("local", tr("Серія за місцевим P₀₅", "Run with local P₀₅")),
                        ("reference", tr("Серія за контрольним P₀₅", "Run with reference P₀₅"))]:
        row = phase[mode]
        series = series_text(row, ua)
        rows.append((label, f"{row['fraction']:.2%} · " + series))
    rows.append((tr("Найдовша пауза на оцінюваній ділянці", "Longest gap in the assessed window"),
                 f"{phase['max_reception_gap_s']:g} " + tr("с", "s")))
    rows.append((tr("Умова порівняння", "Interpretation"),
                 tr("Зміна різниці міток може включати дрейф годинників. Звірте їх стабільність за записом синхронізації.",
                    "Changes in timestamp differences can include clock drift. Check clock stability using a synchronisation record.")))
    return rows
