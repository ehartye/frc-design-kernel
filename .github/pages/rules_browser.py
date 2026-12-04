"""Publish the native answers of each installed season for the rules browser."""

import json
from html import escape

from game_model.answers import FAMILIES, answers
from game_model.installed import load_installed, names

LABELS = {
    "season": "Source and edition",
    "clock": "Match clock",
    "limits": "Robot limits",
    "scoring": "Scoring",
    "supply": "Piece supply",
    "field": "Field",
}


def write_browser(out, revision):
    data = out / "data" / "rules"
    data.mkdir(parents=True)
    options = []
    downloads = []
    source = f"https://github.com/ehartye/frc-design-kernel/blob/{revision or 'main'}"
    for year in reversed(names()):
        doc = answers(load_installed(year))
        (data / f"{year}.json").write_text(
            json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
        label = escape(f'{year} · {doc["season"]["game_name"]}')
        href = escape(f"{source}/seasons/{year}/snapshot.json")
        options.append(f'<option value="{escape(year)}" data-snapshot="{href}">{label}</option>')
        downloads.append(f'<a href="data/rules/{escape(year)}.json">{label}</a>')
    links = [
        f'<a href="?section={key}" data-section="{key}">{escape(LABELS[key])}</a>'
        for key in FAMILIES
    ]
    return {"season_options": "".join(options), "downloads": "".join(downloads), "section_links": "".join(links)}
