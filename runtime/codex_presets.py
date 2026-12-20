"""Parse named depth preferences and explicit declarations."""
from __future__ import annotations
from copy import deepcopy
import math
import re
from typing import Any, Mapping

from .codex_collaboration import CONTENT_MODEL_DEFAULT_CEILING_USD, CONTENT_MODEL_PARAMETERS
from .codex_modes import INTENSITIES, execution_mode

_LEGACY_PRESETS = {
    "Light": {"N": 2, "R": 1, "D": 0, "V": 0, "L": 3, "M": 1},
    "Less": {"N": 6, "R": 2, "D": 1, "V": 1, "L": 3, "M": 1},
    "Default": {"N": 12, "R": 4, "D": 3, "V": 3, "L": 3, "M": 1},
    "More": {"N": 18, "R": 6, "D": 4, "V": 4, "L": 3, "M": 1},
    "Max": {"N": 24, "R": 8, "D": 6, "V": 6, "L": 3, "M": 1},
}
_TASK_DEFAULTS = {"F": 0}
_F_REFERENCES = {"Light": 0, "Less": 2, "Default": 3, "More": 4, "Max": 6}
_FORMAL_PRESETS = {name: {**values, "X": 0, "F": _F_REFERENCES[name]}
                   for name, values in _LEGACY_PRESETS.items()}
PRESETS = {name: {**values, "C": int(name == "Max")}
           for name, values in _FORMAL_PRESETS.items()}
_NAMES = {name.casefold(): name for name in PRESETS}
_NAMES["standard"] = "Light"
_PUNCTUATION = str.maketrans({"（": "(", "）": ")", "，": ",", "＝": "="})
_CONTENT_NAMES = {name.casefold(): name for name in CONTENT_MODEL_PARAMETERS}


def _content_parameter_name(token: str) -> str | None:
    name = re.match(r"[A-Za-z]+(?=$|[\s=(])", token)
    return _CONTENT_NAMES.get(name[0].casefold()) if name else None


def _content_ceiling(token: str, name: str) -> float:
    if token.casefold() == name.casefold():
        return CONTENT_MODEL_DEFAULT_CEILING_USD
    match = re.fullmatch(r"[A-Za-z]+\s*=\s*([0-9]+(?:[.．][0-9]+)?)", token)
    if match:
        amount = float(match[1].replace("．", "."))
        if math.isfinite(amount) and (amount > 0 or not re.search(r"[1-9]", match[1])):
            return amount
    raise ValueError(f"{name} requires a finite nonnegative USD amount, e.g. {name}=2.41")


def preset_name(name: str) -> str:
    if not isinstance(name, str) or name.strip().casefold() not in _NAMES:
        raise ValueError("preset must be Light, Less, Default, More or Max")
    return _NAMES[name.strip().casefold()]


def _tokens(text: str) -> list[str]:
    depth, start, result = 0, 0, []
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced parameter group")
        elif char == "," and depth == 0:
            result.append(text[start:i].strip())
            start = i + 1
    if depth:
        raise ValueError("unbalanced parameter group")
    result.append(text[start:].strip())
    return [token for token in result if token]


def _value(token: str) -> tuple[str, str] | None:
    match = re.fullmatch(r"([A-Za-z]+)\s*(?:=\s*(.+)|\((.*)\))", token)
    return (match[1], (match[2] if match[2] is not None else match[3]).strip()) if match else None


def _merge(base: dict, values: Mapping[str, Any]) -> dict:
    result = deepcopy(base)
    for key, value in values.items():
        if key == "S" and isinstance(value, Mapping):
            result.setdefault("S", {}).update(deepcopy(dict(value)))
        else:
            result[key] = deepcopy(value)
    return result


def merge_explicit_parameters(header: dict, additional: Mapping[str, Any]) -> dict:
    """Collect compatible explicit declarations without promoting the tier."""
    for key, value in header.items():
        if key not in additional:
            continue
        supplied = additional[key]
        if key == "S" and isinstance(value, Mapping) and isinstance(supplied, Mapping):
            for item, expected in value.items():
                if item in supplied and (type(supplied[item]) is not type(expected) or supplied[item] != expected):
                    raise ValueError("explicit parameter record conflicts with original header: S." + item)
        elif type(supplied) is not type(value) or supplied != value:
            raise ValueError("explicit parameter record conflicts with original header: " + key)
    return _merge(header, additional)


