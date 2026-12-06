"""Receiver observations from one decoded Betaflight or INAV Blackbox session."""
import numpy as np
import pandas as pd


def receiver_rows(frame, ua):
    def tr(uk, en):
        return uk if ua else en

    time = pd.to_numeric(frame["time (us)"], errors="coerce")
    if len(time) < 2 or not np.isfinite(time).all() or not time.diff().iloc[1:].gt(0).all():
        raise ValueError(tr("Оберіть один сеанс із принаймні двома послідовними мітками часу в мкс.",
                            "Select one session with at least two strictly increasing timestamps in microseconds."))
    elapsed = (time - time.iloc[0]) / 1e6
    rows = [(tr("Вікно спостереження", "Observation window"),
             f"{elapsed.iloc[-1]:g} " + tr("с", "s") + f" · {len(frame)} " + tr("рядків", "rows"))]
    unknown = False
    abnormal = False
    for key, label in (("rxSignalReceived", tr("Сигнал приймача", "Receiver signal")),
                       ("rxFlightChannelsValid", tr("Дійсність каналів керування", "Valid flight channels"))):
        if key not in frame:
            rows.append((label + " · " + key, tr("Поля немає в експорті.", "Field absent from export.")))
            unknown = True
            continue
        flags = pd.to_numeric(frame[key], errors="coerce")
        bad = flags.eq(0)
        missing = int((~flags.isin([0, 1])).sum())
        unknown |= bool(missing)
        starts = bad & ~bad.shift(fill_value=False)
        if bad.any():
            abnormal = True
            value = tr("Серій рядків зі станом 0", "Runs of rows with state 0") + f" · {int(starts.sum())}. "
            value += tr("Перший такий рядок від початку запису", "First such row from recording start") + f" · {elapsed[bad].iloc[0]:g} " + tr("с.", "s.")
            start = int(np.flatnonzero(bad)[0])
            ends = np.flatnonzero(~bad.iloc[start:].to_numpy())
            if ends.size and flags.iloc[start + ends[0]] == 1:
                recovered = elapsed.iloc[start + ends[0]]
                value += tr(" Перше наступне значення 1", " First subsequent 1") + f" · {recovered:g} " + tr("с.", "s.")
            if start == 0:
                value += tr(" Початкові рядки декодера можуть передувати першому кадру станів S. Звірте початок з оригіналом.", "Initial decoder rows can precede the first S frame. Check the start against the original.")
        else:
            value = tr("У доступних значеннях стан 0 не зафіксовано.", "No zero state in the available values.")
        if missing:
            value += tr(" Рядків без дійсного значення", " Rows without a valid value") + f" · {missing}."
        rows.append((label + " · " + key, value))
        valid_count = len(flags) - missing
        if valid_count:
            zero_count = int(bad.sum())
            rows.append((tr("Частка нульових відліків", "Fraction of zero samples") + " · " + key,
                         f"{zero_count}/{valid_count} ({100 * zero_count / valid_count:.2f} %)"))
        if bad.any():
            # Each observed run ends at its last zero, including a run cut off by EOF.
            start_positions = np.flatnonzero(starts)
            end_positions = np.flatnonzero(bad & ~bad.shift(-1, fill_value=False))
            stamps = elapsed.to_numpy()
            spans = stamps[end_positions] - stamps[start_positions]
            longest = int(np.argmax(spans))
            first, last = start_positions[longest], end_positions[longest]
            unit = tr("с", "s")
            rows.append((tr("Найдовша серія нульових відліків", "Longest run of zero samples") + " · " + key,
                         f"{stamps[first]:g}–{stamps[last]:g} {unit} · {spans[longest]:g} {unit}. "
                         + tr("Інтервал між першим і останнім записаними нулями. Стан між відліками невідомий.",
                              "Span from the first to the last recorded zero. The state between samples is unknown.")))

    if abnormal:
        action = tr("Відкрийте першу позначену мітку в Blackbox Viewer. Звірте обидва прапорці, фазу failsafe та запис пульта за той самий час.",
                    "Inspect the first flagged timestamp in Blackbox Viewer. Compare both flags, failsafe phase and the controller recording at that time.")
    elif unknown:
        action = tr("Перевірте вихідний BBL і повторіть експорт із двома прапорцями RX. Перевірте їх на короткому контрольному записі.",
                    "Check the original BBL and export both RX flags. Verify their presence in a short check recording.")
    else:
        action = tr("Збережіть вихідний BBL та зіставте вікно запису з ділянкою огляду.",
                    "Retain the original BBL and match the recording window to the inspected segment.")
    if abnormal:
        finding = tr("У записі є принаймні один нульовий індикатор RX. Час і стани наведено нижче.", "At least one RX flag is zero in this recording. See times and states below.")
    elif unknown:
        finding = tr("Запис має неповні дані RX. Безперервність приймання за весь інтервал не встановлена.", "RX evidence is incomplete. Reception throughout the window is unconfirmed.")
    else:
        finding = tr("В усіх записаних рядках обидва індикатори RX дорівнювали 1.", "Both RX flags were 1 in every recorded row.")
    rows.insert(0, (tr("Спостереження RX", "RX observation"), finding))
    rows.extend([(tr("Наступна дія", "Next action"), action),
                 (tr("Відповідність C2 для місії", "Mission C2 assessment"),
                  tr("Ці прапорці описують приймання на борту. Для оцінки лінії вкажіть вимогу операції та критерій її перевірки. Для затримки потрібні часові мітки того самого повідомлення на обох кінцях із відомою похибкою синхронізації.",
                     "These flags describe reception onboard. Identify the operational requirement and its acceptance criterion. Delay requires timestamps for the same message at both endpoints with known synchronisation uncertainty."))])
    return rows
