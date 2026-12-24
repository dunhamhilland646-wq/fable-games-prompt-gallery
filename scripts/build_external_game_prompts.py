#!/usr/bin/env python3
"""Build the licensed external game-prompt bundle from its public source files."""
import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "gallery" / "external-game-prompts.js"
SOURCE_REPO = "momozi1996/awesome-gpt-6.3-astra-games"
SOURCES = {
    "02-GPT-6.3-Astra-提示词.md": "GPT-6.3 Astra",
    "02-GPT-Ada-提示词.md": "GPT-Ada",
    "02-Opus-5.6-提示词.md": "Claude Opus 5.6",
}
RECORD_RE = re.compile(r"^#{3,4}\s+(p\d+-\d+)\s*[·:]\s*(.+?)\s*$")


def fetch_source(filename):
    url = (
        f"https://raw.githubusercontent.com/{SOURCE_REPO}/main/"
        f"{quote(filename, safe='')}"
    )
    request = Request(url, headers={"User-Agent": "fable-games-prompt-gallery"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def fenced_blocks(lines):
    blocks = []
    index = 0
    while index < len(lines):
        if not lines[index].startswith("```"):
            index += 1
            continue
        language = lines[index][3:].strip().lower()
        start = index + 1
        end = start
        while end < len(lines) and not lines[end].startswith("```"):
            end += 1
        if end == len(lines):
            raise ValueError(f"Unclosed code fence at line {index + 1}")
        blocks.append((language, "\n".join(lines[start:end]).strip()))
        index = end + 1
    return blocks


def yaml_fields(block):
    fields = {}
    for line in block.splitlines():
        match = re.match(r"^\s*-?\s*([\w-]+):\s*(.*?)\s*$", line)
        if match and match.group(1) not in fields:
            fields[match.group(1)] = match.group(2).strip("\"'")
    return fields


def source_records(filename, fallback_model):
    lines = fetch_source(filename).splitlines()
    headings = [
        (index, match)
        for index, line in enumerate(lines)
        if (match := RECORD_RE.match(line))
    ]
    if not headings:
        raise ValueError(f"No prompt records found in {filename}")

    records = []
    for position, (start, heading) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        blocks = fenced_blocks(lines[start + 1:end])
        metadata_block = next(
            (body for language, body in blocks if language == "yaml"), ""
        )
        prompt = next(
            (body for language, body in blocks if language in {"text", "txt"}),
            "",
        )
        if not metadata_block or not prompt:
            raise ValueError(f"Incomplete prompt record {heading.group(1)} in {filename}")

        metadata = yaml_fields(metadata_block)
        record_id = heading.group(1)
        model = metadata.get("model", fallback_model)
        status = metadata.get(
            "prompt_completeness", metadata.get("status", "公开提示词")
        )
        source_url = (
            f"https://github.com/{SOURCE_REPO}/blob/main/"
            f"{quote(filename, safe='')}#L{start + 1}"
        )
        sources = []
        for url in (
            metadata.get("source"),
            metadata.get("content_source"),
            source_url,
        ):
            if url and url.startswith(("https://", "http://")) and url not in sources:
                sources.append(url)

        lang = metadata.get("language", "").lower()
        language = (
            "中文" if lang.startswith("zh") else
            "English" if lang.startswith("en") else
            "中文" if re.search(r"[\u3400-\u9fff]", prompt) else "English"
        )
        excerpt = "节选" in status or "excerpt" in status.casefold()
        records.append({
            "id": f"external-{record_id}-{len(records) + 1}",
            "category": "游戏",
            "title": f"{model} · {heading.group(2).strip()}",
            "language": language,
            "excerpt": excerpt,
            "description": f"{model} · {record_id} · {status}",
            "prompt": prompt,
            "sources": sources,
        })
    return records


def main():
    entries = []
    for filename, model in SOURCES.items():
        entries.extend(source_records(filename, model))

    payload = "window.GALLERY_EXTRA_PROMPTS = " + json.dumps(
        entries, ensure_ascii=False, separators=(",", ":")
    ) + ";\n"
    payload = payload.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(payload, encoding="utf-8")
    print(f"Wrote {len(entries)} licensed game prompts to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