def resolve_defaults(parameter_text: str = "", overrides: Mapping[str, Any] | None = None,
                     *, preference_only: bool = False, project_research: bool = True,
                     formal_task_parameters: bool = True, court_mode: bool = True,
                     u0_council: bool = False, per_model_content: bool = False,
                     continuous: bool = False, council_zero: bool = False, governed: bool = False, adaptive: bool = False, autonomous: bool = False) -> dict:
    """Read the input for the native interpreter, retaining the old pinned preview."""
    if not isinstance(parameter_text, str):
        raise TypeError("parameter text must be str")
    formal_task_parameters = formal_task_parameters and project_research
    court_mode = court_mode and formal_task_parameters
    u0_council = u0_council and formal_task_parameters
    text = parameter_text.translate(_PUNCTUATION).strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    selected, parsed, unparsed = [], {}, []
    content_ceilings = {}
    council_disabled = False
    soft_target, hard_minimum = None, None
    for token in _tokens(text):
        if council_zero and token == '0':
            if council_disabled:
                raise ValueError('duplicate 0 parameter declarations')
            council_disabled = True
            continue
        content_name = _content_parameter_name(token) if per_model_content else None
        if content_name is not None:
            if content_name in content_ceilings:
                raise ValueError(f"duplicate {content_name} parameter declarations")
            content_ceilings[content_name] = _content_ceiling(token, content_name)
            continue
        pair = _value(token)
        candidate = pair[1] if pair and pair[0].casefold() == "preset" else token
        if candidate.casefold() in _NAMES:
            selected.append(preset_name(candidate))
            continue
        if pair and pair[0].casefold() == "preset":
            raise ValueError("unknown depth preset")
        if pair and pair[0] == "S":
            nested = {}
            for part in _tokens(pair[1]):
                entry = _value(part)
                if entry and entry[0] in ("n", "r", "b") and re.fullmatch(r"[0-9]+", entry[1]):
                    nested[entry[0]] = int(entry[1])
                elif entry and entry[0] == "t":
                    nested["t"] = entry[1]
                elif (formal_task_parameters and ((entry and entry[0] == "X") or part == "X")
                      or court_mode and ((entry and entry[0] == "C") or part == "C")):
                    raise ValueError("X/C are task parameters, not S subparameters")
                elif u0_council and ((entry and entry[0] == "U") or part == "U"):
                    raise ValueError("U is a task parameter, not an S subparameter")
                elif per_model_content and _content_parameter_name(part):
                    raise ValueError("Claude, Gemini and Grok are task parameters, not S subparameters")
                else:
                    unparsed.append("S." + part)
            if preference_only and nested:
                parsed = merge_explicit_parameters(parsed, {"S": nested})
            elif not preference_only:
                parsed["S"] = nested
        elif formal_task_parameters and ((pair and pair[0] == "X") or re.fullmatch(r"X\s*=?", token)):
            if token == "X":
                value = 1
            elif pair and pair[1].casefold() == "gmail":
                value = 1
            elif pair and re.fullmatch(r"[01]", pair[1]):
                value = int(pair[1])
            else:
                raise ValueError("X must be binary 0 or 1; (X) and (X=Gmail) mean 1")
            if "X" in parsed:
                raise ValueError("duplicate X parameter declarations")
            parsed["X"] = value
        elif court_mode and ((pair and pair[0] == "C") or re.fullmatch(r"C\s*=?", token)):
            if not pair or not re.fullmatch(r"[01]", pair[1]):
                raise ValueError("C must be binary 0 or 1")
            if "C" in parsed:
                raise ValueError("duplicate C parameter declarations")
            parsed["C"] = int(pair[1])
        elif u0_council and ((pair and pair[0] == "U") or re.fullmatch(r"U\s*=?", token)):
            if not pair or not re.fullmatch(r"[01]", pair[1]):
                raise ValueError("U must be binary 0 or 1")
            if "U" in parsed:
                raise ValueError("duplicate U parameter declarations")
            parsed["U"] = int(pair[1])
        elif project_research and ((pair and pair[0] == "F") or re.fullmatch(r"F\s*=?", token)):
            if not pair or not re.fullmatch(r"[0-9]+", pair[1]):
                raise ValueError("F must be a nonnegative integer")
            parsed = merge_explicit_parameters(parsed, {"F": int(pair[1])})
        elif continuous and pair and pair[0] == 'L' and pair[1] == '1.4':
            if adaptive:
                raise ValueError('DIGR 6 retired L=1.4. Use L=4 or omit L.')
            parsed['L'] = '1.4'
        elif pair and pair[0] in ("N", "R", "D", "V", "L", "M", "B") and re.fullmatch(r"[0-9]+", pair[1]):
            parsed = merge_explicit_parameters(parsed, {pair[0]: int(pair[1])}) if continuous else {**parsed, pair[0]: int(pair[1])}
        elif continuous and pair and pair[0] == 'L':
            raise ValueError('DIGR 6 supports L=4 only' if adaptive else 'L requires 4 or 1.4 in this generation')
        elif pair and pair[0] == "T":
            parsed = merge_explicit_parameters(parsed, {'T': pair[1]}) if continuous else {**parsed, 'T': pair[1]}
        elif continuous and pair and pair[0].casefold() in ('target', 'min'):
            if pair[0].casefold() == 'target':
                if soft_target is not None and soft_target != pair[1]:
                    raise ValueError('conflicting soft time targets')
                soft_target = pair[1]
            else:
                if hard_minimum is not None and hard_minimum != pair[1]:
                    raise ValueError('conflicting hard time minima')
                hard_minimum = pair[1]
        elif pair and pair[0].casefold() in ("source", "target", "min"):
            # Preserve these semantic controls for the native task interpreter.
            unparsed.append(token)
        else:
            unparsed.append(token)
    if len(selected) > 1:
        raise ValueError("select exactly one depth preset")
    source_policy = None
    if adaptive:
        modes = {part.replace(' ', '').casefold() for part in unparsed} & {'source=off', 'source=auto'}
        if len(modes) > 1:
            raise ValueError('Conflicting source settings')
        if 'source=off' in modes:
            if any(parsed.get('S', {}).values()):
                raise ValueError('Explicit source=off conflicts with a positive S requirement')
            source_policy = 'off'
        elif modes or 'S' in parsed:
            source_policy = 'auto'
    if continuous and hard_minimum is not None:
        parsed = merge_explicit_parameters(parsed, {'T': hard_minimum, 'B': 1})
    elif continuous and soft_target is not None:
        parsed.setdefault('T', soft_target)
        parsed.setdefault('B', 0)
    chosen = selected[0] if selected else "Default"
    catalog = PRESETS if court_mode else _FORMAL_PRESETS if formal_task_parameters else _LEGACY_PRESETS
    baseline = deepcopy(catalog[chosen])
    if governed:
        from .codex_plan import reference
        baseline = reference(chosen)
    elif continuous:
        baseline.update(N=0, R=0, D=0, V=0, L=4, M=1, F=0, C=0)
    baseline["B"] = 0
    if u0_council:
        baseline["U"] = 0
    if chosen == "Light" and not governed:
        baseline.update(T=0, S={"n": 0, "t": 0, "r": 0, "b": 0})
    if project_research and not formal_task_parameters:
        baseline.update(_TASK_DEFAULTS)
    explicit = parsed
    if overrides is not None:
        if not isinstance(overrides, Mapping):
            raise TypeError("overrides must be a mapping")
        if per_model_content and any(isinstance(key, str) and key.casefold() in _CONTENT_NAMES
                                     for key in overrides):
            raise ValueError("Content model authorization must come from the actual invocation header")
        explicit = (merge_explicit_parameters(parsed, overrides) if preference_only
                    else _merge(parsed, overrides))
    values = _merge(baseline, explicit)
    count_parameters = ("N", "R", "D", "V", "M", "B")
    if project_research:
        count_parameters += ("F",)
    if formal_task_parameters:
        count_parameters += ("X",)
    if court_mode:
        count_parameters += ("C",)
    for key in count_parameters:
        value = values[key]
        if type(value) is not int or value < 0:
            raise ValueError(key + " must be a nonnegative integer")
    execution_mode(values['L'], continuous=continuous, l4_only=adaptive)
    if adaptive:
        if explicit.get('B') == 1 and (('T' not in explicit and not autonomous) or (soft_target is not None and hard_minimum is None)):
            raise ValueError('B=1 needs an explicit duration T or min, never a derived or soft target')
        src = explicit.get('S', {})
        if not autonomous and src.get('b') == 1 and 't' not in src:
            raise ValueError('S.b=1 needs an explicit S.t')
    if values["M"] < 1 or values["B"] not in (0, 1):
        raise ValueError("M must be positive and B binary")
    if formal_task_parameters and values["X"] not in (0, 1):
        raise ValueError("X must be binary 0 or 1")
    if court_mode and values["C"] not in (0, 1):
        raise ValueError("C must be binary 0 or 1")
    if u0_council and (type(values["U"]) is not int or values["U"] not in (0, 1)):
        raise ValueError("U must be binary 0 or 1")
    if governed:
        from .codex_plan import check_chat_time
        check_chat_time(values, soft_target)
    if preference_only:
        return {"preset": chosen, "preset_explicit": bool(selected),
                "preference_baseline": baseline, "explicit_overrides": explicit,
                **({"content_model_ceilings_usd": content_ceilings} if per_model_content else {}),
                **({'council_disabled': council_disabled} if council_zero else {}),
                "unparsed_tokens": unparsed,
                **({"source_policy": source_policy} if adaptive else {}),
                "source_default": "TASK_DERIVED" if adaptive else "AUTO" if chosen == "Light" else "REQUIRED",
                "time_default": "TASK_DERIVED" if autonomous else "EXPLICIT_ONLY" if adaptive else "HARD_MINIMA_ONLY" if governed and values['L'] == '1.4' else "TASK_DERIVED_SOFT",
                **({'research_intensity': INTENSITIES[chosen],
                    'soft_time_target': soft_target,
                    'count_defaults': 'TASK_ESTIMATES_WITH_DISTINCT_ROLE_RESPONSIBILITIES' if autonomous else 'EXPLICIT_MINIMA_ADAPTIVE_ESTIMATES' if adaptive else 'TASK_CALIBRATION_REQUIRED' if governed else 'ZERO_MINIMA_NOT_ZERO_WORK',
                    'estimate_revision': 'REASONED_TASK_ADJUSTMENT_PRESERVES_EXPLICIT_REQUIREMENTS'} if continuous else {}),
                "scope": "Preference and explicit input only; Main supplies the initial effective parameters"}
    return {"preset": chosen, "preset_explicit": bool(selected), "parameters": values,
            "parsed_overrides": parsed, "unparsed_tokens": unparsed,
            "source_default": "AUTO" if chosen == "Light" else "REQUIRED",
            "time_default": "TASK_DERIVED_SOFT" if chosen != "Light" else "ZERO_LOWER_BOUND",
            "scope": "Named parameter preview; unparsed text and real task conditions still require native interpretation"}


