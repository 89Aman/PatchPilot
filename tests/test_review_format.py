from app.github_auth import strip_emojis
from app.llm import _excerpt_file_lines_safely
from app.review_format import cell, details, diagram, render_review

def test_markdown_boundaries():
    value='| Bugs | 1 |\n\n### Findings'
    assert strip_emojis(value)==value
    value=details('Architecture',diagram('sequenceDiagram\n A->>B: Hello'))
    assert '</summary>\n\n```mermaid' in strip_emojis(value)

def test_diagram_fences():
    assert diagram('```mermaid\nflowchart LR\n A-->B\n```').count('```')==2
    assert 'unavailable' in diagram('```mermaid\nflowchart LR')
    assert 'unavailable' in diagram('pie\n title Unsupported')
    assert 'unavailable' in diagram('')
    assert cell('a|b\nc')=='a&#124;b c'


def test_render_review_preserves_disclosures_after_summary_truncation():
    summary = (
        "First sentence explains the change. "
        "Second sentence covers worker wakeups. "
        "Third sentence notes validation hints. "
        "Fourth sentence is extra detail that gets shortened. "
        "Redacted locations were excluded from source-dependent analysis. "
        "Review coverage is limited; omitted code was not analyzed."
    )
    rendered = render_review({
        "verdict": "WARN",
        "commit_sha": "08996e6d51d3",
        "summary": summary,
        "findings": [],
    })
    assert "First sentence explains the change." in rendered
    assert "Third sentence notes validation hints." in rendered
    assert "Fourth sentence is extra detail" not in rendered
    assert "Redacted locations were excluded from source-dependent analysis." in rendered
    assert "Review coverage is limited; omitted code was not analyzed." in rendered


def test_excerpt_places_omission_notice_at_middle_gap():
    lines = [f"[L{i}] +line_{i} = {'x' * 30}" for i in range(1, 41)]
    excerpt = _excerpt_file_lines_safely(lines, budget_chars=450)
    out_lines = excerpt.splitlines()
    assert len(excerpt) <= 450
    notice_idx = out_lines.index("[Coverage limited: lines omitted]")
    assert 0 < notice_idx < len(out_lines) - 1
    assert out_lines[0].startswith("[L1] ")
    assert out_lines[-1].startswith("[L40] ")


def test_excerpt_oversized_edge_line_marks_omitted_boundary():
    leading = _excerpt_file_lines_safely(["X" * 45, "short_line_1", "short_line_2"], budget_chars=65)
    assert leading == "[Coverage limited: lines omitted]\nshort_line_1\nshort_line_2"

    trailing = _excerpt_file_lines_safely(["short_line_1", "short_line_2", "X" * 45], budget_chars=65)
    assert trailing == "short_line_1\nshort_line_2\n[Coverage limited: lines omitted]"
