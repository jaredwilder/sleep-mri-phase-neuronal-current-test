#!/usr/bin/env python3
"""Export all human-facing vault Markdown (generic, r44; derived from the ICU-AKI exporter) to a designed private PDF collection.

Usage: python tools/export_human_docs_pdf.py --out dist/pdf-collection
No patient-level inputs are read. Markdown and receipt links are mapped to private GitHub.
"""
from __future__ import annotations

import argparse, base64, hashlib, html, json, math, os, re, sys, zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt
from weasyprint import HTML, CSS
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/jaredwilder/icu-aki-alert-vault/blob/main/"
ACCENT = "#0d5671"
DARK = "#102431"
GOLD = "#ce9b50"
MUTED = "#516471"
BORDER = "#dae6eb"
BACKGROUND = "#f3f8fa"

@dataclass(frozen=True)
class Doc:
    path: str
    title: str
    category: str
    dek: str
    figs: tuple[str, ...] = ()

def _load_docs():
    """r44 generic: the document list comes from vault-docs.json in the vault root ([[path, title, category, dek], ...]);
    without it, README.md first and then every docs/*.md, so any vault gets a collection from its front page alone."""
    root = Path(".")
    cfg = root / "vault-docs.json"
    if cfg.exists():
        return [Doc(*row[:4]) for row in json.loads(cfg.read_text(encoding="utf-8"))]
    out = [Doc("README.md", root.resolve().name.replace("-", " ").title(), "START HERE", "The vault front page: every result with its run.")]
    for p in sorted((root / "docs").glob("*.md")) if (root / "docs").is_dir() else []:
        out.append(Doc(p.as_posix(), p.stem.replace("-", " ").title(), "DOCUMENTS", ""))
    return out


DOCS = _load_docs()
VAULT = Path('.').resolve().name
VTITLE = VAULT.replace('-vault', '').replace('-', ' ').upper()
VSLUG = VAULT.replace('-vault', '')

def esc(s): return html.escape(str(s), quote=True)
def svguri(svg): return "data:image/svg+xml;base64,"+base64.b64encode(svg.encode("utf-8")).decode("ascii")

def bars(title, labels, vals, colors=None, unit="", footnote="", maximum=None):
    colors = colors or [ACCENT, "#8eabb7"]
    W,H=900, 110+len(labels)*83+55
    maximum = max(vals)*1.10 if maximum is None else maximum
    max_width=520; x0=286
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">',
       f'<rect width="{W}" height="{H}" fill="#f4f8fa" rx="18"/>',
       f'<text x="35" y="52" font-family="DejaVu Sans,sans-serif" font-size="24" font-weight="700" fill="{DARK}">{esc(title)}</text>']
    for i,(label,value) in enumerate(zip(labels,vals)):
        y=94+i*83
        width=max(3,max_width*value/maximum)
        z.extend([f'<text x="35" y="{y+22}" font-family="DejaVu Sans,sans-serif" font-size="19" fill="{DARK}">{esc(label)}</text>',
                  f'<rect x="{x0}" y="{y-4}" height="32" width="{max_width}" rx="6" fill="#e2ecf0"/>',
                  f'<rect x="{x0}" y="{y-4}" height="32" width="{width:.1f}" rx="6" fill="{colors[i % len(colors)]}"/>',
                  f'<text x="{x0+max_width+18}" y="{y+21}" font-family="DejaVu Sans,sans-serif" font-size="21" font-weight="700" fill="{DARK}">{esc(f"{value:g}{unit}")}</text>'])
    if footnote:z.append(f'<text x="35" y="{H-22}" font-family="DejaVu Sans,sans-serif" font-size="15" fill="{MUTED}">{esc(footnote)}</text>')
    z.append("</svg>")
    return "".join(z)