def preset_catalog(*, u0_council: bool = False, continuous: bool = False, governed: bool = False) -> dict:
    result = {"default": "Default", "presets": deepcopy(PRESETS),
            "task_defaults": {"X": 0, "F": _F_REFERENCES["Default"], "C": 0},
            "task_parameters": ["X", "F", "C"],
            "task_defaults_scope": "Main infers F; X is explicit file delivery; C is binary court mode, Max defaults to 1 and other tiers to 0, explicit C wins",
            "aliases": {"standard": "Light"}, "L": "native L3 in every preset",
            "scope": "Preference baselines for native task inference before INIT",
            "time": "T/t task-derived soft targets unless explicitly specified",
            "budget": "separate real authorization; no automatic paid allocation"}
    if u0_council:
        result["task_parameters"].append("U")
        result["task_defaults"]["U"] = 0
        for baseline in result["presets"].values():
            baseline["U"] = 0
        result["task_defaults_scope"] += "; U independently enables the U0 council only when 1"
    if continuous:
        for baseline in result['presets'].values():
            baseline.update(N=0, R=0, D=0, V=0, L=4, M=1, F=0, C=0)
        result.update(L='4 or 1.4; actual independence recorded separately',
                      research_intensities=dict(INTENSITIES),
                      count_defaults='ZERO_MINIMA_NOT_ZERO_WORK',
                      scope='Qualitative task investment; explicit numeric requirements remain binding')
        result['task_defaults'].update(F=0, C=0)
        result['task_defaults_scope'] = 'F defaults to 0; C defaults to 0 in every tier; X/U require actual source-bound selection'
    if governed:
        from .codex_plan import reference
        result.update(presets={name: reference(name) for name in PRESETS},
                      task_defaults={'X': 0}, count_defaults='TASK_CALIBRATION_REQUIRED',
                      task_defaults_scope='Infer F/C/U from the assessed task; X is source-bound',
                      time='User target or explicit minimum only.')
    return result
