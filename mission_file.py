"""Versioned JSON contract for editable mission inputs. Telemetry is uploaded separately."""
import hashlib
import json
import math
import re

import streamlit as st

from zone_conditions import KINDS, GAP_MODES
from trial_plan import PATHS, TOPICS
from mission_profiles import TASKS, PHASES, ROLES

import config
from mission import AIRCRAFT, COUNTRIES, C2_EXAMPLES

FORMAT = "uspace-c2-mission"
ARC = tuple(f"ARC-{c}" for c in "abcd")
REVIEW = ("reviewer", "review_notes", "review_norms", "review_window", "review_seed")
# Rules cover only operator inputs. Patterns accommodate model- and recording-specific fields.
OPTIONS = {
    "cmd_(doc|manual)_sign": ("≤", "<"),
    "recording_[0-9a-f]{64}_changed": ("unknown", "yes", "no"),
    "gw_[0-9a-f]{64}_basis": ("unknown","manual","zone_capability","zone_operating","zone_other"),
    "gw_[0-9a-f]{64}_scope": ("file","segment","phase"),
    "packet_limit_mode": ("manual", *config.SCENARIO_PRESETS),
    "radio_interval_mode": ("off", "custom"),
    "timing_topic": ("packet","gap","command","alert"),
    "zone_gap_mode_(capability|operating|other)": tuple(GAP_MODES),
    "trial_topic": ("mission", *TOPICS),
    "trial_(path|log_[0-9a-f]{64}_path)": tuple(PATHS),
    "trial_log_[0-9a-f]{64}_visual": ("unknown", "vlos", "bvlos"),
    "mission_task": ("unknown", *TASKS, "other"),
    "mission_role": ("unknown", *ROLES, "other"),
    **{f"mission_phase_{key}": ("unknown", *phases, "other") for key, phases in {**PHASES, "other": {}}.items()},
    "lang_select": ("English", "Українська"),
    "mission_(registered|country)_choice": (*COUNTRIES, "manual"),
    "mission_aircraft_choice": (*AIRCRAFT, "manual", "unknown"),
    "mission_visual_contact": ("yes", "no", "unknown"),
    "indication_mode_.*": ("manufacturer", "manual"),
    "mission_kit_DJI FlyCart 30_DJI FlyCart 30_configuration": ("stock", "dual", "other"),
    "mission_kit_DJI Mini 4 Pro_DJI Mini 4 Pro_configuration": ("stock", "rc_n2", "other"),
    "mission_kit_.*_configuration": ("stock", "other"),
    "mission_kit_.*_antennas": ("stock", "other", "unknown"),
    "igrc_.*_spec_mode": ("model", "manual"),
    "igrc_.*_type": ("single_multirotor", "other"), "igrc_assembly": ("yes", "no"),
    "igrc_area": ("controlled", "density"), "grc_mode": ("none", "documented"),
    "iarc_map_class": (*ARC, "unknown"), "iarc_height": ("low", "high", "other", "unknown"),
    "iarc_(official_map|atypical|above_fl600|aerodrome|bcd|(controlled|tmz|urban)_(low|high))": ("yes", "no", "unknown"),
    "grc_example": ("M1(B)", "M2", "other"),
    "residual_example": ("time", "volume", "other"),
    "residual_basis": ("same", "assessment", "map", "unknown"),
    "residual_class_.*": ARC, "tactical_mode": ("vlos", "ao", "bvlos", "mixed", "unknown"),
    "oso06_review_II": ("signal_alert",),
    "oso06_review_III": ("signal_alert", "designer_statement"),
    "oso06_review_IV": ("dvr",),
    "oso06_review_(V|VI)": ("tc",),
    "sail_data_origin": ("unknown", "operation"),
    "sail_input_mode": ("auto", "manual"),
    "recording_[0-9a-f]{64}_sequence": ("unknown", "single"),
    "operation_sail": tuple(config.OSO06_ROBUSTNESS),
    "test_profile": (*config.SCENARIO_PRESETS, *config.NETWORK_PRESETS),
    "gnss_mode": ("GNSS RTK (0.8 - 2.0 м)", "GNSS 3D Fix (3.0 - 6.0 м)"),
}
TEXT = (r"gw_[0-9a-f]{64}_ref|recording_gap_reference|packet_limit_reference|radio_interval_reference|cmd_reference|cmd_rationale|assurance_(operator|designer|moc|dvr|tc)_[0-9a-f]{64}|"
        r"zone_location|zone_(terms|ref)_(" + "|".join(KINDS) + r")|"
        r"trial_(phase|custom_topic|path_custom|log_[0-9a-f]{64}_(scope|path_custom))|"
        r"mission_(objective|c2_question|conditions|(task|role|phase_(inspection|survey|delivery|other))_custom|(registered|country|aircraft)_custom|note_.*|kit_.*_(radio|controller|description|custom_antennas))"
        r"|igrc_.*source|grc_reference_.*|iarc_source|residual_ref_.*|tactical_ref_.*"
        r"|indication_(text|reference)_.*|sail_airspace_reference|alert_limit_source|sora_reference|manual_reference|pilot_indication|monitoring_procedure|recording_[0-9a-f]{64}_(conditions|note|pilot_observation|stream|rate_source|change_detail|retest)"
        r"|reviewer|review_notes|c2_requirement_text|sail_override_reason|lost_link_(manual|setting|crew)|c2_requirement_(basis|evidence|scope|review)_(monitor|environment|availability|lost_link|manual|receiver|updates)")
