"""Controlled delay experiment on copies of a single packet recording."""
import numpy as np
import config


def simulate_packet_delay(frame, threshold, frequency, gnss_mode, seed, compute_metrics, added_ms=3000):
    maximum_count = len(frame) // 10
    counts = np.unique(np.rint(np.linspace(0, maximum_count, min(31, maximum_count + 1))).astype(int))
    draws = np.random.default_rng(seed).choice(counts, size=1000)
    scenarios = []
    for count in counts:
        sample = frame.copy()
        if count:
            arrivals = sample["timestamp_server_ms"].astype(float).to_numpy(copy=True)
            arrivals[-count:] += added_ms
            sample["timestamp_server_ms"] = arrivals
        metrics = compute_metrics(sample, threshold, frequency, gnss_mode)
        scenarios.append(dict(delayed=int(count), draws=int(np.sum(draws == count)),
                              p95_ms=float(metrics["l_p95"]), score=float(metrics["R_C2_pct"])))
        # Pair layouts at the same K; the seeded draws remain identical.
        if count:
            sample = frame.copy()
            offsets = ((np.arange(count) + 0.5) * len(frame) / count).astype(int)
            arrivals = sample["timestamp_server_ms"].to_numpy(dtype=float, copy=True)
            arrivals[offsets] += added_ms
            sample["timestamp_server_ms"] = arrivals
            spaced = compute_metrics(sample, threshold, frequency, gnss_mode)
        else:
            spaced = metrics
        scenarios[-1].update(tail_gap_s=float(metrics["max_reception_gap_s"]),
                             spaced_gap_s=float(spaced["max_reception_gap_s"]),
                             spaced_p95_ms=float(spaced["l_p95"]), spaced_score=float(spaced["R_C2_pct"]))
    scores = np.repeat([s["score"] for s in scenarios], [s["draws"] for s in scenarios])
    low, median, high = np.percentile(scores, [2.5, 50, 97.5])
    recorded = scenarios[0]["score"]
    limits = (min(scores.min(), recorded) - 0.5, max(scores.max(), recorded) + 0.5)
    frequencies, edges = np.histogram(scores, bins=25, range=limits)
    return dict(model="packet_tail_delay_v1", seed=int(seed), sample_count=len(frame), samples=len(draws), added_ms=added_ms,
                scenarios=scenarios, baseline_pct=recorded, p025_pct=float(low), median_pct=float(median), mean_pct=float(np.mean(scores)),
                p975_pct=float(high), bin_edges=edges.tolist(), bin_counts=frequencies.tolist())


def placement_caption(mc, ua):
    rows = mc["scenarios"]
    # Pick the tested K closest to 5% of the sample for the paired example.
    row = min(rows, key=lambda r: abs(r["delayed"] - mc["sample_count"] * 0.05))
    if ua:
        return (f"Для K = {row['delayed']} порівняно два розміщення тих самих збурень. "
                f"Останні K повідомлень: P95 {row['p95_ms']:g} мс, найбільша пауза {row['tail_gap_s']:g} с. "
                f"Рівномірно рознесені: P95 {row['spaced_p95_ms']:g} мс, пауза {row['spaced_gap_s']:g} с. "
                "Гістограма показує вибірки K для останніх повідомлень.")
    return (f"For K = {row['delayed']}, two placements of the same perturbations were compared. "
            f"Last K messages: P95 {row['p95_ms']:g} ms, longest gap {row['tail_gap_s']:g} s. "
            f"Evenly spaced: P95 {row['spaced_p95_ms']:g} ms, gap {row['spaced_gap_s']:g} s. "
            "The histogram samples K for the last-message layout.")


def simulation_caption(mc, ua):
    n = mc["scenarios"][-1]["delayed"]
    k = len(mc["scenarios"])
    d = mc["added_ms"]
    caption = (f"До часу приймання останніх повідомлень додаємо {d} мс. Кількість обираємо з {k} рівноймовірних варіантів від 0 до {n}."
               if ua else f"Add {d} ms to the final messages’ reception times. Their count is drawn from {k} equally likely options from 0 to {n}.")
    scores = [row["score"] for row in mc["scenarios"]]
    transitions = [i for i in range(1, len(scores)) if scores[i] != scores[i-1]]
    if len(transitions) == 1:
        j = transitions[0]
        left, right = mc["scenarios"][j-1], mc["scenarios"][j]
        caption += (f" До {left['delayed']} включно індекс становить {left['score']:g} бала, від {right['delayed']} — {right['score']:g}."
                    if ua else f" Up to {left['delayed']} delayed messages yield {left['score']:g} points; from {right['delayed']}, the score is {right['score']:g}.")
    return caption


def histogram_markers(mc, ua):
    marks = [
        ("Орієнтир" if ua else "Reference", config.R_C2_THRESHOLD_PCT, "#FF0000", "dash"),
        ("P2.5", mc["p025_pct"], "#808080", "dot"),
        ("P97.5", mc["p975_pct"], "#808080", "dot"),
        ("Медіана" if ua else "Median", mc["median_pct"], "#000000", "solid"),
        ("Запис" if ua else "Recorded", mc["baseline_pct"], "#385D8A", "dash"),
    ]
    for label, value, colour, dash in marks:
        peers = [m[0] for m in marks if m[1] == value]
        k = peers.index(label)
        yield label, value, colour, dash, k/len(peers), (k+1)/len(peers)


def histogram_range(mc):
    lo, hi = mc["bin_edges"][0], mc["bin_edges"][-1]
    return min(lo, config.R_C2_THRESHOLD_PCT-0.4), max(hi, config.R_C2_THRESHOLD_PCT+0.4)


def histogram_axes(mc):
    """Shared scale for the web chart and its printable counterpart."""
    edges = histogram_range(mc)
    span = edges[-1] - edges[0]
    unit = 10 ** np.floor(np.log10(span / 6))
    dx = next(f * unit for f in (1, 2, 2.5, 5, 10) if f * unit >= span / 6)
    ticks = np.arange(np.ceil(edges[0] / dx), np.floor(edges[-1] / dx) + 1) * dx
    n = max(mc["bin_counts"]) / 5
    unit = 10 ** np.floor(np.log10(n))
    dy = int(max(1, next(f * unit for f in (1, 2, 5, 10) if f * unit >= n)))
    return ticks.tolist(), dy, int(np.ceil(max(mc["bin_counts"]) / dy) * dy)