def flow():
    W,H=960,275; names=[("FIRST 24 HOURS","Labs + physiology"),("TWO RISK MODELS","AKI + mortality"),("ISSUE DETECTOR","What merits review?"),("CAPACITY CONTROL","Two bounded lanes"),("CLINICAL TEAM","Review and decide")]
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">',
       f'<rect width="{W}" height="{H}" rx="18" fill="#f4f8fa"/>',
       f'<text x="31" y="44" font-family="DejaVu Sans,sans-serif" font-size="26" font-weight="700" fill="{DARK}">From observations to a clinical review queue</text>']
    for i,(name,detail) in enumerate(names):
        x=26+190*i
        z += [f'<rect x="{x}" y="86" width="174" height="124" rx="13" fill="{"#d5e9ef" if i<4 else "#f4e7d3"}" stroke="{BORDER}" />',
              f'<text x="{x+12}" y="127" font-family="DejaVu Sans,sans-serif" font-size="14" font-weight="700" fill="{DARK}">{esc(name)}</text>',
              f'<text x="{x+12}" y="158" font-family="DejaVu Sans,sans-serif" font-size="13" fill="{MUTED}">{esc(detail)}</text>']
        if i<4:
            z += [f'<path d="M {x+174} 148 h 12" stroke="{GOLD}" stroke-width="5" fill="none"/>',
                  f'<path d="M {x+182} 142 l 8 6 -8 6" stroke="{GOLD}" stroke-width="4" fill="none"/>']
    z.append(f'<text x="31" y="247" font-family="DejaVu Sans,sans-serif" font-size="15" fill="{MUTED}">Conceptual research workflow. Review recommendations are not automatic treatment orders.</text>')
    z.append("</svg>");return "".join(z)

def policy_plot():
    W,H=900,340
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">',
       f'<rect width="{W}" height="{H}" fill="#f4f8fa" rx="18"/>',
       f'<text x="31" y="46" font-family="DejaVu Sans,sans-serif" font-size="24" font-weight="700" fill="{DARK}">Prior-year cutoffs: mortality alert-detection difference</text>',
       f'<text x="31" y="73" font-family="DejaVu Sans,sans-serif" font-size="15" fill="{MUTED}">Compared with APACHE IVa at matched alert counts; round 194</text>']
    xmin,xmax=-30,120; x0=305; span=490
    x=lambda v:x0+(v-xmin)/(xmax-xmin)*span
    zx=x(0)
    z.append(f'<path d="M{zx:.1f} 99 V 280" stroke="#be5c5e" stroke-width="2" stroke-dasharray="6 5"/>')
    for i,(name,mid,l,h) in enumerate([("15% + 2% primary",29,-9,65),("13% + 4% secondary",69,37,99),("11% + 6% secondary",78,49,107)]):
        y=132+i*73
        z+=[f'<text x="31" y="{y+6}" font-family="DejaVu Sans,sans-serif" font-size="17" fill="{DARK}">{esc(name)}</text>',
            f'<path d="M {x(l):.1f} {y} H {x(h):.1f}" stroke="{ACCENT}" stroke-width="6" stroke-linecap="round"/>',
            f'<path d="M {x(l):.1f} {y-8} v16 M{x(h):.1f} {y-8} v16" stroke="{ACCENT}" stroke-width="2"/>',
            f'<circle cx="{x(mid):.1f}" cy="{y}" r="8" fill="{GOLD}"/>']
    z.append(f'<text x="31" y="315" font-family="DejaVu Sans,sans-serif" font-size="15" fill="{MUTED}">The primary interval crosses zero; the two predeclared secondary intervals do not.</text>')
    z.append("</svg>");return "".join(z)

