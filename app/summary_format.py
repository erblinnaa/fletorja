"""Teksti i përmbledhjes: si shkruhet kodi brenda tij dhe si ndahet për shfaqje."""

import re

from .ai.document import quoted_in_source


FENCE = "```"


def looks_like_code(value: str) -> bool:
    """Dallon kodin nga fjalitë shqipe, edhe kur modeli nuk e ka shënuar."""
    if "{" in value and "}" in value and (";" in value or "\n" in value):
        return True
    if "\n" in value and re.search(
        r"(?m)^\s*(def |class |import |from \S+ import |for .*:$|while .*:$|if .*:$|return )|;\s*$",
        value,
    ):
        return True
    return value.count(";") >= 2 and "=" in value and "(" in value


def _fenced(code: str) -> str:
    return f"{FENCE}\n{code}\n{FENCE}"


def restore_line_breaks(code: str) -> str:
    r"""Disa modele e shkruajnë ndërrimin e rreshtit si dy shenjat \ dhe n.

    Kur kodi nuk ka asnjë rresht të vërtetë, ato kthehen në rresht të ri,
    përveç brenda vargjeve të kodit (p.sh. "Rreshti\n" në Java).
    """
    if "\n" in code or "\\n" not in code:
        return code
    return re.sub(r'("(?:\\.|[^"\\])*")|\\n', lambda m: m[1] or "\n", code)


def format_example(item: str) -> list[str]:
    """Një shembull si rreshta të përmbledhjes: pika teksti dhe blloqe kodi."""
    restored = restore_line_breaks(item)
    if looks_like_code(restored):
        item = restored
    parts = item.replace("\r\n", "\n").split(FENCE)
    lines = []
    for index, part in enumerate(parts):
        inside_fence = index % 2 == 1
        if inside_fence:
            # Rreshti i parë mund të jetë vetëm emri i gjuhës, p.sh. "java".
            part = re.sub(r"\A[ \t]*[\w+#-]*[ \t]*\n", "", part)
        part = part.strip("\n")
        if not part.strip():
            continue
        if inside_fence or looks_like_code(part):
            lines.append(_fenced(part.rstrip()))
        else:
            lines.append(f"- {one_line(part)}")
    return lines


def _split_statements(code: str) -> str:
    """Vendos rreshta te kodi me kllapa që erdhi i tëri në një rresht."""
    out, stack, depth, inline = [], [], 0, 0
    index, size = 0, len(code)

    def newline():
        while out and out[-1] == " ":
            out.pop()
        if out and out[-1] != "\n":
            out.append("\n")

    while index < size:
        char = code[index]
        if char in "\"'":
            end = index + 1
            while end < size and code[end] != char:
                end += 2 if code[end] == "\\" else 1
            out.extend(code[index : end + 1])
            index = end + 1
            continue
        if code.startswith("/*", index):
            end = code.find("*/", index + 2)
            end = size if end < 0 else end + 2
            out.extend(code[index:end])
            index = end
            continue
        # Komenti // në një rresht të vetëm e gëlltit gjithë pjesën tjetër.
        if code.startswith("//", index):
            out.extend(code[index:])
            break

        if char == " " and (not out or out[-1] == "\n"):
            index += 1
            continue
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1

        if char == "{":
            previous = "".join(out).rstrip()
            # Vlerat e një vargu, p.sh. int[] a = {1, 2}; mbeten në një rresht.
            if inline or previous.endswith(("=", "]", "{}")):
                inline += 1
                out.append(char)
            elif code[index + 1 :].lstrip().startswith("}"):
                out.append("{}")
                index = code.index("}", index) + 1
                newline()
                continue
            else:
                out.append(char)
                stack.append(depth)
                depth = 0
                newline()
        elif char == "}":
            if inline:
                inline -= 1
                out.append(char)
            else:
                newline()
                out.append(char)
                depth = stack.pop() if stack else 0
                rest = code[index + 1 :].lstrip()
                if rest.startswith(("else", "catch", "finally")):
                    out.append(" ")
                    index = size - len(rest)
                    continue
                elif not rest.startswith((";", ",", ")")):
                    newline()
        elif char == ";" and depth == 0 and not inline:
            out.append(char)
            newline()
        else:
            out.append(char)
        index += 1

    return "".join(out).strip()


