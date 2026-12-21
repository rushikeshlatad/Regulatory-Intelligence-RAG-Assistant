import json
import re
import uuid
from config import RAW_JSON_PATH, STRUCTURED_JSON_PATH


# These patterns are intentionally conservative. Numbering is interpreted
# together with the current hierarchy, not by regex alone.
CHAPTER_RE = re.compile(r"^\s*CHAPTER\s+([IVXLCDM]+)\s*$", re.I)
REG_RE = re.compile(r"^\s*(\d+[A-Z]?)\.\s*(.*)$", re.I)
PAREN_NUM_RE = re.compile(r"^\s*\((\d+[A-Z]?)\)\s*(.*)$", re.I)
PAREN_ALPHA_RE = re.compile(r"^\s*\(([a-z])\)\s*(.*)$")
PAREN_ROMAN_RE = re.compile(r"^\s*\(([ivxlcdm]+)\)\s*(.*)$", re.I)
ROMAN_DOT_RE = re.compile(r"^\s*([ivxlcdm]+)\.\s+(.*)$", re.I)
PROVISO_RE = re.compile(
    r"^\s*(Provided\s+further\s+that|Provided\s+that|Explanation|Illustration)\b\s*[:.]?\s*(.*)$",
    re.I
)
AMENDMENT_RE = re.compile(
    r"^\s*\[?\s*(Inserted|Substituted|Omitted|Renumbered|Modified|"
    r"Words .* omitted|The words .* omitted)\b",
    re.I
)
FOOTNOTE_RE = re.compile(r"^\s*(\d{1,4})\s*$")


def node(node_type, number=None, title=None, page=None):
    return {
        "id": str(uuid.uuid4()),
        "type": node_type,
        "number": number,
        "title": title,
        "text": "",
        "page_start": page,
        "page_end": page,
        "children": [],
        "references": [],
        "amendment_notes": []
    }


def append_text(n, text, page):
    if not text:
        return
    n["text"] = (n["text"] + " " + text).strip()
    if n["page_start"] is None:
        n["page_start"] = page
    n["page_end"] = page


def extract_references(text):
    """Extract candidate references. Resolution is a separate later step."""
    patterns = {
        "regulation": r"\bregulations?\s+\d+[A-Z]?(?:\s*\([^)]+\))*",
        "section": r"\bsections?\s+\d+[A-Z]?(?:\s*\([^)]+\))*",
        "sub_section": r"\bsub-sections?\s*\([^)]+\)",
        "clause": r"\bclauses?\s*\([a-z]\)",
        "schedule": r"\bschedules?\s+[IVXLCDM\d]+",
        "rule": r"\brules?\s+\d+[A-Z]?(?:\s*\([^)]+\))*",
        "chapter": r"\bchapters?\s+[IVXLCDM\d]+"
    }
    refs = []
    for kind, pattern in patterns.items():
        for match in re.finditer(pattern, text, re.I):
            refs.append({
                "type": kind,
                "reference_text": match.group(0),
                "target_id": None,
                "resolved": False
            })
    return refs


