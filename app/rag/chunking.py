from pathlib import Path

POLICIES_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"


def chunk_markdown(text: str, source: str):
    # split the document at every "## " heading
    parts = text.split("\n## ")

    # the first part starts with the document title ("# ...")
    title = parts[0].splitlines()[0].lstrip("# ").strip()

    chunks = []
    for part in parts[1:]:
        lines = part.strip().splitlines()
        heading = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        chunks.append(
            {
                "source": source,
                "section": heading,
                "text": f"{title} - {heading}\n{body}",
            }
        )
    return chunks


def load_chunks():
    chunks = []
    for path in sorted(POLICIES_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        chunks.extend(chunk_markdown(text, path.name))
    return chunks