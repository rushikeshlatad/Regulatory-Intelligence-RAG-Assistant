import json
import re
import uuid
from config import STRUCTURED_JSON_PATH, CHUNKS_JSON_PATH, CHUNK_SIZE, CHUNK_OVERLAP


def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Simple character splitter. It prefers paragraph/sentence boundaries."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            # Prefer a nearby natural boundary.
            candidates = [
                text.rfind(". ", start, end),
                text.rfind("; ", start, end),
                text.rfind(": ", start, end)
            ]
            boundary = max(candidates)
            if boundary > start + int(chunk_size * 0.55):
                end = boundary + 1

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks


def flatten_nodes(node, ancestors=None):
    ancestors = ancestors or []
    current = {
        "id": node["id"],
        "type": node["type"],
        "number": node.get("number"),
        "title": node.get("title"),
        "text": node.get("text", ""),
        "page_start": node.get("page_start"),
        "page_end": node.get("page_end"),
        "references": node.get("references", []),
        "amendment_notes": node.get("amendment_notes", []),
        "ancestors": ancestors,
        "ancestor_ids": [item["id"] for item in ancestors]
    }

    yield current

    label = " ".join(
        str(x) for x in [node.get("type"), node.get("number"), node.get("title")] if x
    )
    next_ancestors = ancestors + [{
        "id": node["id"],
        "label": label
    }]

    for child in node.get("children", []):
        yield from flatten_nodes(child, next_ancestors)


def build_chunks(document):
    chunks = []

    for chapter in document["chapters"]:
        for item in flatten_nodes(chapter):
            body = item["text"].strip()
            # Skip empty structural containers; their labels still appear in descendants.
            if not body:
                continue

            breadcrumb = " > ".join(
                [ancestor["label"] for ancestor in item["ancestors"]] + [
                    " ".join(str(x) for x in [item["type"], item["number"], item["title"]] if x)
                ]
            )
            parent_id = item["ancestors"][-1]["id"] if item["ancestors"] else None

            # Include the legal hierarchy in the embedded text to improve retrieval.
            enriched_text = f"Document: {document['document_title']}\nLocation: {breadcrumb}\nProvision: {body}"

            for part_no, piece in enumerate(split_text(enriched_text), start=1):
                chunks.append({
                    "chunk_id": str(uuid.uuid4()),
                    "text": piece,
                    "metadata": {
                        "document_title": document["document_title"],
                        "node_id": item["id"],
                        "parent_id": parent_id,
                        "ancestor_ids": item["ancestor_ids"],
                        "node_type": item["type"],
                        "node_number": item["number"],
                        "node_title": item["title"],
                        "breadcrumb": breadcrumb,
                        "page_start": item["page_start"],
                        "page_end": item["page_end"],
                        "part": part_no,
                        "references": item["references"],
                        "amendment_notes": item["amendment_notes"]
                    }
                })

    # Keep schedules/annexures and historical material outside the main
    # regulation sequence, grouped by PDF page so the text remains searchable.
    annexure_by_page = {}
    for line in document.get("annexure_lines", []):
        annexure_by_page.setdefault(line["page"], []).append(line["text"])

    for page_no, page_lines in sorted(annexure_by_page.items()):
        annexure_text = " ".join(page_lines).strip()
        for part_no, piece in enumerate(split_text(
            f"Document: {document['document_title']}\\n"
            f"Location: Schedules / annexures / supplementary material\\n"
            f"Page content: {annexure_text}"
        ), start=1):
            chunks.append({
                "chunk_id": str(uuid.uuid4()),
                "text": piece,
                "metadata": {
                    "document_title": document["document_title"],
                    "node_type": "annexure",
                    "page_start": page_no,
                    "page_end": page_no,
                    "part": part_no,
                    "breadcrumb": "Schedules / annexures / supplementary material",
                    "references": [],
                    "amendment_notes": []
                }
            })

    # Footnotes are indexed separately and clearly labelled as amendment history.
    for i, footnote in enumerate(document.get("footnotes", []), start=1):
        chunks.append({
            "chunk_id": f"footnote_{i}",
            "text": f"Document footnote / amendment history, page {footnote['page']}: {footnote['text']}",
            "metadata": {
                "document_title": document["document_title"],
                "node_type": "footnote",
                "page_start": footnote["page"],
                "page_end": footnote["page"],
                "breadcrumb": "Footnotes / amendment history",
                "references": [],
                "amendment_notes": []
            }
        })

    return chunks


def main():
    with open(STRUCTURED_JSON_PATH, encoding="utf-8") as f:
        document = json.load(f)

    chunks = build_chunks(document)

    with open(CHUNKS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    print(f"Created {len(chunks)} chunks.")
    print(f"Saved: {CHUNKS_JSON_PATH}")
    print("\nSample chunk:\n")
    print(chunks[0]["text"][:1000] if chunks else "No chunks generated.")


if __name__ == "__main__":
    main()
