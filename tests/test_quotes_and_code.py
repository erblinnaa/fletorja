"""Citatet duhet të jenë të vërteta, dhe kodi të shfaqet me rreshta."""

import pytest

from app.ai.document import chunk_text, normalize_text, quoted_in_source
from app.ai.service import AIService
from app.summary_format import parse_summary, tidy_code

MATERIAL = (
    "JVM është interpretuesi i Java-s.\n"
    "Ai e lexon bytecode-in dhe e ekzekuton programin në çdo sistem.\n"
    "public class GameStart {\n"
    "public static void main(String[] args) {\n"
    'System.out.println("Start game");\n'
    "}\n"
    "}\n"
)
ONE_LINE = 'public class GameStart { public static void main(String[] args) { System.out.println("Start game"); } }'
LAID_OUT = (
    "public class GameStart {\n"
    "    public static void main(String[] args) {\n"
    '        System.out.println("Start game");\n'
    "    }\n"
    "}"
)


def test_only_word_for_word_quotes_are_accepted():
    assert quoted_in_source(MATERIAL, '"JVM është interpretuesi i Java-s."')
    assert quoted_in_source(MATERIAL, "Ai e lexon bytecode-in dhe\ne ekzekuton programin")
    # E njëjta fjalor, por fjali që materiali nuk e ka.
    assert not quoted_in_source(MATERIAL, "JVM është interpretuesi i Java-s dhe e ekzekuton programin.")


def test_model_sees_the_line_breaks_of_the_material():
    text = normalize_text(MATERIAL)
    assert "public class GameStart {\npublic static void main" in text
    assert "\n".join(chunk_text(text, 60)).count("System.out") == 1


@pytest.mark.parametrize("material", [MATERIAL, ""])
def test_one_line_code_gets_lines_and_indentation(material):
    assert tidy_code(ONE_LINE, material) == LAID_OUT


def test_braces_inside_strings_loops_and_arrays_are_not_split():
    code = 'for (int i = 0; i < 3; i++) { String s = "a;{b}"; int[] a = {1, 2}; if (i > 0) { x(); } else { y(); } }'
    assert tidy_code(code) == (
        "for (int i = 0; i < 3; i++) {\n"
        '    String s = "a;{b}";\n'
        "    int[] a = {1, 2};\n"
        "    if (i > 0) {\n"
        "        x();\n"
        "    } else {\n"
        "        y();\n"
        "    }\n"
        "}"
    )


def test_old_summary_is_repaired_when_shown():
    summary = (
        "Titulli\n\nShembuj praktikë:\n- Kodi burimor: " + ONE_LINE + "\n\n"
        "Prova nga materiali:\n"
        '- "JVM është interpretuesi i Java-s."\n'
        '- "Kjo fjali është shpikur nga modeli."'
    )
    blocks = parse_summary(summary, MATERIAL)
    assert ("list", ["Kodi burimor:"]) in blocks and ("code", LAID_OUT) in blocks
    assert ("list", ['"JVM është interpretuesi i Java-s."']) in blocks
    assert "shpikur" not in str(blocks)

    only_fake = "Titulli\n\nProva nga materiali:\n- \"Shpikje e plotë.\""
    assert ("heading", "Prova nga materiali") not in parse_summary(only_fake, MATERIAL)


def test_summary_without_any_real_quote_has_no_proof_section():
    answer = {
        "title": "JVM",
        "key_points": ["JVM është interpretuesi i Java-s.", "Ai e ekzekuton programin."],
        "concepts": ["JVM", "bytecode"],
        "source_excerpts": ["Java ekzekutohet nga JVM në çdo sistem."],
    }

    class Provider:
        def generate_json(self, system_prompt, user_prompt):
            return answer

    summary = AIService(Provider(), max_attempts=2).summarize_material(MATERIAL)
    assert "Prova nga materiali" not in summary
