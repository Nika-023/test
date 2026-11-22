#!/usr/bin/env python3
"""Build the Italian textbook: content/*.txt -> book.html -> PDF (+ Anki CSV).

Markup used in content/NN.txt chapter files:
  TITLE: / LEVEL: / GOAL:   header lines
  (markdown)                rule section, until the first '@@' line
  [[italian]]               inline Italian to listen to (gets a speaker icon)
  @@ examples               lines: italian | english
  @@ native                 markdown (bullets)
  @@ ex Title | instructions   lines: N. prompt => answer
  @@ mission                markdown (bullets)
  @@ vocab                  lines: type level | italian | english | note
"""
import csv, html, json, re, subprocess, sys
from pathlib import Path
import markdown

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
OUT = ROOT / "build"
OUT.mkdir(exist_ok=True)

SPK = ('<svg class="spk" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9v6h4l5 4V5L7 9H3z" fill="currentColor"/>'
       '<path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>')

TYPES = [("v", "Verbs"), ("n", "Nouns"), ("adj", "Adjectives"), ("adv", "Adverbs"),
         ("fn", "Pronouns, prepositions & connectors"), ("num", "Numbers & time"), ("ph", "Phrases & expressions")]
TYPE_NAME = dict(TYPES)
TYPE_ORDER = {t: i for i, (t, _) in enumerate(TYPES)}
LEVELS = ["A1", "A2", "B1"]


def esc(s):
    return html.escape(s, quote=False)


def inline_audio(text):
    return re.sub(r"\[\[(.+?)\]\]", lambda m: f'<span class="it">{SPK}{m.group(1)}</span>', text)


def md(text):
    return markdown.markdown(inline_audio(text), extensions=["tables"])


def it(s):
    return f'<span class="it">{SPK}{s}</span>'


