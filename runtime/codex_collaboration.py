"""Apply the current user's collaborator selection and derive its duties."""
from __future__ import annotations
import re
from typing import Any, Mapping

FORMAT = 'digr-actual-collaboration-1'
SONNET_MODEL = re.compile(r'anthropic/claude-(?:sonnet-[0-9]+(?:\.[0-9]+)*|[0-9]+(?:\.[0-9]+)*-sonnet)(?:-[0-9]{8})?')
CLAUDE_MODEL = re.compile(r'(?:^|/)claude(?:[-/:]|$)', re.IGNORECASE)
_ANTHROPIC_CLAUDE_MODEL = re.compile(r'anthropic/claude-[a-z0-9][a-z0-9._:-]*')
COUNCIL_ONLY = 'COUNCIL_ONLY'
SONNET_5_5 = 'anthropic/claude-sonnet-5.5'
GEMINI_CARBON = 'google/gemini-4-carbon'
GEMINI_HYDROGEN = 'google/gemini-4-hydrogen'
GEMINI_NEON = 'google/gemini-4-neon'
GROK_4_7 = 'x-ai/grok-4.7'
HYDROGEN_FLEX_ENDPOINT = 'google-ai-studio/flex'
EXTERNAL_MODELS = {'sonnet': SONNET_5_5, 'carbon': GEMINI_CARBON}
_FLEX_EXTERNAL_MODELS = {'sonnet': SONNET_5_5, 'hydrogen': GEMINI_HYDROGEN, 'grok': GROK_4_7}
_NEON_EXTERNAL_MODELS = {'sonnet': SONNET_5_5, 'neon': GEMINI_NEON, 'grok': GROK_4_7}
OPENROUTER_SNAPSHOTS = {
    SONNET_5_5: 'anthropic/claude-sonnet-5.5-20260928',
    GEMINI_CARBON: 'google/gemini-4-carbon-20261110',
    GEMINI_HYDROGEN: 'google/gemini-4-hydrogen-20261112',
    GEMINI_NEON: 'google/gemini-4-neon-20261118',
    GROK_4_7: 'x-ai/grok-4.7-20260916',
}
CLAUDE_LAYER_BY_ROLE = {'council_member': 'COUNCIL', 'consult_guidance': 'CONTENT'}
DOUBLE_COLON_LAYER_CEILINGS_USD = {'COUNCIL': 0.20, 'CONTENT': 1.00}
SHARED_LAYER_CEILINGS_USD = {'COUNCIL': 0.25, 'CONTENT': 1.25}
CONTENT_MODEL_PARAMETERS = ('Claude', 'Gemini', 'Grok')
CONTENT_MODEL_DEFAULT_CEILING_USD = 1.25
FOUNDATION_INTENT_PURPOSE = 'foundation_intent'
FIRST_OPINION_PURPOSE = 'first_opinion'
FIRST_OPINION_NATIVE_WORK_RETURN_PURPOSE = 'first_opinion_native_work_return'
FIRST_OPINION_CEILING_USD = 0.20
FIRST_OPINION_OUTPUT_TOKENS = 16_000
_PIN_VERSION = re.compile(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}')


def _since(p_run: str, introduced: tuple[int, int, int]) -> bool:
    matched = _PIN_VERSION.fullmatch(p_run)
    return bool(matched and tuple(map(int, matched.groups())) >= introduced)


def council_enabled(p_run: str) -> bool:
    return _since(p_run, (0, 16, 0))


def delimiter_policy(p_run: str) -> bool:
    return _since(p_run, (0, 15, 0))


def layered_policy(p_run: str) -> bool:
    return _since(p_run, (1, 0, 0))


def first_opinion_policy(p_run: str) -> bool:
    return _since(p_run, (1, 2, 0))


def double_colon_layer_budget_policy(p_run: str) -> bool:
    return _since(p_run, (1, 2, 1))


def standing_claude_budget_policy(p_run: str) -> bool:
    return _since(p_run, (1, 3, 0))


def native_work_policy(p_run: str) -> bool:
    return _since(p_run, (1, 3, 0))


def foundation_intent_policy(p_run: str) -> bool:
    return _since(p_run, (1, 7, 0))


def parallel_external_policy(p_run: str) -> bool:
    return _since(p_run, (1, 7, 0))


def flex_collaboration_policy(p_run: str) -> bool:
    return _since(p_run, (1, 8, 0))


def peer_collaboration(p_run: str) -> bool:
    return _since(p_run, (1, 9, 0))


def per_model_content_policy(p_run: str) -> bool:
    return _since(p_run, (2, 4, 0))


def neon_collaboration_policy(p_run: str) -> bool:
    return _since(p_run, (2, 4, 1))


def host_support_policy(p_run: str) -> bool:
    return _since(p_run, (2, 4, 2))


def council_zero_parameter(p_run: str) -> bool:
    return _since(p_run, (3, 2, 0))