def parse_document(raw_pages):
    document = {
        "document_title": "SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015",
        "amendment_status_as_printed": "Amended up to January 22, 2026",
        "source_pdf_pages": len(raw_pages),
        "chapters": [],
        "unclassified_sections": [],
        "footnotes": [],
        "annexure_lines": [],
        "parser_warnings": []
    }

    chapter = None
    regulation = None
    current_subreg = None
    current_clause = None
    current_subclause = None
    current_deep = None
    pending_heading = []
    current_page = 1
    last_regulation_numeric = 0
    annexure_mode = False

    def active_parent():
        return current_deep or current_subclause or current_clause or current_subreg or regulation

    def reset_below(level):
        nonlocal current_subreg, current_clause, current_subclause, current_deep
        if level == "regulation":
            current_subreg = current_clause = current_subclause = current_deep = None
        elif level == "subreg":
            current_clause = current_subclause = current_deep = None
        elif level == "clause":
            current_subclause = current_deep = None
        elif level == "subclause":
            current_deep = None

    for page_obj in raw_pages:
        current_page = page_obj["page"]
        for line_obj in page_obj["lines"]:
            text = line_obj["text"].strip()
            if not text:
                continue

            # Preserve likely footnotes as their own objects.
            if line_obj.get("likely_footnote"):
                document["footnotes"].append({
                    "page": current_page,
                    "text": text
                })
                continue

            # Skip isolated printed page numbers.
            if FOOTNOTE_RE.fullmatch(text):
                continue

            # Chapter heading and following uppercase title.
            m = CHAPTER_RE.match(text)
            if m:
                chapter = node("chapter", m.group(1), page=current_page)
                document["chapters"].append(chapter)
                regulation = current_subreg = current_clause = None
                current_subclause = current_deep = None
                pending_heading = []
                continue

            # Chapter title: uppercase standalone line immediately after chapter.
            if chapter and chapter.get("title") is None and text.isupper() and len(text) < 180:
                chapter["title"] = text
                continue

            # Once schedules/annexures begin after the main regulation sequence,
            # keep subsequent content out of the last regulation node.
            if annexure_mode:
                document["annexure_lines"].append({
                    "page": current_page,
                    "text": text
                })
                continue

            # Amendment annotations are retained and attached to the nearest node.
            if AMENDMENT_RE.match(text):
                target = active_parent()
                if target:
                    target["amendment_notes"].append({
                        "page": current_page,
                        "text": text
                    })
                else:
                    document["unclassified_sections"].append({
                        "page": current_page, "text": text, "type": "amendment_note"
                    })
                continue

            # Regulation heading/title is usually a standalone line before "N."
            m = REG_RE.match(text)
            if m:
                reg_no, rest = m.groups()
                numeric_match = re.match(r"^(\d+)", reg_no)
                numeric_reg_no = int(numeric_match.group(1)) if numeric_match else None

                # The PDF contains schedules, tables and historical amendment
                # material after the main regulation body. A reset from the
                # last main regulation number to 1 is treated as annexure
                # material, not as a new regulation.
                # Main LODR regulation numbering in this consolidated PDF
                # reaches Regulation 103. Larger numeric strings in body
                # footnotes/notification references are not regulation nodes.
                if numeric_reg_no is not None and numeric_reg_no > 103:
                    document["unclassified_sections"].append({
                        "page": current_page,
                        "text": text,
                        "type": "non_regulation_numbered_line"
                    })
                    continue

                if (
                    numeric_reg_no is not None
                    and last_regulation_numeric >= 103
                    and numeric_reg_no < last_regulation_numeric
                ):
                    annexure_mode = True

                if annexure_mode:
                    document["annexure_lines"].append({
                        "page": current_page,
                        "text": text
                    })
                    continue

                title = " ".join(pending_heading).strip() or None
                pending_heading = []

                if chapter is None:
                    chapter = node("chapter", "UNKNOWN", title="Unclassified chapter", page=current_page)
                    document["chapters"].append(chapter)

                regulation = node("regulation", reg_no, title, current_page)
                chapter["children"].append(regulation)
                if numeric_reg_no is not None:
                    last_regulation_numeric = max(last_regulation_numeric, numeric_reg_no)
                reset_below("regulation")

                # Regulation and sub-regulation can occur on the same line.
                sm = PAREN_NUM_RE.match(rest)
                if sm:
                    current_subreg = node("sub_regulation", f"({sm.group(1)})", page=current_page)
                    regulation["children"].append(current_subreg)
                    append_text(current_subreg, sm.group(2), current_page)
                elif rest:
                    append_text(regulation, rest, current_page)
                continue

            # Sub-regulation or deeper numbered list.
            m_num = PAREN_NUM_RE.match(text)
            if m_num and regulation:
                marker, rest = m_num.groups()

                # A parenthesized number directly under a regulation is a sub-regulation.
                if current_subreg is None or (
                    current_clause is None and current_subclause is None and current_deep is None
                ):
                    current_subreg = node("sub_regulation", f"({marker})", page=current_page)
                    regulation["children"].append(current_subreg)
                    reset_below("subreg")
                    append_text(current_subreg, rest, current_page)
                else:
                    parent = current_subclause or current_clause or current_subreg
                    deep = node("numbered_item", f"({marker})", page=current_page)
                    parent["children"].append(deep)
                    current_deep = deep
                    current_subclause = current_subclause or None
                    append_text(deep, rest, current_page)
                continue

            # Roman sub-clause is checked before alphabetic clause.
            m_roman = PAREN_ROMAN_RE.match(text) or ROMAN_DOT_RE.match(text)
            if m_roman and (current_clause or current_subreg):
                marker, rest = m_roman.groups()
                parent = current_clause or current_subreg
                current_subclause = node("sub_clause", f"({marker})", page=current_page)
                parent["children"].append(current_subclause)
                current_deep = None
                append_text(current_subclause, rest, current_page)
                continue

            # Alphabetic clause.
            m_alpha = PAREN_ALPHA_RE.match(text)
            if m_alpha and current_subreg:
                marker, rest = m_alpha.groups()
                parent = current_subreg
                current_clause = node("clause", f"({marker})", page=current_page)
                parent["children"].append(current_clause)
                current_subclause = current_deep = None
                append_text(current_clause, rest, current_page)
                continue

            # Provisos / explanations are explicit child nodes.
            m_proviso = PROVISO_RE.match(text)
            if m_proviso:
                label, rest = m_proviso.groups()
                parent = active_parent()
                if parent:
                    p = node("proviso" if label.lower().startswith("provided") else label.lower(), title=label, page=current_page)
                    parent["children"].append(p)
                    append_text(p, rest, current_page)
                    current_deep = p
                else:
                    document["unclassified_sections"].append({
                        "page": current_page, "text": text, "type": "unattached_proviso"
                    })
                continue

            # Standalone likely heading before the next regulation.
            if regulation is None:
                pending_heading.append(text)
                continue

            # Continuation text belongs to the deepest active provision.
            target = active_parent()
            if target:
                append_text(target, text, current_page)
            else:
                append_text(regulation, text, current_page)

    # Extract candidate references recursively.
    def walk(n, breadcrumb=None):
        breadcrumb = (breadcrumb or []) + [x for x in [n.get("type"), n.get("number"), n.get("title")] if x]
        n["breadcrumb"] = breadcrumb
        n["references"] = extract_references(n.get("text", ""))
        for child in n["children"]:
            walk(child, breadcrumb)

    for ch in document["chapters"]:
        walk(ch)

    return document


def main():
    with open(RAW_JSON_PATH, encoding="utf-8") as f:
        raw_pages = json.load(f)

    structured = parse_document(raw_pages)

    with open(STRUCTURED_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(structured, f, ensure_ascii=False, indent=2)

    print(f"Parsed {len(structured['chapters'])} chapters.")
    print(f"Saved structured document: {STRUCTURED_JSON_PATH}")
    print("Review parser_warnings/unclassified_sections and inspect sample regulations manually.")


if __name__ == "__main__":
    main()