BOOL = r"gw_[0-9a-f]{64}_fresh|cmd_scope_[0-9a-f]{64}|zone_match_(capability|operating|other)_[0-9a-f]{64}|zone_gap_enabled_(capability|operating|other)|trial_enabled|mission_use_(control|updates|alert)|igrc_.*_scope|review_(norms|window|seed)"
NUMBERS = {
    "gw_[0-9a-f]{64}_limit": (float, 0.000001, None),
    "gw_[0-9a-f]{64}_(start|end|offset)": (float, -float("inf"), None),
    "recording_gap_s": (float, 0.001, None),
    "radio_interval_limit": (float, 0.001, None),
    "cmd_error_ms_[0-9a-f]{64}": (float, 0, None),
    "cmd_(doc|manual)_ms": (float, 0.001, None),
    "zone_(manual_)?limit_(capability|operating|other)": (float, 0.000001, None),
    "alert_limit_ms|recording_[0-9a-f]{64}_alert_ms": (float, 0, None),
    "igrc_.*_mass_g": (float, 0.000001, None),
    "mission_distance_km|igrc_density": (float, 0, None),
    "igrc_.*_(dimension|speed)": (float, 0.000001, None),
    "grc_reported_.*": (int, 1, 10), "custom_delay_ms": (int, 50, 2500),
    "custom_rate_hz": (float, 0.01, None), "mc_seed": (int, 0, 2**53-1),
}


def input_rule(key):
    if re.fullmatch(r"phase_[0-9a-f]{64}_enabled", key):
        return bool
    if re.fullmatch(r"phase_[0-9a-f]{64}_(reference|phase)_(start|end)", key):
        return (float, 0.0, None)
    for prefix, rule in (("override_profile_",bool),("override_delay_",(int,50,2500)),("override_rate_",(float,0.01,None))):
        if key.startswith(prefix) and key[len(prefix):] in (*config.SCENARIO_PRESETS,*config.NETWORK_PRESETS):
            return rule
    # Custom antenna descriptions also end in "_antennas".
    if key in ("alert_evidence_types", "c2_requirement_choices", "zone_kinds"):
        return list
    if re.fullmatch(TEXT, key, re.DOTALL):
        return str
    if re.fullmatch(BOOL, key, re.DOTALL):
        return bool
    for pattern, values in OPTIONS.items():
        if re.fullmatch(pattern, key, re.DOTALL):
            return values
    for pattern, limits in NUMBERS.items():
        if re.fullmatch(pattern, key, re.DOTALL):
            return limits
    return None


def read_mission(data):
    obj = json.loads(data.decode("utf-8-sig"))
    if not isinstance(obj, dict) or obj.get("format") != FORMAT or type(obj.get("version")) is not int or obj["version"] != 1:
        raise ValueError("format / version")
    fields = obj.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("fields")
    validated = {}
    for key, value in fields.items():
        # Withdrawn presets in version-1 cards have no operational source.
        if key == "sail_data_origin" and value == "training":
            value = "unknown"
        elif value == "demo" and re.fullmatch(r"gw_[0-9a-f]{64}_basis|zone_gap_mode_(capability|operating|other)", key):
            value = "unknown"
        elif key == "radio_interval_mode" and value in ("overview", "detail"):
            value = "off"
        rule = input_rule(key)
        if rule is None:
            raise ValueError(key)
        if rule is list:
            allowed = (*C2_EXAMPLES, "manual") if key == "c2_requirement_choices" else ("manual", "limit", "observation")
            if key == "zone_kinds":
                allowed = tuple(KINDS)
            if not isinstance(value, list) or any(v not in allowed for v in value) or len(value) != len(set(value)):
                raise ValueError(key)
        elif value is None:
            if rule is str or rule is bool or key.startswith(("override_delay_", "override_rate_")) or key in ("lang_select", "mc_seed", "custom_rate_hz", "custom_delay_ms", "recording_gap_s"):
                raise ValueError(key)
        elif rule is str or rule is bool:
            if type(value) is not rule:
                raise ValueError(key)
        elif rule[0] in (int, float):
            kind, lower, upper = rule
            if type(value) not in (int, float) or (kind is int and type(value) is not int):
                raise ValueError(key)
            if not math.isfinite(value) or value < lower or (upper is not None and value > upper):
                raise ValueError(key)
            value = kind(value)
        elif value not in rule:
            raise ValueError(key)
        validated[key] = value
    signature = obj.get("review_signature")
    if signature is not None and (not isinstance(signature, str) or not re.fullmatch("[a-f0-9]{64}", signature)):
        raise ValueError("review_signature")
    return validated, signature