def default_effort(p_run: str, model: str) -> str:
    if neon_collaboration_policy(p_run) and _ANTHROPIC_CLAUDE_MODEL.fullmatch(model):
        return 'xhigh'
    return 'high'


def external_models(p_run: str) -> Mapping[str, str]:
    if neon_collaboration_policy(p_run):
        return _NEON_EXTERNAL_MODELS
    return _FLEX_EXTERNAL_MODELS if flex_collaboration_policy(p_run) else EXTERNAL_MODELS


def consult_flex_endpoint(p_run: str, model: str) -> str | None:
    gemini = GEMINI_NEON if neon_collaboration_policy(p_run) else GEMINI_HYDROGEN
    if flex_collaboration_policy(p_run) and model == gemini:
        return HYDROGEN_FLEX_ENDPOINT
    return None


def u0_council_parameter(p_run: str) -> bool:
    return _since(p_run, (1, 8, 0))


def require_foundation_intent_enabled(lifecycle: Mapping[str, Any]) -> None:
    if u0_council_parameter(lifecycle['P_run']) and lifecycle['u0_parameter_source']['value'] != 1:
        raise ValueError('The current task requires U=1 to start a U0 council')


def layer_ceilings(p_run: str) -> dict[str, float]:
    if per_model_content_policy(p_run):
        return {'COUNCIL': SHARED_LAYER_CEILINGS_USD['COUNCIL']}
    return SHARED_LAYER_CEILINGS_USD if parallel_external_policy(p_run) else DOUBLE_COLON_LAYER_CEILINGS_USD


def paper_collaborator(p_run: str, model: str) -> bool:
    return bool(SONNET_MODEL.fullmatch(model)) or (
        parallel_external_policy(p_run) and model in external_models(p_run).values())


def priority_collaborator(p_run: str, model: str) -> bool:
    return not peer_collaboration(p_run) and paper_collaborator(p_run, model)


def external_participant(p_run: str, model: str | None) -> str | None:
    return next((name for name, exact in external_models(p_run).items() if exact == model), None)


def authorized_model(p_run: str, model: str) -> bool:
    return bool(_ANTHROPIC_CLAUDE_MODEL.fullmatch(model)) or (
        parallel_external_policy(p_run) and model in external_models(p_run).values())


def content_model_parameter(model: str) -> str | None:
    if _ANTHROPIC_CLAUDE_MODEL.fullmatch(model):
        return 'Claude'
    return {GEMINI_HYDROGEN: 'Gemini', GEMINI_NEON: 'Gemini', GROK_4_7: 'Grok'}.get(model)


def funding_priority(role: str, model: str) -> tuple[bool, int]:
    parameter = content_model_parameter(model)
    rank = CONTENT_MODEL_PARAMETERS.index(parameter) if parameter is not None else len(CONTENT_MODEL_PARAMETERS)
    return role == 'council_member', rank


def observed_model_matches(p_run: str, requested: str, observed: str | None) -> bool:
    if not observed:
        return False
    return observed == requested or (
        parallel_external_policy(p_run) and OPENROUTER_SNAPSHOTS.get(requested) == observed)


def first_opinion_purpose(p_run: str, participant: str | None = None) -> str:
    if not parallel_external_policy(p_run):
        return FIRST_OPINION_PURPOSE
    if participant not in external_models(p_run):
        raise ValueError('A first-opinion claim requires its assigned external collaborator')
    return f'{FIRST_OPINION_PURPOSE}:{participant}'


def require_first_opinion_permission(lifecycle: Mapping[str, Any]) -> None:
    if not first_opinion_policy(lifecycle['P_run']):
        raise ValueError('The first-opinion opportunity requires a frozen Codex 1.2.0+ task')
    if lifecycle.get('claude_policy', {}).get('council_disabled') is True:
        require_council_permission(lifecycle)
    if lifecycle.get('claude_policy', {}).get('mode') != COUNCIL_ONLY:
        if per_model_content_policy(lifecycle['P_run']):
            raise ValueError('The first-opinion opportunity requires the current council-only selection')
        raise ValueError('The first-opinion opportunity requires the current single-colon choice')


def allowed_selections(p_run: str) -> set[str]:
    return {'ALLOW', 'DENY', COUNCIL_ONLY} if layered_policy(p_run) else {'ALLOW', 'DENY'}


def council_permitted(lifecycle: Mapping[str, Any]) -> bool:
    policy = lifecycle.get('claude_policy', {})
    if policy.get('council_disabled') is True:
        return False
    mode = policy.get('mode')
    return mode == 'ALLOW' or (layered_policy(lifecycle['P_run']) and mode == COUNCIL_ONLY)


def require_council_permission(lifecycle: Mapping[str, Any]) -> None:
    if not council_permitted(lifecycle):
        raise ValueError('External council members are disabled by the current task choice; native council remains usable')


