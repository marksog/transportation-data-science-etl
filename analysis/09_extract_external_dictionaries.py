from pathlib import Path
from pypdf import PdfReader

source = Path("external/antt")
destination = Path("docs/research/dictionaries")

destination.mkdir(parents=True, exist_ok=True)

for path in sorted(source.rglob("*.pdf")):

    try:
        reader = PdfReader(path)

        pages = []

        for i, page in enumerate(reader.pages, 1):
            pages.append(
                f"\n--- PAGE {i} ---\n"
                + (page.extract_text() or "")
            )

        text = "\n".join(pages)

        output = destination / (
            path.parent.name + "_" + path.stem + ".txt"
        )

        output.write_text(text, encoding="utf-8")

        print(
            f"SUCCESS: {path.name} | "
            f"{len(reader.pages)} pages | "
            f"{len(text):,} characters"
        )

    except Exception as exc:
        print(f"ERROR: {path.name}: {exc}")