FIGS={
  "aki": ("Figure · Locked severe-AKI detection",bars("Future severe AKI at equal 10% alert budget",["Kidney model","Creatinine rise"],[164,98],["#0b6a86","#93acb6"],footnote="479 subsequent severe events in 45,079 initially AKI-free stays | r196",maximum=185)),
  "kdigo": ("Figure · Matched KDIGO-style flag comparison",bars("Future severe AKI at identical alert counts",["Model selected","KDIGO-style flag"],[589,465],["#0b6a86","#93acb6"],footnote="5,335 alerts per policy; 950 later severe events | r61",maximum=650)),
  "mortality": ("Figure · Strict hour-24 mortality ranking",bars("AUROC on identical APACHE-scored stays",["Time-audited model","APACHE IVa"],[0.845,0.821],["#0b6a86","#93acb6"],footnote="n=32,829; hospital-clustered AUROC difference +0.024 | r195",maximum=1.0)),
  "pipeline": ("Figure · Proposed system architecture",flow()),
  "policy": ("Figure · Predeclared operating policies",policy_plot()),
}

STYLE=r"""
@page { size:A4; margin:19mm 18mm 18mm; @top-left { content:string(series); font: 8pt "DejaVu Sans", sans-serif; color:#526b7a; letter-spacing:1.0px; } @top-right { content:"RESEARCH VAULT"; font: 7.3pt "DejaVu Sans", sans-serif; color:#526b7a; } @bottom-left { content:"JARED WILDER  /  CONFIDENTIAL RESEARCH EDITION"; font: 7pt "DejaVu Sans", sans-serif; color:#71818b; } @bottom-right { content:counter(page); font: 9pt "DejaVu Sans", sans-serif; color:#0d5671; } }
@page cover { margin:0; @top-left { content:none } @top-right { content:none } @bottom-left { content:none } @bottom-right { content:none } }
@page :first { margin:0; @top-left { content:none } @top-right { content:none } @bottom-left { content:none } @bottom-right { content:none } }
html, body { margin:0; padding:0; font-family:"DejaVu Sans", "Liberation Sans", sans-serif; color:#132a38; font-size:9.35pt; line-height:1.55; font-weight:400; }
* {box-sizing:border-box}
.cover {page:cover;page-break-after:always; height:297mm; padding:29mm 24mm 22mm; color:#eff7fa; background:#102632; position:relative;}
.cover::before { content:""; display:block; position:absolute; right:20mm; top:0; width:2mm; height:160mm; background:#c99b59; }
.cover .eyebrow {font-size:9pt;letter-spacing:2.4px;color:#e3b878;font-weight:700; margin-bottom:41mm}
.cover .headline {font-size:36pt; line-height:1.13; letter-spacing:-.7px; font-weight:700; margin:0 0 11mm; max-width:146mm;}
.cover .dek {font-size:14pt;color:#d0e2e9;line-height:1.52;max-width:138mm}
.cover .crest {font-size:8pt; color:#b9d1da;letter-spacing:2px; margin-top:36mm; border-top:1px solid #546d78; padding-top:9mm;}
.cover .proof {position:absolute;bottom:25mm;left:24mm;right:24mm; font-size:8pt;color:#c1d4dc; border-top:1px solid #3d5966; padding-top:5mm}
.cover .rule {width:24mm;height:3px;background:#d5a35c;margin:12mm 0 8mm;}
.running-category {string-set: series content()}
.frontmatter {page-break-after:always; padding-top:10mm}
.section-mark {font-size:8pt;letter-spacing:1.4px;color:#0e6078; font-weight:700; margin:0 0 7mm}
.lead {font-size:10.5pt; color:#435d6b;line-height:1.55;margin-bottom:7mm}
.toc {margin:7mm 0 0; padding:0; list-style:none}
.toc li {border-bottom:1px solid #dce7eb; padding:3.2mm 0;font-size:9pt}
.toc a {color:#173b4d;text-decoration:none;display:block}
.toc a::after {content:leader(".") target-counter(attr(href),page);float:right;color:#617780}
h1{font-size:20pt;line-height:1.2;letter-spacing:-.35px;color:#0b364b; margin:6mm 0 4mm; page-break-after:avoid}
h2{font-size:15pt;line-height:1.23;letter-spacing:-.3px;color:#0d4a64; margin:10mm 0 4mm; padding-top:2mm; border-top:1px solid #d8e5e9;page-break-after:avoid}
h3{font-size:11.7pt;line-height:1.3;color:#114c66;margin:7mm 0 3mm;page-break-after:avoid}
h4{font-size:10pt;color:#1a526b;margin:5mm 0 2mm;page-break-after:avoid}
h1:first-child,h2:first-child{border-top:0}
p{margin:0 0 4.2mm;orphans:3;widows:3}
blockquote {margin:6mm 0;padding:5mm 6mm; border-left:3px solid #c9964d; background:#f2f7f8; color:#193f52; page-break-inside:avoid}
blockquote p:last-child{margin:0}
a{color:#0a607f;text-decoration:none}
strong{font-weight:700;color:#0d3d53}
em{font-style:italic}
ul,ol {padding-left:6mm; margin:2mm 0 5mm}
li {margin:1.4mm 0;orphans:2;widows:2}
li p{margin:0}
hr{border:0;border-top:1px solid #d8e5e9;margin:7mm 0}
table {width:100%;border-collapse:collapse;font-size:7.25pt;line-height:1.38; margin:4.5mm 0 6mm;table-layout:auto}
thead {display:table-header-group}
tr {page-break-inside:avoid}
th {color:#fff;background:#16485e;text-align:left;font-weight:700; padding:2.8mm 2.3mm;overflow-wrap:anywhere}
td {padding:2.45mm 2.3mm;vertical-align:top;border-bottom:1px solid #dce8ec;overflow-wrap:anywhere}
tr:nth-child(even) td{background:#f4f8fa}
table p{margin:0}
code{font-family:"DejaVu Sans Mono",monospace;background:#f0f5f6;color:#16495c;font-size:.85em;overflow-wrap:anywhere}
pre{white-space:pre-wrap;background:#102d3c;color:#f1f8fc;border-radius:5px;padding:4mm;font-size:7.9pt;line-height:1.46;overflow-wrap:anywhere;page-break-inside:avoid}
pre code{background:none;color:inherit;white-space:pre-wrap}
.figure{margin:5mm 0 8mm; page-break-inside:avoid}
.figure img{display:block;width:100%;height:auto}
.figcaption{font-size:7.8pt;line-height:1.4;color:#526a78;padding:2mm 1mm 0}
.figureboard {page-break-after:always; padding-top:4mm}
.figureboard .figure{margin:5mm 0 8mm}
.doc-body {padding:0}
.doc-body img{max-width:100%}
.manuscript-tag{margin:0 0 4mm;font-size:8pt;letter-spacing:1px;color:#80949e}
.document-source {font-size:7.5pt;color:#748994;border-top:1px solid #d9e4e9;padding:5mm 0 1mm;margin-top:12mm;overflow-wrap:anywhere}
.markdown-body {line-height:1.52}
.markdown-body > h1:first-child {display:none}
.suppress-first-title {display:none}
"""