def require_claude_permission(p_run: str, model: str, lifecycle: Mapping[str, Any], *,
                              participation_role: str = 'consult_guidance') -> None:
    """No credentials, reservations or transport before a current allow choice.

    Local source-bound records are not user authentication. Send admission
    also checks the budget policy of the frozen task.
    """
    if layered_policy(p_run):
        policy = lifecycle.get('claude_policy', {})
        if participation_role == 'council_member':
            require_council_permission(lifecycle)
            if (policy['mode'] == COUNCIL_ONLY
                    and not CLAUDE_MODEL.search(model)
                    and not (parallel_external_policy(p_run) and model in external_models(p_run).values())):
                raise ValueError('The council-only wallet grant covers the task’s external members')
        elif per_model_content_policy(p_run):
            parameter = content_model_parameter(model)
            if (participation_role != 'consult_guidance' or policy.get('mode') != 'ALLOW'
                    or policy.get('content_model_ceilings_usd', {}).get(parameter, 0) <= 0):
                raise ValueError(f'Formal content participation for {model} requires its own Claude, Gemini or Grok parameter with a positive budget')
        elif participation_role != 'consult_guidance' or policy.get('mode') != 'ALLOW':
            raise ValueError('Formal content participation requires the current two-layer DIGR:: choice')
        if standing_claude_budget_policy(p_run) and not authorized_model(p_run, model):
            supported = 'configured Anthropic Claude models'
            if parallel_external_policy(p_run):
                supported += ' and the external collaborators defined by the frozen pin'
            raise ValueError(f'Standing layer authority covers {supported}')
    elif delimiter_policy(p_run) and CLAUDE_MODEL.search(model):
        if lifecycle.get('claude_policy', {}).get('mode') != 'ALLOW':
            raise ValueError('Claude is disabled by the current task choice; DIGR:: permits Claude, DIGR: does not')


def unified(p_run: str) -> bool:
    return _since(p_run, (0, 14, 0))


def requirements(p_run: str, model: str, paper_scope: Mapping[str, Any] | None, *,
                 participation_role: str = 'consult_guidance',
                 council_scope: Mapping[str, Any] | None = None) -> dict | None:
    if participation_role not in {'consult_guidance', 'council_member'}:
        raise ValueError('Unknown collaboration participation role')
    if participation_role == 'council_member':
        if not council_enabled(p_run) or paper_scope is not None or not isinstance(council_scope, Mapping):
            raise ValueError('Council members require the current council profile and a member scope')
    elif council_scope is not None:
        raise ValueError('Formal Consult cannot inherit a council member identity')
    if not unified(p_run):
        return None
    sonnet = bool(SONNET_MODEL.fullmatch(model))
    priority = priority_collaborator(p_run, model)
    participant = external_participant(p_run, model) if parallel_external_policy(p_run) else None
    content_author = 'sonnet' if sonnet else participant
    protocols = ['codex/CONSULT.md', 'codex/SPLIT.md', 'codex/PERMISSIONS.md']
    if participation_role == 'council_member':
        protocols = ['codex/COUNCIL.md', 'codex/COLLABORATION.md', 'codex/SPLIT.md', 'codex/PERMISSIONS.md']
    if paper_scope is not None:
        if not paper_collaborator(p_run, model):
            raise ValueError('Selected paper content driving requires a supported canonical authoring model')
        protocols += ['paper/PROTOCOL.md', 'paper/DATA.md', 'paper/PDF_DESIGN.md']
    result = {'format': FORMAT, 'entrypoint': 'DIGR', 'selection_basis': 'ACTUAL_REQUEST_MODEL_AND_SCOPE',
            'requested_model': model, 'sonnet_selected': sonnet,
            'content_relationship': ('COUNCIL_MEMBER_RESEARCH' if participation_role == 'council_member' else
                                     f'{content_author.upper()}_NATIVE_PAPER' if paper_scope is not None else
                                     f'{content_author.upper()}_CONTENT_GUIDANCE' if content_author else
                                     'ORDINARY_CONTENT_COLLABORATION'),
            'paper_scope': dict(paper_scope) if paper_scope is not None else None, 'protocols': protocols,
            'engineering': ['source_preparation', 'native_split', 'public_relay',
                            'budget_and_recovery', 'native_production_and_delivery'],
            'participation_status': 'PREPARED_NOT_SENT', 'fee_authorization': False,
            'scope': 'derived duties; credentials, aliases and a prepared record do not prove actual participation'}
    if council_enabled(p_run):
        result['participation_role'] = participation_role
        result['council_scope'] = dict(council_scope) if council_scope is not None else None
        result['subjective_guidance_priority'] = participation_role == 'consult_guidance' and priority
        if parallel_external_policy(p_run):
            result['external_participant'] = content_author
        if peer_collaboration(p_run):
            result['decision_weight'] = 'EQUAL_TO_NATIVE_ON_THE_SAME_SCOPE'
    if layered_policy(p_run):
        result['claude_layer'] = CLAUDE_LAYER_BY_ROLE[participation_role]
    return result
