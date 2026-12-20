"""Versioned execution modes. Mode declarations never prove independence."""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
import re


_PIN = re.compile(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}')


def _generation(p_run: str | None, minimum: tuple[int, int, int]) -> bool:
    if p_run is None:
        return True
    match = _PIN.fullmatch(p_run)
    return bool(match and tuple(map(int, match.groups())) >= minimum)


def continuous_generation(p_run: str | None) -> bool:
    return _generation(p_run, (3, 0, 0))


def execution_generation(p_run: str | None) -> bool:
    """Known-work closure and Chat exports start at 3.1; keep frozen pins."""
    return _generation(p_run, (3, 1, 0))


def governed_generation(p_run: str | None) -> bool:
    """Task-derived estimates and separately attributable responsibilities."""
    return _generation(p_run, (4, 0, 0))


def hosted_live_generation(p_run: str | None) -> bool:
    return _generation(p_run, (4, 0, 1))


def fifth_generation(p_run: str | None) -> bool:
    return _generation(p_run, (5, 0, 0))


def sixth_generation(p_run: str | None) -> bool:
    return _generation(p_run, (6, 0, 0))


def autonomous_generation(p_run: str | None) -> bool:
    return _generation(p_run, (6, 1, 0))


def addon_generation(p_run: str | None) -> bool:
    return _generation(p_run, (6, 2, 0))


@lru_cache(maxsize=1)
def _installed_version() -> str:
    return (Path(__file__).resolve().parents[1] / 'codex' / 'VERSION').read_text(encoding='utf-8').strip()


def validate_executor(p_run: str) -> None:
    """Enforce the host selection and reject unsupported protocol generations."""
    selected = os.environ.get('DIGR_SELECTED_EXECUTOR_PIN')
    if selected is not None and selected != p_run:
        raise ValueError('The selected executor pin differs from the stored task pin')
    if hosted_live_generation(p_run) and p_run.split('@', 1)[0] != _installed_version():
        raise ValueError('Use an executor with the same DIGR protocol version and acquired commit')


def execution_mode(value: object, *, continuous: bool, l4_only: bool = False) -> int | str:
    if l4_only and (type(value) is not int or value != 4):
        raise ValueError('DIGR 6 requires L=4. Resume earlier tasks with their original executor.')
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
