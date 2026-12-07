"""Render anonymized integrated fixtures with fixed inputs and independently derived expectations."""
import argparse
from pathlib import Path

from bench import data, media
from coursework.src.build_cases import TOPICS

ROOT = Path("coursework/data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", required=True)
    args = parser.parse_args()
    dataset = ROOT / "pipeline.jsonl"
    if dataset.exists():
        raise SystemExit("pipeline dataset already frozen")
    for n in range(8):
        station = TOPICS[n] if n != 7 else "верстат Сузір'я"
        label = "ремонт" if n not in {5, 6} else "оплата"
        fields = dict(doc_no=f"MS-{8000+n}", issued_on=f"2026-11-{11+n}", total=250.25 + n * 7.50,
                      items=["Комплект кріплень"], note=None, label=label)
        text = "\n".join(("КВИТАНЦІЯ НАВЧАЛЬНОЇ МАЙСТЕРНІ", f"Номер: {fields['doc_no']}",
                          f"Дата: {fields['issued_on']}", "Позиція: Комплект кріплень",
                          f"Підсумок: {fields['total']:.2f} грн", f"Маршрут: {label}"))
        item = f"p{n:02}"
        path = ROOT / "media" / f"{item}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        media.render(text, args.font, str(path), size=30)
        decision = "draft" if label == "ремонт" and n != 7 else "review"
        data.append_row(dataset, dict(id=item, station=station, receipt=fields, media=str(path.as_posix()),
                                     media_sha256=data.sha256_file(path), expected=decision,
                                     sector=f"сектор А{n+1:02}" if decision == "draft" else None))


if __name__ == "__main__":
    main()
