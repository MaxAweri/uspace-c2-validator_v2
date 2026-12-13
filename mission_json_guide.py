"""Human and machine-readable format for generating version-1 mission cards."""
import json
import math
import re

import streamlit as st

from mission_file import FIELD_RULES, FORMAT, LIST_ITEMS, NON_NULL


def alternatives(pattern):
    """Separate top-level alternatives without splitting grouped field suffixes."""
    depth = start = 0
    for index, char in enumerate(pattern):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "|" and depth == 0:
            yield pattern[start:index]
            start = index + 1
    yield pattern[start:]


def value_schema(pattern, rule):
    if rule is list:
        return {"type": "array", "uniqueItems": True,
                "items": {"enum": list(LIST_ITEMS[pattern])}}
    if rule is str or rule is bool:
        return {"type": "string" if rule is str else "boolean"}
    nullable = pattern not in NON_NULL and not pattern.startswith(("override_delay_", "override_rate_"))
    if rule[0] not in (int, float):
        return {"enum": list(rule) + ([None] if nullable else [])}
    kind, lower, upper = rule
    name = "integer" if kind is int else "number"
    result = {"type": [name, "null"] if nullable else name}
    if math.isfinite(lower):
        result["minimum"] = lower
    if upper is not None:
        result["maximum"] = upper
    return result


def field_catalog():
    for regex, rule in FIELD_RULES:
        if regex.pattern.startswith("override_"):
            # These are literal preset names, escaped for the Python importer.
            yield re.sub(r"\\(.)", r"\1", regex.pattern), True, value_schema(regex.pattern, rule)
        else:
            for pattern in alternatives(regex.pattern):
                yield pattern, bool(re.fullmatch(r"[\w ]+", pattern)), value_schema(pattern, rule)


def mission_schema(catalog):
    properties, patterns = {}, {}
    earlier = []
    for name, literal, spec in catalog:
        if literal:
            properties[name] = spec
        else:
            # An ordered importer uses the first match. Exclude earlier rules in
            # the same key family so JSON Schema does not apply both schemas.
            family = name.split("_", 1)[0]
            exclude = [p for prefix, p in earlier if prefix == family]
            guard = "(?!(?:" + "|".join(exclude) + ")$)" if exclude else ""
            patterns["^" + guard + "(?:" + name.replace(".*", r"[\s\S]*") + ")$"] = spec
        if not name.startswith("override_"):
            earlier.append((name.split("_", 1)[0], name.replace(".*", r"[\s\S]*")))
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "U-space C2 mission card v1", "type": "object",
            "required": ["format", "version", "fields"],
            "properties": {"format": {"const": FORMAT}, "version": {"type": "integer", "const": 1},
                           "fields": {"type": "object", "properties": properties,
                                      "patternProperties": patterns, "additionalProperties": False},
                           "review_signature": {"type": ["string", "null"], "pattern": "^[a-f0-9]{64}$"}}}


