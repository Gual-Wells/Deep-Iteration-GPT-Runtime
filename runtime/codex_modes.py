"""Versioned execution modes. Mode declarations never prove independence."""
from __future__ import annotations

import re


def continuous_generation(p_run: str | None) -> bool:
    if p_run is None:
        return True  # Preview the installed generation; frozen tasks pass a pin.
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', p_run)
    return bool(match and tuple(map(int, match.groups())) >= (3, 0, 0))


def execution_generation(p_run: str | None) -> bool:
    """Known-work closure and Chat exports start at 3.1; keep frozen pins."""
    if p_run is None:
        return True
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', p_run)
    return bool(match and tuple(map(int, match.groups())) >= (3, 1, 0))


def governed_generation(p_run: str | None) -> bool:
    """Task-derived estimates and separately attributable responsibilities."""
    if p_run is None:
        return True
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', p_run)
    return bool(match and tuple(map(int, match.groups())) >= (4, 0, 0))


def execution_mode(value: object, *, continuous: bool) -> int | str:
    if continuous:
        if type(value) is int and value == 4:
            return 4
        if value == '1.4' and type(value) is str:
            return '1.4'
        raise ValueError('this generation supports L=4 or L=1.4; L3 tasks use their original pre-3.0 pin')
    if type(value) is not int or value != 3:
        raise ValueError('Codex requires real native L3 on this frozen pin')
    return 3


INTENSITIES = {
    'Light': '直接解决当前问题，完成必要原件与使用核对。',
    'Less': '深入主要困难及会改变结果的不确定性。',
    'Default': '形成完整成果，研究核心前提、有力反例与竞争路线。',
    'More': '展开有价值的竞争路线和异质材料，让发现改变成果。',
    'Max': '在委托与资源范围内高投入，深入完整候选及决定性争点。',
}


def mode_contract(value: int | str) -> dict:
    return {
        'L': value, 'main': 'CONTINUOUS_RESEARCH_AND_PRODUCTION',
        'collaboration': 'TASK_SELECTED', 'independence': 'ACTUAL_PROVENANCE_ONLY',
        'chat': value == '1.4', 'parallel_reasoning_implied': False,
        'persistent_weight_learning_implied': False,
    }