def reset_mission():
    lang = st.session_state.lang
    upload_epoch = st.session_state.get("reset_epoch", 0) + 1
    csv_epoch = st.session_state.get("project_epoch", 0) + 1
    st.session_state.clear()
    st.session_state.update(lang=lang, reset_epoch=upload_epoch, project_epoch=csv_epoch)


def import_mission(upload_key):
    uploaded = st.session_state.get(upload_key)
    if uploaded is None:
        return
    try:
        fields, signature = read_mission(uploaded.getvalue())
    except (ValueError, OverflowError, RecursionError) as exc:
        st.session_state.project_error = str(exc)
        return
    aircraft = fields.get("mission_aircraft_choice")
    model = fields.get("mission_aircraft_custom") if aircraft == "manual" else aircraft
    prefix = f"mission_kit_{aircraft}_{model or ''}"
    preset = AIRCRAFT.get(aircraft)
    controller = fields.get(prefix + "_controller")
    radio = fields.get(prefix + "_radio")
    kit = fields.get(prefix + "_configuration")
    if preset and kit != "other":
        controller = {"rc_n2": "DJI RC-N2", "dual": "2 × DJI RC Plus (Dual Operator)"}.get(kit, preset[2])
        radio = preset[1]
    scope = f"{model if model != 'unknown' else None}_{controller or None}_{radio or None}"
    for legacy, target in (("manual_reference", "reference"), ("pilot_indication", "text")):
        value = fields.pop(legacy, None)
        if value:
            fields.setdefault(f"indication_{target}_{scope}", value)
            fields.setdefault(f"indication_mode_{scope}", "manual")
    for key in list(st.session_state):
        if input_rule(key) is not None:
            del st.session_state[key]
    st.session_state.project_fields = {k: v for k, v in fields.items() if k not in REVIEW}
    st.session_state.update(fields)
    st.session_state.last_results = None
    st.session_state.pop("calculation_scope", None)
    st.session_state.project_epoch = st.session_state.get("project_epoch", 0) + 1
    st.session_state.project_review_signature = signature
    st.session_state.project_review = {k: fields[k] for k in REVIEW if k in fields}
    st.session_state.project_error = None


def review_signature(scope):
    data = json.dumps(scope, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def restore_hidden_fields():
    # Streamlit removes widgets that were not rendered on the previous run.
    for key, value in st.session_state.get("project_fields", {}).items():
        if key not in st.session_state:
            st.session_state[key] = value


def download_mission(panel, ua):
    fields = st.session_state.setdefault("project_fields", {})
    fields.update({k: v for k, v in st.session_state.to_dict().items()
                   if k not in REVIEW and input_rule(k) is not None})
    if st.session_state.get("last_results") and not st.session_state.last_results.get("radio_report"):
        st.session_state.project_review = {k: st.session_state[k] for k in REVIEW if k in st.session_state}
        st.session_state.project_review_signature = review_signature(st.session_state.calculation_scope)
    payload = {"format": FORMAT, "version": 1,
               "fields": {**fields, **st.session_state.get("project_review", {})}}
    if st.session_state.get("project_review_signature"):
        payload["review_signature"] = st.session_state.project_review_signature
    # Timestamp the actual save click, even when the form has been idle.
    mission_download = st.components.v2.component(
        "mission_json_download",
        html="<button type='button'></button>",
        css="button { font: inherit; color: inherit; background: transparent; border: 1px solid #9998; border-radius: .5rem; padding: .45rem .8rem; cursor: pointer; }",
        js="""export default function(component) {
            const button = component.parentElement.querySelector('button');
            button.textContent = component.data.label;
            button.onclick = () => {
                const stamp = new Date().toISOString().replace(/:/g, '-');
                const url = URL.createObjectURL(new Blob([component.data.json], {type: 'application/json'}));
                const link = document.createElement('a');
                link.href = url;
                link.download = 'mission_' + stamp + '.json';
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
            };
        }""",
    )
    with panel:
        mission_download(data={
            "label": "Зберегти всі поля · JSON" if ua else "Save all fields · JSON",
            "json": json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
        }, key="project_download")