def inline_md(s):
    s = inline_audio(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    return s


def parse_chapter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    ch = {"num": int(path.stem), "sections": [], "vocab": [], "exercises": []}
    body, cur = [], None
    for ln in lines:
        if not cur and re.match(r"^(TITLE|LEVEL|GOAL):", ln):
            k, v = ln.split(":", 1)
            ch[k.lower()] = v.strip()
            continue
        if ln.startswith("@@"):
            if cur is None:
                ch["rule"] = "\n".join(body)
            spec = ln[2:].strip()
            kind, _, rest = spec.partition(" ")
            cur = {"kind": kind, "spec": rest.strip(), "lines": []}
            ch["sections"].append(cur)
            continue
        (cur["lines"] if cur else body).append(ln)
    if cur is None:
        ch["rule"] = "\n".join(body)
    for s in ch["sections"]:
        if s["kind"] == "vocab":
            for ln in s["lines"]:
                if not ln.strip() or ln.startswith("#"):
                    continue
                parts = [p.strip() for p in ln.split("|")]
                tl = parts[0].split()
                assert len(tl) == 2 and tl[0] in TYPE_NAME and tl[1] in LEVELS, f"{path}: bad vocab line {ln!r}"
                ch["vocab"].append({"type": tl[0], "level": tl[1], "it": parts[1], "en": parts[2],
                                    "note": parts[3] if len(parts) > 3 else "", "ch": ch["num"]})
    return ch


def parse_wordbank():
    themes, cur = [], None
    for ln in (CONTENT / "wordbank.txt").read_text(encoding="utf-8").splitlines():
        if ln.startswith("## "):
            cur = {"name": ln[3:].strip(), "vocab": []}
            themes.append(cur)
            continue
        if not ln.strip():
            continue
        parts = [x.strip() for x in ln.split("|")]
        tl = parts[0].split()
        assert len(tl) == 2 and tl[0] in TYPE_NAME and tl[1] in LEVELS, f"wordbank: bad line {ln!r}"
        cur["vocab"].append({"type": tl[0], "level": tl[1], "it": parts[1], "en": parts[2],
                             "note": parts[3] if len(parts) > 3 else "", "ch": "WB"})
    return themes


def render_wordbank(themes):
    out = [f"<section class='backmatter wordbank' id='wordbank'><h1 class='bm'>Word Bank by Theme</h1>"
           f"<p class='instr'>Extra everyday words that didn't fit a grammar chapter, grouped by <b>theme</b>, then <b>type</b>, then <b>level</b>. "
           f"Learn the theme you need this week (moving flat? → Home; doctor? → Body &amp; health). {SPK} listen to every word.</p>"]
    for t in themes:
        out.append(f"<h2 class='wbtheme'>{esc(t['name'])} <span class='cnt'>{len(t['vocab'])}</span></h2>")
        for ty, name in TYPES:
            es = sorted([e for e in t["vocab"] if e["type"] == ty], key=lambda e: LEVELS.index(e["level"]))
            if es:
                out.append(f"<h4 class='vtype'>{name} <span class='cnt'>{len(es)}</span></h4>{vocab_table(es)}")
    out.append("</section>")
    return "".join(out)


def render_examples(lines):
    rows = []
    for ln in lines:
        if "|" not in ln:
            continue
        a, b = [x.strip() for x in ln.split("|", 1)]
        rows.append(f"<tr><td>{it(inline_md(a))}</td><td class='en'>{inline_md(b)}</td></tr>")
    return f"<h3 class='sec'>Examples <span class='hint'>{SPK} listen to every sentence, then say it out loud</span></h3><table class='ex'>{''.join(rows)}</table>"


def render_exercise(ch, s, idx):
    title, _, instr = s["spec"].partition("|")
    letter = "ABCDEFGH"[idx]
    items, key = [], []
    for ln in s["lines"]:
        m = re.match(r"^\s*(\d+)\.\s*(.+?)\s*=>\s*(.+)$", ln)
        if not m:
            continue
        n, q, a = m.groups()
        qh = inline_md(esc(q)).replace("___", "<span class='blank'></span>")
        line = ""
        if "___" not in q:
            line = "<span class='blank inl'></span>" if len(a.split()) <= 2 else "<div class='wline'></div>"
        items.append(f"<li><span class='qn'>{n}</span><span class='q'>{qh}</span>{line}</li>")
        key.append((n, a))
    ch["exercises"].append((f"{letter}. {title.strip()}", key))
    return (f"<div class='exercise'><h4><span class='exl'>{letter}</span> {esc(title.strip())}</h4>"
            f"<p class='instr'>{inline_md(esc(instr.strip()))}</p><ol class='items'>{''.join(items)}</ol></div>")


def vocab_table(entries, show_ch=False, show_level=True):
    rows = []
    for e in entries:
        lvl = f"<span class='lv lv-{e['level']}'>{e['level']}</span>" if show_level else ""
        chc = f"<span class='chref'>{'ch.' + str(e['ch']) if e['ch'] != 'WB' else 'WB'}</span>" if show_ch else ""
        note = f"<span class='note'>{esc(e['note'])}</span>" if e["note"] else ""
        rows.append(f"<div class='vr'>{lvl}<span class='vit'>{it(esc(e['it']))}</span>"
                    f"<span class='ven'>{esc(e['en'])}{note}</span>{chc}</div>")
    cls = "vlist" + (" nolv" if not show_level else "") + (" withch" if show_ch else "")
    return f"<div class='{cls}'>{''.join(rows)}</div>"


def render_chapter_vocab(ch):
    out = [f"<h3 class='sec vocab-h'>Chapter {ch['num']} Vocabulary <span class='hint'>{SPK} listen to every word · sorted by type, then level</span></h3>"]
    for t, name in TYPES:
        es = [e for e in ch["vocab"] if e["type"] == t]
        if not es:
            continue
        es.sort(key=lambda e: LEVELS.index(e["level"]))
        out.append(f"<h4 class='vtype'>{name} <span class='cnt'>{len(es)}</span></h4>{vocab_table(es)}")
    return "<div class='chvocab'>" + "".join(out) + "</div>"


def render_chapter(ch):
    parts = [f"""<section class='chapter' id='ch{ch['num']}'>
<div class='opener'><div class='chnum'>Chapter {ch['num']:02d}</div><h1 class='chtitle'>{esc(ch['title'])}</h1>
<div class='meta'><span class='lv lv-{ch['level']}'>{ch['level']}</span><span class='goal'>{inline_md(esc(ch.get('goal','')))}</span></div></div>
<div class='rule'>{md(ch.get('rule',''))}</div>"""]
    ex_i = 0
    for s in ch["sections"]:
        k = s["kind"]
        if k == "examples":
            parts.append(render_examples(s["lines"]))
        elif k == "native":
            parts.append(f"<div class='native'><h3>How natives say it</h3>{md(chr(10).join(s['lines']))}</div>")
        elif k == "ex":
            if ex_i == 0:
                parts.append("<h3 class='sec practice-h'>Practice <span class='hint'>answers in the Answer Key at the back · write first, then check, then 🔊 the answer</span></h3>")
            parts.append(render_exercise(ch, s, ex_i))
            ex_i += 1
        elif k == "mission":
            parts.append(f"<div class='mission'><h3>Missions in Italy</h3><p class='instr'>Do these in real life this week. Tick them off.</p>{md(chr(10).join(s['lines']))}</div>")
    parts.append(render_chapter_vocab(ch))
    parts.append("</section>")
    return "\n".join(parts).replace("🔊", SPK)


def render_key(chapters):
    out = ["<section class='backmatter' id='answers'><h1 class='bm'>Answer Key</h1><p class='instr'>"
           f"Check, correct in a different colour, then {SPK} listen to each answer and repeat it aloud twice.</p><div class='keycols'>"]
    for ch in chapters:
        out.append(f"<div class='keych'><h3>Chapter {ch['num']} · {esc(ch['title'])}</h3>")
        for title, key in ch["exercises"]:
            items = "".join(f"<li><span class='qn'>{n}</span>{it(inline_md(esc(a)))}</li>" for n, a in key)
            out.append(f"<h4>{esc(title)}</h4><ol class='keyl'>{items}</ol>")
        out.append("</div>")
    out.append("</div></section>")
    return "".join(out)


def master_vocab(chapters, themes=()):
    seen, allv = set(), []
    for e in [e for ch in chapters for e in ch["vocab"]] + [e for t in themes for e in t["vocab"]]:
        k = e["it"].lower()
        if k not in seen:
            seen.add(k)
            allv.append(e)
    return allv


def render_master(allv):
    out = ["<section class='backmatter' id='vocab'><h1 class='bm'>Master Vocabulary</h1>"
           f"<p class='instr'>Every word in the book, once. Sorted by <b>level</b> → <b>word type</b> → chapter order (the order you met them). "
           f"Learn A1 first, then A2, then B1. “ch.” = the chapter where the word first appears; “WB” = the Word Bank by Theme. {SPK} = listen.</p>"
           f"<p class='stats'>{len(allv)} words & expressions: "
           + " · ".join(f"{l}: {sum(1 for e in allv if e['level']==l)}" for l in LEVELS) + "</p>"]
    for l in LEVELS:
        out.append(f"<h2 class='mlevel' id='vocab-{l}'><span class='lv lv-{l}'>{l}</span> Level {l} vocabulary</h2>")
        for t, name in TYPES:
            es = [e for e in allv if e["level"] == l and e["type"] == t]
            if es:
                out.append(f"<h4 class='vtype'>{l} · {name} <span class='cnt'>{len(es)}</span></h4>{vocab_table(es, show_ch=True, show_level=False)}")
    out.append("</section>")
    return "".join(out)


def build(page_map=None):
    chapters = [parse_chapter(p) for p in sorted(CONTENT.glob("[0-9][0-9].txt"))]
    themes = parse_wordbank()
    allv = master_vocab(chapters, themes)
    front = (CONTENT / "front.md").read_text(encoding="utf-8")
    appendix = (CONTENT / "appendix.md").read_text(encoding="utf-8")
    pm = page_map or {}

    def pg(k):
        return pm.get(k, "")

    toc_rows = []
    stage_names = {"A1": "Stage 1 · Survival (A1)", "A2": "Stage 2 · Talking about life (A2)", "B1": "Stage 3 · Opinions & nuance (B1)"}
    last = None
    for ch in chapters:
        if ch["level"] != last:
            toc_rows.append(f"<tr class='tstage'><td colspan='3'>{stage_names[ch['level']]}</td></tr>")
            last = ch["level"]
        toc_rows.append(f"<tr><td class='tn'>{ch['num']}</td><td><a href='#ch{ch['num']}'>{esc(ch['title'])}</a></td><td class='tp'>{pg('ch'+str(ch['num']))}</td></tr>")
    toc_rows.append("<tr class='tstage'><td colspan='3'>Back of the book</td></tr>")
    for key, name in [("wordbank", "Word Bank by Theme"), ("appendix", "Reference tables (basics recap, verb tables)"), ("answers", "Answer Key"),
                      ("vocab", "Master Vocabulary (by level → type)")]:
        toc_rows.append(f"<tr><td class='tn'></td><td><a href='#{key}'>{name}</a></td><td class='tp'>{pg(key)}</td></tr>")
    toc = f"<section class='toc'><h1 class='bm'>Contents</h1><table>{''.join(toc_rows)}</table></section>"

    front_html = md(front).replace("🔊", SPK).replace("{{WORDCOUNT}}", str(len(allv)))
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    chapters_html = "".join(render_chapter(c) for c in chapters)
    n_items = sum(len(k) for c in chapters for _, k in c["exercises"])
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Italiano Diretto</title><style>{css}</style></head><body>
<section class='cover'><div class='flag'><i></i><i></i><i></i></div>
<div class='ctitle'>Italiano<br>Diretto</div><div class='csub'>A no-fluff grammar &amp; practice book<br>from survival Italian to B1</div>
<div class='cmeta'>26 chapters · {n_items} exercise items with answers · {len(allv)} words by level &amp; type</div></section>
{toc}
<section class='front'>{front_html}</section>
{chapters_html}
{render_wordbank(themes)}
<section class='backmatter appendix' id='appendix'><h1 class='bm'>Reference Tables</h1>{md(appendix).replace('🔊', SPK)}</section>
{render_key(chapters)}
{render_master(allv)}
</body></html>"""
    (OUT / "book.html").write_text(doc, encoding="utf-8")
    return chapters, allv


def find_pages(pdf):
    from pypdf import PdfReader
    r = PdfReader(str(pdf))
    pm = {}
    for i, page in enumerate(r.pages, 1):
        t = page.extract_text() or ""
        for m in re.finditer(r"CHAPTER (\d\d)\n", t):
            pm.setdefault("ch" + str(int(m.group(1))), i)
        for key, title in [("wordbank", "Word Bank by Theme"), ("appendix", "Reference Tables"), ("answers", "Answer Key"), ("vocab", "Master Vocabulary")]:
            if key not in pm and re.search(rf"^{title}\s*$", t, re.M) and i > 6:
                pm[key] = i
    return pm, len(r.pages)


def render_pdf(out_pdf):
    subprocess.run(["node", str(ROOT / "render.js"), str(OUT / "book.html"), str(out_pdf)], check=True)


if __name__ == "__main__":
    chapters, allv = build()
    tmp = OUT / "pass1.pdf"
    render_pdf(tmp)
    pm, n = find_pages(tmp)
    build(pm)
    final = ROOT / "Italiano_Diretto.pdf"
    render_pdf(final)
    with open(ROOT / "Italiano_Diretto_vocab_anki.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for e in allv:
            back = e["en"] + (f" ({e['note']})" if e["note"] else "")
            w.writerow([e["it"], back, f"{e['level']} {e['type']} " + (f"ch{e['ch']:02d}" if e['ch'] != 'WB' else "wordbank")])
    missing = [f"ch{c['num']}" for c in chapters if f"ch{c['num']}" not in pm] + [k for k in ("wordbank", "appendix", "answers", "vocab") if k not in pm]
    print(f"pages={n} words={len(allv)} chapters={len(chapters)} missing_pages={missing}")
    print(json.dumps({lv: sum(1 for e in allv if e['level'] == lv) for lv in LEVELS}))
