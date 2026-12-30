"""fills in the numbers, then goes back to the record and checks every one again."""
import html
import re
from decimal import Decimal

from .checker import SLOT
from .facts import Part, percent, read_path


def fill(sentence, trial):
    """turns '{o1_a_result} in the {arm_a} group' into printed parts, in order."""
    parts, at = [], 0
    for slot in SLOT.finditer(sentence.text):
        parts.append(Part(sentence.text[at:slot.start()]))
        name = slot.group(1)
        if name.startswith("arm_"):
            parts.append(Part(trial.groups[name[-1]]))
        else:
            parts += trial.facts[name].parts
        at = slot.end()
    parts.append(Part(sentence.text[at:]))
    return parts


def read_back(parts, record):
    """last check before anyone sees it. opens the record again and compares.

    returns how many numbers were checked, and stops everything if one is off.
    """
    checked = 0
    for p in parts:
        if p.path:
            source = read_path(record, p.path)
            printed = p.text.replace(",", "")
            if source != p.value or Decimal(printed) != Decimal(source.strip("<>= ")):
                raise ValueError(f"{p.text} does not match {p.path}, which says {source}")
            checked += 1
        elif p.sum:
            count, total = re.findall(r"\d+", p.sum)[:2]
            if percent(count, total) != p.text:
                raise ValueError(f"{p.text} is not {p.sum}")
            checked += 1
    return checked


def sections(result, trial):
    """primary first, then secondary, each outcome under its own heading."""
    for out in sorted(trial.outcomes, key=lambda o: (not o.primary, o.number)):
        yield out, [fill(s, trial) for s in result["sentences"] if s.outcome == out.number]


def as_text(result, trial):
    lines = [f"{trial.name} ({trial.id})", "Efficacy results", ""]
    for out, sentences in sections(result, trial):
        lines.append(f"{'Primary' if out.primary else 'Secondary'} outcome: {out.name}")
        if out.population:
            lines.append(f"Analysed: {out.population}")
        lines.append(" ".join("".join(p.text for p in s) for s in sentences))
        lines.append("")
    # the reviewer signs these too, so nobody can say they were not told
    lines += ["Questions for the reviewer"] + [f"- {q}" for q in trial.questions or ["None"]]
    lines += ["", "Not covered by this draft"]
    lines += [f"- {name} ({why})" for name, why in trial.skipped] or ["- None"]
    return "\n".join(lines) + "\n"


def as_html(result, trial):
    """a plain page. hover over or tap any number to see where it came from."""
    esc = html.escape
    body = []
    for out, sentences in sections(result, trial):
        body.append(f"<h2>{esc(out.name)}</h2><p class=role>{'Primary' if out.primary else 'Secondary'} outcome</p>")
        if out.population:
            body.append(f"<p class=role>Analysed: {esc(out.population)}</p>")
        for s in sentences:
            bits = []
            for p in s:
                where = p.path or (f"worked out: {p.sum}" if p.sum else "")
                bits.append(f'<button title="{esc(where)}" onclick="show(this)">{esc(p.text)}</button>'
                            if where else esc(p.text))
            body.append(f"<p>{''.join(bits)}</p>")
    questions = "".join(f"<li>{esc(q)}</li>" for q in trial.questions) or "<li>None</li>"
    skipped = "".join(f"<li>{esc(name)} ({esc(why)})</li>" for name, why in trial.skipped) or "<li>None</li>"
    return f"""<!doctype html><html lang="en-GB"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>{esc(trial.name)} draft</title>
<style>body{{font:17px/1.6 Inter,-apple-system,system-ui,sans-serif;color:#1d1d1f;max-width:44em;margin:0 auto;padding:2.5em 1.2em 9em}}
h1{{font-size:1.9em;line-height:1.15;letter-spacing:-.02em}}h2{{font-size:1.1em;line-height:1.35;margin:2.2em 0 0}}
button{{font:inherit;color:#0066cc;border:0;background:none;padding:0;cursor:pointer;text-align:left}}
button:focus-visible{{outline:3px solid #0071e3;outline-offset:2px;border-radius:4px}}.on{{background:#e8f2ff;border-radius:4px}}
.role{{margin:0;color:#6e6e73;font-size:.9em}}
#src{{position:fixed;left:0;right:0;bottom:0;background:#1d1d1f;color:#fff;padding:1em 1.2em;overflow-wrap:anywhere;font-size:.9em}}</style>
<h1>{esc(trial.name)}, efficacy results</h1><p>Draft for review. Tap a number to see where it came from, or open
<a href="https://clinicaltrials.gov/study/{trial.id}?tab=results">the public record</a>.</p>
{''.join(body)}<h2>Questions for the reviewer</h2><ul>{questions}</ul>
<h2>Not covered by this draft</h2><ul>{skipped}</ul><div id="src" role="status">Tap a number</div>
<script>function show(b){{document.querySelectorAll('.on').forEach(function(x){{x.className=''}});b.className='on';
document.getElementById('src').textContent=b.textContent+' comes from '+b.title}}</script></html>"""