def urlify(markup, sourcepath):
    # Absolute / relative links in each PDF open the corresponding private repository file.
    base=Path(sourcepath).parent
    def repl(m):
        attr,val=m.group(1),m.group(2)
        if val.startswith(("https://","http://","mailto:","#","data:")):return m.group(0)
        clean=val.split("#",1)[0]
        frag=val[len(clean):]
        parts=[]
        for token in str(base.joinpath(clean)).split("/"):
            if token in ("","."):continue
            if token=="..":
                if parts:parts.pop()
            else:parts.append(token)
        return attr+'="'+esc(REPO+quote("/".join(parts),safe="/")+frag)+'"'
    return re.sub(r'(href)="([^"]+)"',repl,markup)

def title_and_toc(markup):
    matched=list(re.finditer(r'<h([1-6])>(.*?)</h\1>',markup,re.S))
    contents=[]; idx=[0]
    def replacing(m):
        level=int(m.group(1))
        body=m.group(2)
        plain=re.sub(r'<[^>]*>','',body)
        plain=html.unescape(plain)
        slug=re.sub(r'[^a-z0-9]+','-',plain.lower()).strip("-")[:56] or "section"
        idx[0]+=1
        sid=slug+"-"+str(idx[0])
        if level in (2,3):contents.append((level,plain,sid))
        return f'<h{level} id="{sid}">{body}</h{level}>'
    replaced=re.sub(r'<h([1-6])>(.*?)</h\1>',replacing,markup,flags=re.S)
    return replaced,contents