def _indent(code: str) -> str:
    """Zhvendosja sipas kllapave, për kodin që e ka humbur (p.sh. nga PDF-ja)."""
    lines, level = [], 0
    for line in code.split("\n"):
        line = line.strip()
        bare = re.sub(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//.*""", "", line)
        level_here = level - 1 if bare.startswith("}") else level
        lines.append("    " * max(level_here, 0) + line if line else "")
        level += bare.count("{") - bare.count("}")
    return "\n".join(lines)


def _from_material(code: str, material: str) -> str | None:
    """I njëjti kod siç është te materiali, me rreshtat e vet."""
    tokens = re.findall(r"\w+|[^\w\s]", code)
    if len(tokens) < 4 or not material:
        return None
    match = re.search(r"\s*".join(map(re.escape, tokens)), material.replace("\r\n", "\n"))
    return match[0] if match and "\n" in match[0] else None


def tidy_code(code: str, material: str = "") -> str:
    """Kodi për shfaqje: me rreshta dhe zhvendosje, pa ndryshuar asnjë shenjë tjetër."""
    if "\n" not in code.strip():
        original = _from_material(code, material)
        if original:
            code = original
        elif "{" in code or code.count(";") > 1:
            code = _split_statements(code)
    if "{" in code and not re.search(r"(?m)^[ \t]+\S", code):
        code = _indent(code)
    return code


# "Kodi burimor: public class ..." -> përshkrimi mbetet tekst, pjesa tjetër është kod.
_LABEL = re.compile(r"\A([^{};=()\n\"]{2,60}):[ \t]+(?=\S)")


def one_line(value: str) -> str:
    return " ".join(value.split())


def parse_summary(summary: str, material: str = "") -> list[tuple]:
    """Kthen blloqet: ("title" | "heading" | "paragraph" | "code", tekst) ose ("list", [pika])."""
    lines = summary.replace("\r\n", "\n").split("\n")
    blocks, paragraph, items = [], [], []

    def flush():
        if paragraph:
            blocks.append(("paragraph", "\n".join(paragraph)))
            paragraph.clear()
        plain = []
        for item in items:
            # Përmbledhjet e vjetra e kanë kodin si pikë të zakonshme.
            if looks_like_code(item):
                label = _LABEL.match(item)
                if label:
                    plain.append(label[1] + ":")
                    item = item[label.end() :]
                if plain:
                    blocks.append(("list", list(plain)))
                    plain.clear()
                blocks.append(("code", tidy_code(item, material)))
            else:
                plain.append(item)
        if plain:
            blocks.append(("list", plain))
        items.clear()

    starts_section = True
    index = 0
    while index < len(lines):
        line = lines[index]
        following = lines[index + 1].strip() if index + 1 < len(lines) else ""
        if line.strip().startswith(FENCE):
            flush()
            code = []
            index += 1
            while index < len(lines) and lines[index].strip() != FENCE:
                code.append(lines[index])
                index += 1
            blocks.append(("code", tidy_code("\n".join(code), material)))
        elif not line.strip():
            flush()
            starts_section = True
            index += 1
            continue
        elif starts_section and line.endswith(":") and not line.startswith("- ") and following:
            blocks.append(("heading", line[:-1]))
        elif not blocks and not paragraph and not items and not following:
            blocks.append(("title", line))
        elif line.startswith("- "):
            if paragraph:
                flush()
            items.append(line[2:])
        elif items:
            items[-1] += "\n" + line
        else:
            paragraph.append(line)
        starts_section = False
        index += 1

    flush()
    return _drop_unquoted(blocks, material) if material else blocks


def _drop_unquoted(blocks: list[tuple], material: str) -> list[tuple]:
    """Përmbledhjet e vjetra mund të kenë citate që s'janë te materiali."""
    result, proofs = [], False
    for kind, content in blocks:
        if kind == "heading":
            proofs = content == "Prova nga materiali"
        elif proofs and kind == "list":
            content = [item for item in content if quoted_in_source(material, item)]
            if not content:
                result.pop()  # edhe titulli i seksionit
                continue
        result.append((kind, content))
    return result
