"""Render the versioned report intended for the conversation response body.

This checks a selected Markdown document, not a host UI event, factual accuracy,
or whether the model actually pasted that document into its final response.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from html import escape
from html.parser import HTMLParser
import re


SECTIONS = (
    ('result', '结果'),
    ('key_changes', '关键变化'),
    ('work_process', '工作过程'),
    ('argument_scope', '论证与适用范围'),
    ('parameters', '参数'),
)
LEGACY_SCOPE = ('verification_limits', '核验与限制')
ERROR_SECTION = ('execution_errors', '执行报错')
ERROR_REPORT_SCHEMA = 3
CONTINUOUS_REPORT_SCHEMA = 4
_ERROR_STATUS = {'RECOVERED': '已恢复', 'OPEN': '未解决', 'BLOCKED': '受阻'}
_ERROR_FIELDS = ('id', 'stage', 'problem', 'impact', 'status', 'handling')
_ERROR_HEADER = '| 顺序 | 阶段 | 问题 | 影响 | 状态 | 处理 |'
_NO_ERRORS = '未记录执行报错。'


def ordered_error_policy(p_run: str) -> bool:
    from .codex_collaboration import _since
    return _since(p_run, (1, 9, 0))


def execution_error(item: Mapping[str, object]) -> dict[str, str]:
    if not isinstance(item, Mapping) or set(item) != set(_ERROR_FIELDS):
        raise ValueError('execution error needs id, stage, problem, impact, status and handling')
    if any(not isinstance(item[key], str) or not item[key].strip() for key in _ERROR_FIELDS):
        raise ValueError('execution error fields must be nonempty public text')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', item['id']):
        raise ValueError('execution error id must be a stable simple identifier')
    if item['status'] not in _ERROR_STATUS:
        raise ValueError('execution error status must be RECOVERED, OPEN or BLOCKED')
    return {key: item[key].strip() for key in _ERROR_FIELDS}


def render_execution_errors(items: Sequence[Mapping[str, object]]) -> str:
    if not isinstance(items, list):
        raise ValueError('a current ordered execution error list is required')
    if not items:
        return _NO_ERRORS
    lines = [_ERROR_HEADER, '| --- | --- | --- | --- | --- | --- |']
    substitutions = str.maketrans({char: '\\' + char for char in '\\[]*_\x60'} | {'|': '&#124;'})
    for number, item in enumerate(items, 1):
        row = execution_error(item)
        cells = (str(number), row['stage'], row['problem'], row['impact'],
                 _ERROR_STATUS[row['status']], row['handling'])
        # Keep observed text literal and on one table row.
        plain = [escape(' '.join(cell.split()), quote=False).translate(substitutions) for cell in cells]
        lines.append('| ' + ' | '.join(plain) + ' |')
    return '\n'.join(lines)


def response_sections(data: Mapping[str, object]):
    """Select the declared field without inventing an analysis classification."""
    if 'argument_scope' in data and 'verification_limits' in data:
        raise ValueError('provide argument_scope or legacy verification_limits, not both')
    fourth = LEGACY_SCOPE if 'verification_limits' in data else SECTIONS[3]
    tail = (ERROR_SECTION,) if data.get('schema_version') == ERROR_REPORT_SCHEMA else ()
    return SECTIONS[:3] + (fourth,) + SECTIONS[4:] + tail


def _prose_lines(text: str):
    """Yield Markdown lines outside fenced code; keep their original indices."""
    fence_char, fence_size = '', 0
    for index, line in enumerate(text.splitlines()):
        stripped = line.lstrip(' ')
        indent = len(line) - len(stripped)
        if indent <= 3 and stripped[:1] in ('`', '~'):
            char = stripped[0]
            size = len(stripped) - len(stripped.lstrip(char))
            if size >= 3:
                if not fence_char:
                    fence_char, fence_size = char, size
                    continue
                if char == fence_char and size >= fence_size and not stripped[size:].strip():
                    fence_char, fence_size = '', 0
                    continue
        if not fence_char:
            yield index, line
    if fence_char:
        raise ValueError('unclosed Markdown code fence')


def _without_inline_code(line: str) -> str:
    """Ignore matched CommonMark backtick spans, including literal HTML samples."""
    pieces = []
    cursor = 0
    while cursor < len(line):
        start = line.find('`', cursor)
        if start < 0:
            pieces.append(line[cursor:])
            break
        pieces.append(line[cursor:start])
        end_run = start
        while end_run < len(line) and line[end_run] == '`':
            end_run += 1
        marker = line[start:end_run]
        close = end_run
        while True:
            close = line.find(marker, close)
            if close < 0:
                pieces.append(line[start:])
                return ''.join(pieces)
            after = close + len(marker)
            if (close == 0 or line[close - 1] != '`') and (after == len(line) or line[after] != '`'):
                cursor = after
                break
            close = after
    return ''.join(pieces)


def _without_angle_link_destinations(text: str) -> str:
    """Angle-wrapped Markdown destinations are link syntax, not raw HTML.

    The return writer emits this form for local artifacts, including Windows
    drive paths and filenames with spaces. Keep labels and surrounding prose
    visible to the HTML check; only remove a complete destination token.
    """
    return re.sub(r'(?<!\\)(\]\([ \t]*)<[^<>\r\n]*>([ \t]*\))', r'\1\2', text)


class _RawHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.found = False

    def handle_starttag(self, tag, attrs):
        # Markdown URL autolinks are prose, not HTML containers.
        # HTMLParser also treats <user@example.org> as a tag, whereas Markdown
        # renders that syntax as an email autolink; @ cannot name an HTML tag.
        if '@' not in tag and not tag.startswith(('https:', 'http:', 'mailto:')):
            self.found = True

    def handle_endtag(self, tag):
        self.found = True

    def handle_comment(self, data):
        self.found = True


def _has_work_table(text: str) -> bool:
    """Recognize a Markdown table with a fact row, without interpreting facts."""
    lines = [line.strip() for _, line in _prose_lines(text)]
    cells = lambda line: [cell.strip() for cell in re.split(r'(?<!\\)\|', line.strip('|'))]
    for index in range(1, len(lines) - 1):
        header, divider, row = lines[index - 1:index + 2]
        if '|' not in header or '|' not in divider or '|' not in row:
            continue
        columns = cells(divider)
        if (len(columns) >= 2 and len(cells(header)) == len(columns)
                and all(re.fullmatch(r':?-+:?', cell) for cell in columns)
                and any(cells(row))):
            return True
    return False


def validate_response(text: str, *, schema_version: int = 2) -> None:
    """Check the ordered, nonempty level-two sections and no raw prose HTML.

    Subheadings and literal code are allowed. Artifact links are allowed. This
    function deliberately does not guess whether a linked artifact replaces an
    explanation, certify parameter responsibility, or claim UI enforcement.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError('response must be nonempty Markdown text')
    if schema_version == CONTINUOUS_REPORT_SCHEMA:
        # A real task may require headings, tables, HTML samples or equations.
        # No ceremonial envelope is a completion condition in generation 3.
        list(_prose_lines(text))
        return
    lines = text.splitlines()
    headings = []
    parser = _RawHTML()
    prose = []
    for index, line in _prose_lines(text):
        stripped = line.lstrip(' ')
        if len(line) - len(stripped) <= 3:
            if stripped.startswith('## ') and not stripped.startswith('### '):
                headings.append((index, stripped[3:].strip()))
            elif stripped.startswith('# '):
                raise ValueError('use level-two report sections; subheadings start at level three')
            prose.append(line)
    parser.feed(_without_angle_link_destinations(_without_inline_code('\n'.join(prose))))
    parser.close()
    if parser.found:
        raise ValueError('raw HTML cannot carry the response report; quote code samples as Markdown code')
    titles = tuple(title for _, title in headings)
    sections = SECTIONS + ((ERROR_SECTION,) if schema_version == ERROR_REPORT_SCHEMA else ())
    current_titles = tuple(title for _, title in sections)
    legacy_titles = current_titles[:3] + (LEGACY_SCOPE[1],) + current_titles[4:]
    if titles not in (current_titles, legacy_titles):
        raise ValueError('response needs ordered sections: ' + ' -> '.join(current_titles))
    if any(line.strip() for line in lines[:headings[0][0]]):
        raise ValueError('the response starts with the result section, without an outer code fence or preface')
    for position, (start, title) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        if not any(line.strip() for line in lines[start + 1:end]):
            raise ValueError('empty response section: ' + title)
    work = '\n'.join(lines[headings[2][0] + 1:headings[3][0]])
    if not _has_work_table(work):
        raise ValueError('work process needs a readable Markdown time/work table; unknown times may be explicit')
    if schema_version == ERROR_REPORT_SCHEMA:
        errors = '\n'.join(lines[headings[-1][0] + 1:]).strip()
        if errors != _NO_ERRORS and (not errors.startswith(_ERROR_HEADER + '\n') or not _has_work_table(errors)):
            raise ValueError('execution error section needs the ordered error table or explicit empty report')