def figure_block(fid):
    cap,svg=FIGS[fid]
    return f'<div class="figure"><img alt="{esc(cap)}" src="{svguri(svg)}"/><div class="figcaption">{esc(cap)} · Numbers are drawn from the indicated source receipts.</div></div>'

def html_document(doc, md_source, commit):
    md=MarkdownIt("commonmark",{"html":False,"breaks":False,"linkify":False}).enable("table").enable("strikethrough")
    rendered=urlify(md.render(md_source),doc.path)
    rendered,contents=title_and_toc(rendered)
    label=esc(doc.category); title=esc(doc.title); dek=esc(doc.dek)
    cover=f'''<section class="cover">
      <div class="eyebrow">JARED WILDER  /  RESEARCH VAULT</div>
      <div class="headline">{title}</div>
      <div class="rule"></div>
      <div class="dek">{dek}</div>
      <div class="crest">EVIDENCE  •  METHODS  •  CLINICAL VALIDATION</div>
      <div class="proof">PRIVATE RESEARCH EDITION  /  SOURCE COMMIT {esc(commit[:12])}  /  17 OCTOBER 2026</div>
    </section>'''
    content_count=len(contents)
    # Keep the contents guide to one page: for long reports, use the top-level sections only.
    toc_sections=[x for x in contents if x[0]==2] if len(contents)>13 else contents
    if len(toc_sections)>14:toc_sections=toc_sections[:14]
    toc_entries="".join(f'<li><a href="#{sid}">{esc(name)}</a></li>' for level,name,sid in toc_sections)
    toc=f'<section class="frontmatter"><div class="section-mark">DOCUMENT GUIDE</div><h1>Inside this document</h1><p class="lead">A faithful, typographically edited presentation of the source Markdown. Technical figures are supplemental and do not change the underlying findings.</p><ol class="toc">{toc_entries}</ol></section>' if content_count >= 5 else ""
    figures=""
    if doc.figs:
        figures=f'<section class="figureboard"><div class="section-mark">RESEARCH FIGURES</div><h1>Evidence at a glance</h1>'+''.join(figure_block(x) for x in doc.figs)+'</section>'
    source=f'<div class="document-source">Original Markdown: <a href="{esc(REPO+quote(doc.path,safe="/"))}">{esc(doc.path)}</a> · Commit {esc(commit[:12])}. All scientific claims retain the source document’s wording, numbering and evidence scope.</div>'
    full=f'''<!doctype html><html><head><meta charset="utf-8"><title>{title}</title></head><body>
      <div class="running-category" style="display:none">{label}</div>{cover}{toc}{figures}
      <main class="markdown-body">{rendered}{source}</main></body></html>'''
    return full

