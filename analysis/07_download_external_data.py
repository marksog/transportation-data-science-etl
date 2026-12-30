import json
import hashlib
import csv
import time

from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlparse, unquote
from datetime import datetime, timezone

ROOT = Path.cwd()

CATALOG = ROOT / "docs/research/antt_catalog.json"
DESTINATION = ROOT / "external/antt"
MANIFEST = ROOT / "docs/research/antt_download_manifest.csv"

SELECTED = {
    "investimentos",
    "custos-operacionais",
    "cabine",
    "planejamento-anual",
    "receita-por-praca",
    "tipo-faixa",
    "trecho-concedido",
    "recursos-operacionais",
    "pista-principal",
    "autorizacao-investimento",
    "inexecucao",
    "encerramento-investimentos",
    "ppv",
}

ALLOWED_FORMATS = {"CSV", "PDF"}

with CATALOG.open() as f:
    catalog = json.load(f)

records = []

for dataset in catalog["result"]["results"]:

    name = dataset["name"]

    if name not in SELECTED:
        continue

    folder = DESTINATION / name
    folder.mkdir(parents=True, exist_ok=True)

    print(f"\n{'=' * 70}")
    print(f"DATASET: {name}")
    print(f"{'=' * 70}")

    for resource in dataset.get("resources", []):

        fmt = resource.get("format", "").upper()

        if fmt not in ALLOWED_FORMATS:
            continue

        url = resource.get("url", "")

        if not url:
            continue

        filename = Path(
            unquote(urlparse(url).path)
        ).name

        if not filename.lower().endswith(
            ("." + fmt.lower())
        ):
            filename = f"{resource['id']}.{fmt.lower()}"

        path = folder / filename
        temporary = path.with_suffix(path.suffix + ".part")

        record = {
            "dataset": name,
            "resource": resource.get("name"),
            "filename": filename,
            "format": fmt,
            "source_url": url,
            "license": dataset.get("license_title"),
            "license_url": dataset.get("license_url"),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "local_path": str(path.relative_to(ROOT)),
            "size_bytes": "",
            "sha256": "",
            "status": "",
        }

        try:
            if path.exists() and path.stat().st_size > 0:
                print(f"SKIP: {filename}")
                record["status"] = "existing"

            else:
                print(f"DOWNLOAD: {filename}")

                request = Request(
                    url,
                    headers={"User-Agent": "ANTT-Data-Research/1.0"}
                )

                with urlopen(request, timeout=120) as response:
                    content = response.read()

                if not content:
                    raise ValueError("Empty response")

                if fmt == "PDF" and not content.startswith(b"%PDF"):
                    raise ValueError("Response is not a PDF")

                if fmt == "CSV" and content.lstrip().lower().startswith(
                    (b"<!doctype html", b"<html")
                ):
                    raise ValueError("HTML returned instead of CSV")

                temporary.write_bytes(content)
                temporary.replace(path)

                record["status"] = "downloaded"
                time.sleep(0.5)

            record["size_bytes"] = path.stat().st_size
            record["sha256"] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()

            print(f"  Size: {record['size_bytes']:,} bytes")

        except Exception as exc:
            record["status"] = f"failed: {exc}"
            temporary.unlink(missing_ok=True)
            print(f"  ERROR: {exc}")

        records.append(record)

if records:
    with MANIFEST.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=records[0].keys()
        )
        writer.writeheader()
        writer.writerows(records)

successful = [
    r for r in records
    if r["status"] in {"downloaded", "existing"}
]

failed = [
    r for r in records
    if r["status"].startswith("failed")
]

print("\n" + "=" * 70)
print("DOWNLOAD SUMMARY")
print("=" * 70)

print("Successful:", len(successful))
print("Failed:", len(failed))

print(
    "Total size:",
    f"{sum(r['size_bytes'] for r in successful) / 1024**2:.2f} MB"
)

print("Manifest:", MANIFEST)