def render_response(data: Mapping[str, object]) -> str:
    """Preserve authored Markdown inside a fixed, small report envelope."""
    if data.get('schema_version') == CONTINUOUS_REPORT_SCHEMA:
        result = data.get('result')
        if not isinstance(result, str) or not result.strip():
            raise ValueError('explicit result Markdown is required')
        parts = [result.strip()]
        for field, title in SECTIONS[1:]:
            value = data.get(field)
            if value:
                if not isinstance(value, str):
                    raise ValueError(field + ' must be public Markdown text')
                parts.append('**' + title + '**\n\n' + value.strip())
        errors = data.get('execution_errors', [])
        if errors:
            parts.append('**执行报错**\n\n' + render_execution_errors(errors))
        text = '\n\n'.join(parts) + '\n'
        validate_response(text, schema_version=CONTINUOUS_REPORT_SCHEMA)
        return text
    parts = []
    for field, title in response_sections(data):
        body = data.get(field)
        if field == ERROR_SECTION[0]:
            body = render_execution_errors(body)
        if not isinstance(body, str) or not body.strip():
            raise ValueError('explicit Markdown body required for ' + field)
        parts.append('## ' + title + '\n\n' + body.strip())
    text = '\n\n'.join(parts) + '\n'
    validate_response(text, schema_version=data.get('schema_version', 2))
    return text


def render_work_table(rows: Sequence[tuple[str, str]]) -> str:
    """Render selected time/work facts; never derive durations or fill gaps."""
    if not rows:
        raise ValueError('select work rows, using an explicit unknown time when necessary')
    lines = ['| 时间／记录范围 | 工作与后果 |', '| --- | --- |']
    for row in rows:
        if len(row) != 2 or any(not isinstance(cell, str) or not cell.strip() for cell in row):
            raise ValueError('each work row needs a nonempty time/range and work description')
        # A table cell stays on one physical line; numeric pipe entities remain
        # literal characters to the reader rather than becoming column breaks.
        cells = [' '.join(cell.splitlines()).strip().replace('|', '&#124;') for cell in row]
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)