def write_index(out, docs, produced, commit):
    sections={}
    for d in docs:sections.setdefault(d.category,[]).append(d)
    info=[f'<section class="cover"><div class="eyebrow">JARED WILDER / '+VTITLE+'</div><div class="headline">The Human-Facing Research Collection</div><div class="rule"></div><div class="dek">All clinical, scientific, evidence and intellectual-property documents, typeset as a consistent private publication series.</div><div class="crest">15 SOURCE DOCUMENTS  •  ORIGINAL RESEARCH RECORD RETAINED</div><div class="proof">SOURCE COMMIT {esc(commit[:12])}  /  17 OCTOBER 2026</div></section>']
    info.append('<h1>Collection guide</h1><p>Each PDF is a full rendition of its source document, with references preserved as hyperlinks to the private repository. The papers and patent disclosure are research drafts. Figures summarize measurements already recorded in the vault.</p>')
    for cat,dd in sections.items():
        info.append(f'<h2>{esc(cat)}</h2><table><thead><tr><th>Document</th><th>Scope</th></tr></thead><tbody>')
        for d in dd:
            name=produced[d.path].name
            info.append(f'<tr><td><a href="{quote(name)}">{esc(d.title)}</a></td><td>{esc(d.dek)}</td></tr>')
        info.append('</tbody></table>')
    info.append('<h2>Research stages and confidence</h2><p><strong>Retrospective scientific results:</strong> evaluate detection, model ranking and workload scenarios on historical records. <strong>Prospective next step:</strong> verify time-valid inputs, clinician review of issues and real workflow. <strong>Clinical benefit:</strong> requires an appropriately governed intervention study. <strong>Patent:</strong> confidential disclosure; claims and prior art require professional counsel.</p>')
    outpdf=out/"00-Collection-Guide.pdf"
    HTML(string="<!DOCTYPE html><html><meta charset='utf-8'><body>"+"".join(info)+"</body></html>",base_url=str(ROOT)).write_pdf(str(outpdf),stylesheets=[CSS(string=STYLE)])
    return outpdf

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",default="dist/pdf-collection")
    parser.add_argument("--commit",default=os.environ.get("GITHUB_SHA","main"))
    args=parser.parse_args()
    out=Path(args.out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    produced={}
    diagnostics=[]
    for num,doc in enumerate(DOCS,1):
        inp=ROOT/doc.path
        if not inp.exists():raise FileNotFoundError(f"Human document missing: {doc.path}")
        raw=inp.read_text(encoding="utf-8")
        if not raw.strip():raise ValueError(f"Empty document: {doc.path}")
        markup=html_document(doc,raw,args.commit)
        pdf=out/f"{num:02d}-{re.sub(r'[^a-z0-9]+','-',doc.title.lower()).strip('-')}.pdf"
        HTML(string=markup,base_url=str(ROOT)).write_pdf(str(pdf),stylesheets=[CSS(string=STYLE)],presentational_hints=False)
        r=PdfReader(str(pdf))
        if len(r.pages)<2:raise RuntimeError(f"Unexpected short PDF: {doc.path}")
        extracted=" ".join((p.extract_text() or "") for p in r.pages)
        if len(extracted)<1000 and len(raw)>1800:raise RuntimeError(f"Text extraction too short: {doc.path}")
        produced[doc.path]=pdf
        diagnostics.append({"source":doc.path,"pdf":pdf.name,"pages":len(r.pages),"bytes":pdf.stat().st_size,"source_sha256":hashlib.sha256(raw.encode("utf-8")).hexdigest()})
        print(f"[{num:02d}/{len(DOCS)}] {pdf.name}: {len(r.pages)} pages",flush=True)
    index=write_index(out,DOCS,produced,args.commit)
    allpdf=[index]+list(produced.values())
    combined=out/(VSLUG+"-Complete-Research-Dossier.pdf")
    writer=PdfWriter()
    for f in allpdf:
        reader=PdfReader(str(f))
        for page in reader.pages:writer.add_page(page)
    writer.add_metadata({"/Title":VTITLE.title()+" - Complete Research Dossier","/Author":"Jared Wilder","/Subject":"Private ICU kidney injury and deterioration research"})
    with combined.open("wb") as dest:writer.write(dest)
    fullzip=out.parent/(VSLUG+"-Human-Documents-PDFs.zip")
    with zipfile.ZipFile(fullzip,"w",zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for f in sorted(out.glob("*.pdf")):z.write(f,f.name)
    info={"source_commit":args.commit,"source_count":len(DOCS),"pdf_count":len(allpdf)+1,"combined_pages":len(PdfReader(str(combined)).pages),"files":diagnostics,"zip_name":fullzip.name,"private_repo":REPO}
    (out/"MANIFEST.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    print(f"SUCCESS: {len(allpdf)+1} PDFs, {info['combined_pages']} dossier pages; ZIP {fullzip.name}",flush=True)

if __name__=="__main__":main()