def json_text(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def show_mission_format(ua):
    title = "Вимоги до структури JSON" if ua else "JSON format requirements"

    @st.dialog(title, width="large")
    def guide():
        st.markdown("""**1. Створіть картку.** Сформуйте файл `.json` у UTF-8. Обов’язкові ключі верхнього рівня:
`format` (рядок `uspace-c2-mission`), `version` (ціле число `1`) та `fields` (об’єкт із параметрами).
Усі ключі всередині `fields` необов’язкові. Пропускайте невідомі значення. Імена й коди чутливі до регістру та однакові для обох мов.
Завантаження замінює попередні параметри. Файл вимірювань CSV додається окремо.""" if ua else
                    """**1. Create the card.** Write a UTF-8 `.json` file. Required top-level keys:
`format` (the string `uspace-c2-mission`), `version` (the integer `1`), and `fields` (an object of inputs).
Every key inside `fields` is optional. Omit unknown values. Names and codes are case-sensitive and shared by both languages.
Import replaces the previous inputs. Upload the measurement CSV separately.""")
        card = {"format": FORMAT, "version": 1, "fields": {
            "mission_objective": "Огляд будівлі" if ua else "Building inspection",
            "mission_task": "inspection", "mission_phase_inspection": "hold",
            "mission_registered_choice": "NL", "mission_country_choice": "NL",
            "mission_visual_contact": "yes", "mission_distance_km": 0.15}}
        st.code(json_text(card), language="json")
        st.download_button("Завантажити приклад" if ua else "Download example", json_text(card),
                           "mission-example.json", "application/json", on_click="ignore")
        st.markdown("""**2. Заповніть параметри.** У прикладі окремо задано мету, вид роботи, ділянку, країни реєстрації та польоту, пряму видимість і відстань в один бік у км. Для країни поза списком передайте `mission_country_choice: "manual"` і назву в `mission_country_custom`.
Числа записуйте без лапок, із крапкою, цілі числа без дробової частини. Логічні значення: `true` або `false`.
Дозволені значення з переліків передавайте як коди. Для масивів використовуйте унікальні елементи.
У назвах полів запису `[0-9a-f]{64}` позначає SHA-256 початкових байтів конкретного CSV. Час у полях `phase_…_start/end` задано в секундах від першої бортової мітки, `custom_rate_hz` у Гц, `custom_delay_ms` у мс.
Щоб отримати ключі саме для вашої комплектації, виберіть її у формі та експортуйте картку один раз. Для нової місії пропустіть поля рецензування та службовий `review_signature`.""" if ua else
                    """**2. Fill in the inputs.** The example sets the objective, task, phase, registration and flight countries, visual contact and one-way distance in km. For a country outside the list use `mission_country_choice: "manual"` and its name in `mission_country_custom`.
Write numbers without quotes, use a decimal point and write integers without a fractional part. Boolean values are `true` or `false`.
Pass enumeration codes exactly as listed and use distinct items in arrays.
In recording field names, `[0-9a-f]{64}` stands for the SHA-256 digest of the original CSV bytes. The `phase_…_start/end` fields use seconds from the first onboard timestamp, `custom_rate_hz` uses Hz and `custom_delay_ms` uses ms.
For the exact equipment-specific keys select the configuration in the form and export a card once. Omit review fields and the internal `review_signature` when creating a new mission.""")
        with st.expander("Назви полів, одиниці та залежності" if ua else "Field names, units and dependencies"):
            st.markdown("""| Поле або група | Що записати |
|---|---|
| `mission_task`, `mission_phase_<task>`, `mission_role` | Вид роботи, ділянка саме цього виду роботи та основна дія пілота. Приклад: `inspection`, `hold`, `updates`. |
| `mission_registered_choice`, `mission_country_choice` | Країна реєстрації та країна польоту. Код зі списку або `manual` разом із відповідним полем `_custom`. |
| `mission_aircraft_choice`, `mission_aircraft_custom` | Модель із каталогу або `manual` і власна назва. Параметри комплекту залежать від моделі. |
| `sail_input_mode`, `operation_sail`, `sail_override_reason` | Для розрахунку виберіть `auto`. Для рівня з матеріалів операції: `manual`, рівень римськими цифрами та підстава. |
| `custom_rate_hz`, `custom_delay_ms`, `recording_gap_s` | Очікувана частота, Гц; межа P95, мс; межа тривалого інтервалу, с. Дію параметрів визначає обраний профіль перевірки. |
| `cmd_doc_ms`, `cmd_manual_ms`, `cmd_error_ms_<hash>` | Межа часу команди з документа, власна межа та похибка суміщення шкал, усі у мс. |
| `gw_<hash>_…`, `zone_limit_…`, `radio_interval_limit` | Часові параметри очікування на землі, межі зони та інтервал між записами стану задаються у секундах. |
| `igrc_…_mass_g`, `igrc_…_dimension`, `igrc_…_speed`, `igrc_density` | Маса у г, габарит у м, швидкість у м/с, густота населення в особах/км². |
| `mc_seed` | Ціле початкове число для відтворення симуляції. |

Поля, що залежать від моделі, профілю, вибраної вимоги або CSV, заповнюйте разом із відповідним вибором.
Схема перевіряє структуру файла. Після імпорту звірте активні поля форми, одиниці й джерело критерію.
Значення `null` передавайте лише там, де правило поля це дозволяє.""" if ua else
                        """| Field or group | What to supply |
|---|---|
| `mission_task`, `mission_phase_<task>`, `mission_role` | Type of work, a phase of that task and the pilot's main action. Example: `inspection`, `hold`, `updates`. |
| `mission_registered_choice`, `mission_country_choice` | Registration and flight countries. Use a listed code or `manual` with the matching `_custom` field. |
| `mission_aircraft_choice`, `mission_aircraft_custom` | A catalogue model or `manual` with a custom name. Equipment keys depend on the model. |
| `sail_input_mode`, `operation_sail`, `sail_override_reason` | Use `auto` for calculation. For a level from operation documents use `manual`, the Roman numeral and the basis. |
| `custom_rate_hz`, `custom_delay_ms`, `recording_gap_s` | Expected rate in Hz, P95 limit in ms and long interval threshold in s. The selected test profile determines which settings apply. |
| `cmd_doc_ms`, `cmd_manual_ms`, `cmd_error_ms_<hash>` | Document and operator command limits and clock alignment uncertainty, all in ms. |
| `gw_<hash>_…`, `zone_limit_…`, `radio_interval_limit` | Ground waiting time settings, zone gap limits and status sampling intervals use seconds. |
| `igrc_…_mass_g`, `igrc_…_dimension`, `igrc_…_speed`, `igrc_density` | Mass in g, dimension in m, speed in m/s, population density in people/km². |
| `mc_seed` | Integer seed for a repeatable simulation. |

Supply model-, profile-, requirement- and recording-specific fields together with their corresponding choices.
The schema checks structure. After import, check active form values, units and the criterion source.
Use `null` only if permitted by the field rule.""")
        catalog = list(field_catalog())
        st.download_button("Завантажити JSON Schema" if ua else "Download JSON Schema",
                           json_text(mission_schema(catalog)), "mission-v1.schema.json",
                           "application/schema+json", on_click="ignore")
        with st.expander("Усі поля та допустимі значення" if ua else "All fields and accepted values"):
            st.caption("Шаблон регулярного виразу має збігатися з усією назвою ключа. Дійсне перше відповідне правило." if ua else
                       "Regular expressions match the whole key. The first matching rule applies.")
            st.dataframe([{"Поле" if ua else "Field": name,
                           "Назва / шаблон" if ua else "Name / pattern": ("=" if literal else "regex"),
                           "Правило JSON Schema" if ua else "JSON Schema rule": json.dumps(spec, ensure_ascii=False)}
                          for name, literal, spec in catalog], hide_index=True)
        st.markdown("""**3. Перевірте й імпортуйте.** Перевірте файл за завантаженою схемою у валідаторі JSON Schema Draft 2020-12. У блоці «Файл місії» відкрийте «Відкрити параметри · JSON» і звірте відновлені поля. Імпортер відхиляє всю картку за невідомого ключа у `fields`, помилки типу або значення поза дозволеними межами. Виправте зазначене поле й завантажте файл знову.""" if ua else
                    """**3. Validate and import.** Validate your file against the downloaded schema with a JSON Schema Draft 2020-12 validator. In Mission file, select Open parameters · JSON and check the restored inputs. An unknown key in `fields`, wrong type or out-of-range value rejects the entire card. Correct the indicated field and upload the file again.""")
    guide()
