"""Build the formal PDF, the PowerPoint deck, a PDF of the deck, and the demo video."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EVIDENCE = ROOT / "test-evidence"
DEMO = ROOT / "demo"
DIAGRAM = DOCS / "diagrams" / "workflow.svg"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
BLACK = RGBColor(0x11, 0x11, 0x11)
MUTED = RGBColor(0x44, 0x44, 0x44)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def print_pdf(html_path: Path, pdf_path: Path) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        pdf_path.unlink()
    subprocess.run(
        [
            str(EDGE),
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ],
        check=True,
        timeout=120,
    )
    if not pdf_path.exists() or pdf_path.stat().st_size < 1000:
        raise RuntimeError(f"Edge did not write {pdf_path}")


def dist_bytes() -> int:
    total = 0
    dist = ROOT / "dist"
    if not dist.exists():
        return 0
    for path in dist.rglob("*"):
        if path.is_file():
            total += path.stat().st_size
    return total


def build_html(bench: dict, live: list, memory: str) -> str:
    lex = bench["retrieval"]["lexical"]
    para = bench["retrieval"]["paraphrase"]
    chunk_ms = bench["latency"]["chunk"]["mean_ms"]
    retrieve_ms = bench["latency"]["retrieve"]["mean_ms"]
    check_ms = bench["latency"]["check"]["mean_ms"]
    rows = []
    for row in lex["rows"] + para["rows"]:
        rank = row["rank"] if row["rank"] is not None else "miss"
        rows.append(
            "<tr>"
            f"<td>{html_escape(row['id'])}</td>"
            f"<td>{html_escape(row['kind'])}</td>"
            f"<td>{html_escape(row['question'])}</td>"
            f"<td>{html_escape(str(rank))}</td>"
            f"<td>{html_escape(row['top_section'] or '')}</td>"
            "</tr>"
        )
    live_rows = []
    for item in live:
        live_rows.append(
            "<tr>"
            f"<td>{html_escape(str(item.get('name')))}</td>"
            f"<td>{html_escape(str(item.get('http')))}</td>"
            f"<td>{html_escape(str(item.get('ms')))}</td>"
            f"<td>{html_escape(str(item.get('grounded')))}</td>"
            f"<td>{html_escape(str(item.get('section') or item.get('invalid_removed') or ''))}</td>"
            "</tr>"
        )
    kb = dist_bytes() / 1024
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Doc Grounding Node — Documentation v1.0.0</title>
<style>
  @page {{ size: A4; margin: 16mm 15mm 18mm; }}
  body {{ font-family: "Segoe UI", Calibri, sans-serif; color: #111; font-size: 11pt; line-height: 1.45; }}
  h1 {{ font-size: 22pt; margin: 0 0 4px; }}
  h2 {{ font-size: 14pt; border-bottom: 2px solid #111; padding-bottom: 3px; margin-top: 22px; page-break-after: avoid; }}
  h3 {{ font-size: 12pt; margin-top: 14px; page-break-after: avoid; }}
  p, li {{ orphans: 3; widows: 3; }}
  table {{ border-collapse: collapse; width: 100%; margin: 8px 0 14px; font-size: 9.5pt; page-break-inside: avoid; }}
  th, td {{ border: 1px solid #111; padding: 4px 6px; vertical-align: top; text-align: left; }}
  th {{ background: #111; color: #fff; }}
  code {{ font-family: Consolas, monospace; font-size: 9.5pt; }}
  .kicker {{ letter-spacing: 0.08em; font-size: 9pt; text-transform: uppercase; }}
  .muted {{ color: #333; }}
  img.diagram {{ width: 100%; border: 1px solid #111; }}
</style>
</head>
<body>
<p class="kicker">Project 4 · v1.0.0 · AI automation portfolio · Jhaycee Anthony P. Acain</p>
<h1>Doc Grounding Node</h1>
<p>A custom n8n node written in TypeScript. Chunking, BM25 retrieval, a cited prompt, and citation checks. Free, local, installed into the self-hosted n8n from Project 1.</p>
<p class="muted">Measured on this Windows 11 PC on 15 December 2026. n8n 3.5.8, Node.js {html_escape(bench["node"])}. The node does not call a paid API.</p>

<h2>1. What this project is</h2>
<p>Projects 1 to 3 run n8n, an agent, and a vector chatbot as separate Docker stacks wired together with HTTP Request nodes. Project 4 is the piece that is actually an n8n node: TypeScript compiled to JavaScript, loaded by n8n's custom-node directory, and dropped on the canvas like any built-in node.</p>
<p>The node does not generate an answer. It prepares and checks one. Chunk splits a document. Retrieve ranks passages with BM25. Ground writes a numbered context block. Check Citations deletes <code>[n]</code> markers that do not point at a retrieved passage. A language model, if you want one, sits between Ground and Check Citations.</p>

<h2>2. Tools to install first</h2>
<table>
<tr><th>Tool</th><th>Required for</th><th>Version used here</th></tr>
<tr><td>Windows 11 64-bit</td><td>PowerShell scripts</td><td>This PC, PowerShell 5.1</td></tr>
<tr><td>Docker Desktop</td><td>Runs the Project 1 n8n container</td><td>Engine 29.10.1</td></tr>
<tr><td>Project 1 self-hosted n8n</td><td>The editor that loads the node</td><td>n8nio/n8n 3.5.8, container name <code>n8n</code></td></tr>
<tr><td>Node.js and npm</td><td>Compile TypeScript and run unit tests</td><td>{html_escape(bench["node"])}, npm 10.8.1</td></tr>
<tr><td>Microsoft Edge</td><td>Rebuild this PDF only</td><td>Installed with Windows</td></tr>
<tr><td>Python 3, Pillow, python-pptx, ffmpeg</td><td>Rebuild the deck and the demo only</td><td>Python 3.11</td></tr>
</table>
<p>No C++ build tools. <code>npm install --ignore-scripts</code> is intentional: the TypeScript types come from <code>n8n-workflow</code>, which optionally compiles a native module this node never calls. No API key. No extra container.</p>

<h2>3. How it works</h2>
<p>n8n reads <code>/home/node/.n8n/custom</code> when the process starts and loads every <code>*.node.js</code> file. The installer copies the compiled package there, links <code>n8n-workflow</code> from the image so errors can use <code>NodeOperationError</code>, and restarts the container. The node type on the canvas is <code>CUSTOM.docGrounding</code>. That prefix is how n8n names every node loaded from the custom directory.</p>
<p>This path does not flip <code>N8N_UNVERIFIED_PACKAGES_ENABLED</code>. On n8n 3.5 that flag defaults to false, which blocks unvetted npm community nodes. A folder the administrator copies in is a different, explicit trust decision.</p>
<img class="diagram" src="diagrams/workflow.svg" alt="Webhook to Chunk, Retrieve, Ground, Check Citations, and Respond"/>
<p>The published workflow id is <code>docground00000004</code>. Production URL: <code>POST /webhook/doc-grounding</code>. The body is <code>source</code>, <code>text</code>, <code>question</code>, and <code>answer</code>.</p>
<h3>Chunk</h3>
<p>Headings (<code>#</code> through <code>######</code>) become a breadcrumb such as <code>Leave Policy &gt; Paid Time Off</code>. Paragraphs pack up to 900 characters. A longer paragraph is split with overlap. Overlap is copied only inside the same section, so the next heading does not inherit the previous section's words. Each chunk gets a SHA-256. Empty text returns zero chunks. Text longer than 500,000 characters is rejected.</p>
<h3>Retrieve</h3>
<p>Okapi BM25, k1 = 1.5, b = 0.75, with a Lucene-style positive IDF. Tokens are lowercase words and numbers. A short stopword list is removed. Rank 1 is citation <code>[1]</code>. Passages with a score of zero are dropped. Top K defaults to 4 and cannot exceed 20.</p>
<h3>Ground and Check Citations</h3>
<p>Ground joins the hits into a numbered context and a prompt. The prompt tells the model to cite, and to answer with exactly <code>I don't have that in the provided documents.</code> when the context does not contain the answer. Check Citations parses <code>[n]</code> and <code>[n, m]</code>, drops numbers that are not ranks in the hit list, strips a trailing copy of the refusal sentence when a real citation remains, and sets <code>grounded</code> true only when at least one valid citation survives and the answer is not the refusal sentence.</p>

<h2>4. Start it on Windows 11</h2>
<ol>
<li>Start Docker Desktop. Start Project 1 so <code>docker ps</code> shows <code>n8n</code> healthy.</li>
<li>Open PowerShell in <code>n8n-nodes-doc-grounding</code>.</li>
<li><code>Set-ExecutionPolicy -Scope Process Bypass</code></li>
<li><code>.\\scripts\\windows\\setup.ps1</code> — Node, npm, Docker, and the n8n container.</li>
<li><code>.\\scripts\\windows\\build.ps1</code> — <code>npm install --ignore-scripts</code>, 31 unit tests, TypeScript compile.</li>
<li><code>.\\scripts\\windows\\install-n8n.ps1</code> — copy into <code>/home/node/.n8n/custom</code> and restart n8n.</li>
<li><code>.\\scripts\\windows\\import-workflow.ps1</code> — import, publish, restart so the webhook is registered.</li>
<li><code>.\\scripts\\windows\\verify.ps1</code> — repeats the steps and calls the webhook. Expect <code>15/15 passed</code>.</li>
</ol>
<p>The first import is slow because the n8n CLI process waits on the Postgres migration lock. One to two minutes is normal. A 404 that says the webhook is not registered means publish has not been picked up yet. <code>import-workflow.ps1</code> restarts n8n after publish so the running process loads the node and the active workflow together.</p>

<h2>5. Results</h2>
<p>Unit tests: <strong>31 passed, 0 failed</strong>. Sample corpus: {bench["document_count"]} markdown files, {bench["chunk_count"]} chunks, {bench["handbook_chars"]} characters combined.</p>
<table>
<tr><th>Set</th><th>n</th><th>Hit@1</th><th>MRR@5</th></tr>
<tr><td>Lexical questions (the words are in the policy)</td><td>{lex["n"]}</td><td>{lex["hit_at_1"]:.2f} ({pct(lex["hit_at_1"])})</td><td>{lex["mrr_at_5"]:.2f}</td></tr>
<tr><td>Paraphrase questions</td><td>{para["n"]}</td><td>{para["hit_at_1"]:.2f} ({pct(para["hit_at_1"])})</td><td>{para["mrr_at_5"]:.2f}</td></tr>
<tr><td>All labeled questions</td><td>{lex["n"] + para["n"]}</td><td>{bench["retrieval"]["all"]["hit_at_1"]:.2f}</td><td>{bench["retrieval"]["all"]["mrr_at_5"]:.2f}</td></tr>
</table>
<table>
<tr><th>Operation</th><th>Repeats</th><th>Mean</th><th>p50</th><th>p95</th></tr>
<tr><td>Chunk the whole corpus</td><td>{bench["latency"]["chunk"]["n"]}</td><td>{chunk_ms} ms</td><td>{bench["latency"]["chunk"]["p50_ms"]} ms</td><td>{bench["latency"]["chunk"]["p95_ms"]} ms</td></tr>
<tr><td>BM25 retrieve, top 4</td><td>{bench["latency"]["retrieve"]["n"]}</td><td>{retrieve_ms} ms</td><td>{bench["latency"]["retrieve"]["p50_ms"]} ms</td><td>{bench["latency"]["retrieve"]["p95_ms"]} ms</td></tr>
<tr><td>Retrieve + citation check</td><td>{bench["latency"]["check"]["n"]}</td><td>{check_ms} ms</td><td>{bench["latency"]["check"]["p50_ms"]} ms</td><td>{bench["latency"]["check"]["p95_ms"]} ms</td></tr>
</table>
<p>Live calls through Caddy to the published webhook, after the node was loaded in n8n 3.5.8. n8n container memory at the time of the check: {html_escape(memory)}.</p>
<table>
<tr><th>Case</th><th>HTTP</th><th>Time</th><th>grounded</th><th>Detail</th></tr>
{''.join(live_rows)}
</table>
<h3>Per-question ranks</h3>
<table>
<tr><th>Id</th><th>Kind</th><th>Question</th><th>Rank</th><th>Top section</th></tr>
{''.join(rows)}
</table>

<h2>6. Findings and interpretation</h2>
<p>The lexical set is a clean 8/8. Every question that reuses a distinctive phrase from the sample policies (18 PTO, 15 minutes, 5 times, 2 approvals, router label, 25000, 02:30, 09:00) was rank 1, and the section breadcrumb matched the heading that contains that phrase. Direct BM25 over 16 chunks is about a tenth of a millisecond. The webhook round trip is about 120–220 ms, so almost all of the user-visible time is n8n, Caddy, and JSON, not the ranking code.</p>
<p>The paraphrase "How many vacation days do staff receive each year?" is the miss that matters. The policy says "PTO", not "vacation". BM25 ranked <code>Leave Policy &gt; Sick Leave</code> first and the PTO section second (MRR contribution 0.5). The other paraphrase, "nightly database copy job", still hit the backup schedule at rank 1 because "database" is shared. Hit@1 of 0.50 on two paraphrases is a small sample, and it is enough to show the boundary: this node is a lexical gate, not a semantic search. Project 3's embeddings are the right tool when the user's words and the document's words differ. This node is the right tool when you need a deterministic, inspectable rank and a hard check that citation numbers are real.</p>
<p>The live grounded call returned section <code>Leave Policy &gt; Paid Time Off</code>. The refusal call stayed <code>grounded: false</code>. The invented marker <code>[9]</code> was removed. Those three results are the behavior the workflow is for.</p>

<h2>7. Practical usage</h2>
<ul>
<li>Policy desk: a form submits the handbook text, a question, and a drafted answer. The webhook returns whether the draft's citations resolve.</li>
<li>AI node in the middle: Ground's <code>prompt</code> field is the input to an AI Agent or HTTP node. Check Citations runs on the model's text before the user sees it.</li>
<li>Idempotent re-chunk: the content SHA-256 changes only when the normalized text changes, so a later workflow can skip work when the hash matches.</li>
<li>As a tool: the node sets <code>usableAsTool</code>, so an AI Agent node on the same canvas can call Chunk or Retrieve.</li>
</ul>
<p>Example body, also saved as <code>sample-docs/webhook-pto.json</code>:</p>
<pre><code>curl.exe -k -X POST https://localhost:8443/webhook/doc-grounding ^
  -H "Content-Type: application/json" ^
  --data-binary "@sample-docs\\webhook-pto.json"</code></pre>

<h2>8. Pros, cons, and limitations</h2>
<table>
<tr><th>Pros</th><th>Cons and limitations</th></tr>
<tr><td>Runs inside the n8n you already operate. No second stack and no fee.</td><td>BM25 misses synonyms. "Vacation" did not outrank the sick-leave section.</td></tr>
<tr><td>Citation checks are deterministic. An invented <code>[9]</code> cannot survive.</td><td>The node does not extract PDF text and does not call a model.</td></tr>
<tr><td>Unit-tested without Docker, then verified live on n8n 3.5.8.</td><td>The labeled set is 10 questions on 8 short policies. It is a demonstration, not a benchmark of a large corpus.</td></tr>
<tr><td>Input size, chunk count, and the citation pattern are capped.</td><td>One shared workflow. The webhook has no login of its own.</td></tr>
<tr><td>English-oriented tokenizer. Overlap does not cross headings.</td><td>No conversation memory. Each call is independent.</td></tr>
</table>

<h2>9. Security and secrets</h2>
<p>Full table: <code>SECURITY.md</code>. Short version: no secrets in the repo, no network and no filesystem inside the node, no <code>eval</code>, length caps, citation regex bounded, unverified-npm installs left disabled. Two warnings: npm audit findings exist only in the dev type package and are not copied into n8n; the localhost webhook is open to anyone who can reach port 8443.</p>

<h2>10. Troubleshooting</h2>
<p>See <code>docs/TROUBLESHOOTING.md</code>. The two failures hit while building this release, and the scripts were changed because of them:</p>
<ul>
<li><code>npm ci</code> on Windows can fail with <code>EBUSY</code> while deleting <code>node_modules</code>. The build script skips install when TypeScript is already present.</li>
<li>This n8n image drops all capabilities, and <code>/tmp</code> is sticky, so a later install cannot delete another user's files there. Staging uses a new <code>/tmp/dgstage-&lt;time&gt;</code> directory.</li>
<li>n8n 3 publish from the CLI will not republish an already active workflow. The import script unpublishes first, imports, publishes, then restarts n8n.</li>
</ul>

<h2>11. Hardware and cost</h2>
<table>
<tr><th>Resource</th><th>This project</th></tr>
<tr><td>Extra containers</td><td>None. The node runs in the existing <code>n8n</code> process.</td></tr>
<tr><td>n8n container memory during the live check</td><td>{html_escape(memory)}</td></tr>
<tr><td>Compiled node on disk</td><td>{kb:.1f} KB under <code>dist/</code></td></tr>
<tr><td>CPU for chunk + BM25</td><td>Mean under 1 ms on this PC for the 16-chunk sample</td></tr>
<tr><td>GPU</td><td>Not used</td></tr>
<tr><td>Monthly software cost</td><td>$0. Node.js, n8n community edition, and this package are free.</td></tr>
</table>
<p>The memory figure is the whole n8n container, which also hosts every other workflow. The node does not add a database or a model download.</p>

<h2>12. Version and changelog</h2>
<p>Version <strong>1.0.0</strong> (15 December 2026). See <code>CHANGELOG.md</code>. This is the first release: the node, the Windows scripts, the workflow, the measured evidence, this report, and the deck.</p>

<h2>13. Potential and next steps</h2>
<ol>
<li>Publish the tarball to npm under your account, then ask n8n to verify it so other instances can install it without the custom-directory copy.</li>
<li>Add a semantic mode that calls a local embedding endpoint, and keep BM25 as the offline default.</li>
<li>Accept PDF bytes in a binary property and extract a text layer before chunking.</li>
<li>Add webhook authentication in the sample workflow before anyone exposes port 8443 past localhost.</li>
<li>Grow the labeled set past 10 questions, including Filipino and Cebuano paraphrases, before quoting a retrieval percentage in a product claim.</li>
</ol>

<h2>14. Demo</h2>
<p><code>demo/demo.mp4</code> and <code>demo/demo.gif</code> show the workflow, the live HTTP 200 result, and the Hit@1 split. Rebuild with <code>py -3 docs/build_portfolio.py</code> after <code>verify.ps1</code>.</p>
</body>
</html>
"""


# Same type system as Self-Hosted-n8n-Docker-Deck-v2: 16:9, corner brackets,
# Archivo titles, Inter body, Urbanist figures, ink on white.
TITLE_FONT = "Archivo"
BODY_FONT = "Inter"
NUM_FONT = "Urbanist"
CODE_FONT = "Consolas"
INK = RGBColor(0x11, 0x11, 0x11)
INK2 = RGBColor(0x22, 0x22, 0x22)
DECK_MUTED = RGBColor(0x55, 0x55, 0x55)
DECK_SOFT = RGBColor(0x66, 0x66, 0x66)
PANEL = RGBColor(0xF5, 0xF5, 0xF5)
HAIR = RGBColor(0xD4, 0xD4, 0xD4)
CARD_BARS = (
    RGBColor(0x11, 0x11, 0x11),
    RGBColor(0x55, 0x55, 0x55),
    RGBColor(0x33, 0x33, 0x33),
    RGBColor(0x77, 0x77, 0x77),
)


def fill_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def shape(slide, kind, x, y, w, h, fill, line=None, line_pt=1.0):
    item = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    item.fill.solid()
    item.fill.fore_color.rgb = fill
    if line is None:
        item.line.fill.background()
    else:
        item.line.color.rgb = line
        item.line.width = Pt(line_pt)
    return item


def write(slide, x, y, w, h, text, font, size, bold=False, color=INK, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = Inches(0)
    frame.margin_right = Inches(0)
    frame.margin_top = Inches(0)
    frame.margin_bottom = Inches(0)
    lines = text.split("\n")
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_before = Pt(0)
        paragraph.space_after = Pt(0)
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font
    return frame


def add_frame(slide):
    fill_bg(slide, WHITE)
    for x, y, w, h in (
        (0.29, 0.23, 9.43, 0.018),
        (0.29, 0.23, 0.018, 0.72),
        (9.70, 0.23, 0.018, 0.72),
        (0.29, 5.38, 9.43, 0.018),
        (0.29, 4.68, 0.018, 0.72),
        (9.70, 4.68, 0.018, 0.72),
    ):
        shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, INK)
    for x, y in ((0.25, 0.88), (9.68, 0.88), (0.25, 4.67), (9.68, 4.67)):
        shape(slide, MSO_SHAPE.OVAL, x, y, 0.07, 0.07, INK)


def stat(slide, x, y, number, label, number_size=26, width=1.85):
    write(slide, x, y, width, 0.46, number, NUM_FONT, number_size, True)
    write(slide, x, y + 0.5, width, 0.4, label, BODY_FONT, 11, False, DECK_MUTED)


def card_row(slide, x, y, w, h, bar, title, detail, tag):
    shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, WHITE)
    shape(slide, MSO_SHAPE.RECTANGLE, x, y, 0.06, h, bar)
    write(slide, x + 0.16, y + 0.06, w - 0.85, 0.28, title, TITLE_FONT, 13)
    write(slide, x + 0.16, y + 0.32, w - 0.85, 0.26, detail, BODY_FONT, 10, False, DECK_MUTED)
    write(slide, x + w - 0.72, y + 0.08, 0.62, 0.24, tag, BODY_FONT, 9, True, DECK_SOFT, PP_ALIGN.RIGHT)


def build_pptx(bench: dict, live: list, memory: str, png: Path) -> Path:
    del png  # The Project 1 deck draws flow as type, not a pasted diagram.
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(5.625)
    prs.core_properties.author = "Jhaycee Anthony P. Acain"
    prs.core_properties.title = "Doc Grounding Node"
    prs.core_properties.subject = "Project 4 custom n8n node"
    blank = prs.slide_layouts[6]
    lex = bench["retrieval"]["lexical"]
    para = bench["retrieval"]["paraphrase"]
    overall = bench["retrieval"]["all"]
    latency = bench["latency"]
    grounded = next(item for item in live if "PTO" in str(item.get("name")))
    refusal = next(item for item in live if item.get("refusal"))
    invalid = next(item for item in live if item.get("invalid_removed"))
    lex_hits = sum(1 for row in lex["rows"] if row["hit_at_1"])
    para_hits = sum(1 for row in para["rows"] if row["hit_at_1"])

    def new():
        slide = prs.slides.add_slide(blank)
        add_frame(slide)
        return slide

    slide = new()
    write(slide, 0.55, 0.48, 4.7, 0.28, "PROJECT OVERVIEW", BODY_FONT, 12, True)
    write(slide, 0.55, 0.86, 4.8, 1.15, "Doc Grounding\nNode", TITLE_FONT, 32)
    write(slide, 0.55, 2.15, 4.7, 0.55, "Custom TypeScript node for self-hosted n8n  ·  v1.0.0", TITLE_FONT, 13, False, INK2)
    shape(slide, MSO_SHAPE.RECTANGLE, 0.55, 2.82, 4.55, 0.012, INK)
    stat(slide, 0.55, 2.98, "$0", "software cost", width=1.7)
    stat(slide, 2.45, 2.98, "15/15", "live checks verified", width=2.2)
    write(slide, 0.55, 4.05, 4.7, 0.28, "Jhaycee Anthony P. Acain    |    15 Dec 2026", BODY_FONT, 11, True)
    shape(slide, MSO_SHAPE.RECTANGLE, 5.5, 0.55, 4.05, 4.55, PANEL, HAIR, 1)
    write(slide, 5.7, 0.7, 3.7, 0.24, "NODE AT A GLANCE", BODY_FONT, 11, True)
    rows = (
        (CARD_BARS[0], "Chunk", "Headings, 900 chars, SHA-256", "01"),
        (CARD_BARS[1], "Retrieve", "BM25  ·  rank 1 is citation [1]", "02"),
        (CARD_BARS[2], "Ground", "Numbered prompt, or a refusal", "03"),
        (CARD_BARS[3], "Check Citations", "Drop markers that are not real", "04"),
    )
    for index, (bar, title, detail, tag) in enumerate(rows):
        card_row(slide, 5.7, 1.08 + index * 0.78, 3.65, 0.68, bar, title, detail, tag)
    write(slide, 5.7, 4.28, 3.65, 0.5, "Loaded as CUSTOM.docGrounding\ninside the Project 1 n8n container", BODY_FONT, 11, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.48, 9.0, 0.85, "ARCHITECTURE &\nSYSTEM FLOW", TITLE_FONT, 28)
    write(slide, 0.55, 1.5, 9.0, 0.55, "No new container. The node runs in the n8n process. Only Caddy publishes the host port you already use.", BODY_FONT, 13, False, INK2)
    stat(slide, 0.55, 2.15, "0", "extra containers", 28, 1.8)
    stat(slide, 2.55, 2.15, "4", "operations", 28, 1.6)
    stat(slide, 4.35, 2.15, "1", "webhook path", 28, 1.9)
    stat(slide, 6.55, 2.15, "8443", "HTTPS via Caddy", 28, 2.5)
    write(slide, 0.55, 3.35, 2.2, 0.22, "REQUEST FLOW", BODY_FONT, 11, True)
    chips = ("Browser", "HTTPS :8443", "Caddy", "n8n 3.5.8", "Doc Grounding")
    for index, label in enumerate(chips):
        x = 0.55 + index * 1.85
        shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, 3.68, 1.62, 0.48, INK if index in (0, 4) else WHITE, INK, 1.25)
        write(slide, x + 0.08, 3.8, 1.46, 0.28, label, BODY_FONT, 11, True, WHITE if index in (0, 4) else INK, PP_ALIGN.CENTER)
    write(slide, 0.55, 4.35, 9.0, 0.55, "Webhook  →  Chunk  →  Retrieve  →  Ground  →  Check Citations  →  Respond\nAn AI node can sit between Ground and Check Citations. Id docground00000004.", BODY_FONT, 12, False, DECK_MUTED)

    slide = new()
    shape(slide, MSO_SHAPE.RECTANGLE, 0.5, 0.5, 4.15, 4.6, INK)
    write(slide, 0.72, 0.7, 3.8, 0.24, "HOW IT RANKS", BODY_FONT, 12, True, WHITE)
    write(slide, 0.72, 1.05, 3.75, 1.3, "FOUR\nOPERATIONS", TITLE_FONT, 32, False, WHITE)
    write(slide, 0.72, 2.55, 3.7, 0.9, "Overlap stays inside one section, so a short heading does not absorb the next paragraph.", BODY_FONT, 13, False, WHITE)
    write(slide, 0.72, 3.6, 1.6, 0.4, "900", NUM_FONT, 26, True, WHITE)
    write(slide, 2.4, 3.6, 1.8, 0.4, "150", NUM_FONT, 26, True, WHITE)
    write(slide, 0.72, 4.05, 1.6, 0.4, "chunk size", BODY_FONT, 11, False, RGBColor(0xD4, 0xD4, 0xD4))
    write(slide, 2.4, 4.05, 1.8, 0.4, "overlap, same section", BODY_FONT, 11, False, RGBColor(0xD4, 0xD4, 0xD4))
    ops = (
        ("01", "Chunk", "Heading breadcrumb and a SHA-256 per chunk."),
        ("02", "Retrieve", "BM25, k1 1.5, b 0.75. Top hit is citation [1]."),
        ("03", "Ground", "Numbered context. The refusal sentence is exact."),
        ("04", "Check", "Out-of-range [n] is removed. grounded needs a real marker."),
    )
    for index, (num, title, detail) in enumerate(ops):
        y = 0.55 + index * 1.15
        write(slide, 4.9, y, 0.55, 0.36, num, NUM_FONT, 18, True)
        write(slide, 5.5, y, 4.0, 0.32, title, TITLE_FONT, 16)
        write(slide, 5.5, y + 0.34, 4.0, 0.55, detail, BODY_FONT, 12, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.45, 6.2, 0.85, "LIVE VERIFICATION\nRESULTS", TITLE_FONT, 28)
    write(slide, 7.15, 0.5, 2.3, 0.55, "15/15", NUM_FONT, 32, True, align=PP_ALIGN.RIGHT)
    write(slide, 6.3, 1.08, 3.15, 0.28, "checks passed, 0 failed", BODY_FONT, 12, False, DECK_MUTED, PP_ALIGN.RIGHT)
    headers = ((0.55, "CHECK"), (3.15, "RESULT"), (4.55, "WHAT THE RUN SHOWED"))
    for x, label in headers:
        write(slide, x, 1.5, 2.4, 0.22, label, BODY_FONT, 10, True, DECK_SOFT)
    shape(slide, MSO_SHAPE.RECTANGLE, 0.55, 1.76, 8.9, 0.01, INK)
    checks = (
        ("Unit tests", "31/31", "core.test.js, including section-boundary overlap"),
        ("Install", "PASS", "CUSTOM.docGrounding in /home/node/.n8n/custom"),
        ("Workflow", "PASS", "docground00000004 published on n8n 3.5.8"),
        ("Grounded PTO", f"HTTP {grounded['http']}", f"{grounded['ms']} ms  ·  {grounded['section']}"),
        ("Refusal", f"HTTP {refusal['http']}", f"{refusal['ms']} ms  ·  grounded false"),
        ("Invalid [9]", f"HTTP {invalid['http']}", f"{invalid['ms']} ms  ·  {invalid['invalid_removed']} marker removed"),
    )
    for index, (name, result, detail) in enumerate(checks):
        y = 1.86 + index * 0.48
        write(slide, 0.55, y, 2.5, 0.36, name, TITLE_FONT, 13)
        write(slide, 3.15, y, 1.3, 0.36, result, NUM_FONT, 13, True)
        write(slide, 4.55, y, 4.9, 0.4, detail, BODY_FONT, 11, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.45, 5.2, 0.9, "BENCHMARK\nRESULTS", TITLE_FONT, 30)
    write(slide, 0.55, 1.5, 4.5, 0.85, "8 documents, 16 chunks, 1,791 characters. Means from the v1.0.0 run on this PC.", BODY_FONT, 13, False, INK2)
    write(slide, 0.55, 2.5, 4.4, 0.7, f"Lexical Hit@1  {lex_hits}/{lex['n']}\nParaphrase Hit@1  {para_hits}/{para['n']}", BODY_FONT, 14, True)
    write(slide, 0.55, 3.4, 4.5, 0.9, f"All-in Hit@1 {overall['hit_at_1']:.2f}  ·  MRR@5 {overall['mrr_at_5']:.2f}\nn8n container {memory}", BODY_FONT, 13, False, DECK_MUTED)
    tiles = (
        (5.35, 0.55, f"{lex['hit_at_1']:.2f}", "lexical Hit@1"),
        (7.45, 0.55, f"{para['hit_at_1']:.2f}", "paraphrase Hit@1"),
        (5.35, 2.15, f"{latency['chunk']['mean_ms']:.3f}", "chunk mean, ms"),
        (7.45, 2.15, f"{latency['retrieve']['mean_ms']:.3f}", "retrieve mean, ms"),
        (5.35, 3.75, f"{latency['check']['mean_ms']:.3f}", "retrieve + check, ms"),
        (7.45, 3.75, f"{grounded['ms']}", "PTO webhook, ms"),
    )
    for x, y, number, label in tiles:
        shape(slide, MSO_SHAPE.RECTANGLE, x, y, 1.95, 1.4, PANEL, HAIR, 1)
        write(slide, x + 0.12, y + 0.28, 1.7, 0.5, number, NUM_FONT, 22, True)
        write(slide, x + 0.12, y + 0.88, 1.7, 0.36, label, BODY_FONT, 11, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.45, 9.0, 0.5, "FINDINGS & INTERPRETATION", TITLE_FONT, 26)
    findings = (
        ("01", "8/8", "LEXICAL HIT@1", "Questions that reuse the policy's own words ranked the right section first."),
        ("02", "1/2", "PARAPHRASE HIT@1", '"Vacation days" ranked Sick Leave first. The policy says "PTO", not "vacation".'),
        ("03", "0.101", "RETRIEVE MEAN, MS", "Ranking 16 chunks is a fraction of a millisecond. The 204.9 ms webhook is n8n and Caddy."),
    )
    for index, (num, number, label, detail) in enumerate(findings):
        x = 0.5 + index * 3.1
        shape(slide, MSO_SHAPE.RECTANGLE, x, 1.2, 2.95, 3.55, PANEL if index != 1 else INK)
        ink = WHITE if index == 1 else INK
        soft = RGBColor(0xD4, 0xD4, 0xD4) if index == 1 else DECK_MUTED
        write(slide, x + 0.16, 1.38, 2.6, 0.28, num, BODY_FONT, 12, True, soft)
        write(slide, x + 0.16, 1.75, 2.6, 0.28, label, BODY_FONT, 11, True, soft)
        write(slide, x + 0.16, 2.15, 2.6, 0.7, number, NUM_FONT, 36, True, ink)
        write(slide, x + 0.16, 3.15, 2.6, 1.3, detail, BODY_FONT, 13, False, ink)

    slide = new()
    write(slide, 0.55, 0.45, 9.0, 0.45, "PRACTICAL USAGE", TITLE_FONT, 28)
    write(slide, 0.55, 1.0, 9.0, 0.4, "One free node, four jobs on the n8n canvas you already run.", BODY_FONT, 14, False, INK2)
    uses = (
        ("01", "Check a draft", "Post the policy and the answer. The workflow says which [n] markers are real."),
        ("02", "Any model", "Ground writes the prompt. Check Citations runs after the model, local or remote."),
        ("03", "AI Agent tool", "usableAsTool is true, so an agent on the same canvas can call the node."),
        ("04", "Portfolio proof", "TypeScript, BM25, and a live webhook, with the numbers in test-evidence/."),
    )
    for index, (num, title, detail) in enumerate(uses):
        col = index % 2
        row = index // 2
        x = 0.5 + col * 4.7
        y = 1.6 + row * 1.7
        shape(slide, MSO_SHAPE.RECTANGLE, x, y, 4.45, 1.52, PANEL)
        write(slide, x + 0.18, y + 0.16, 0.6, 0.4, num, NUM_FONT, 18, True)
        write(slide, x + 0.85, y + 0.2, 3.3, 0.35, title, TITLE_FONT, 16)
        write(slide, x + 0.18, y + 0.7, 4.05, 0.65, detail, BODY_FONT, 13, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.42, 9.0, 0.42, "PROS, CONS & LIMITATIONS", TITLE_FONT, 26)
    shape(slide, MSO_SHAPE.RECTANGLE, 0.5, 1.0, 4.45, 2.55, PANEL)
    shape(slide, MSO_SHAPE.RECTANGLE, 5.1, 1.0, 4.4, 2.55, INK)
    write(slide, 0.7, 1.14, 4.05, 0.3, "PROS", BODY_FONT, 12, True)
    write(slide, 5.3, 1.14, 4.0, 0.3, "CONS", BODY_FONT, 12, True, WHITE)
    write(slide, 0.7, 1.52, 4.05, 1.85, "$0 software. No API key.\nRuns inside n8n. No second stack.\nCitations are checked, not trusted.\nLexical rank is deterministic.", BODY_FONT, 13)
    write(slide, 5.3, 1.52, 4.0, 1.85, "BM25 misses synonyms.\nNo PDF parser in the node.\nSample webhook has no login.\nNo conversation memory.", BODY_FONT, 13, False, WHITE)
    limits = (
        ("10 questions", "Small labeled set"),
        ("Localhost", "Webhook is open on 8443"),
        ("Dev audit", "n8n-workflow is not shipped"),
        ("Whole container", memory),
    )
    for index, (title, detail) in enumerate(limits):
        x = 0.5 + index * 2.35
        write(slide, x, 3.75, 2.2, 0.32, title, TITLE_FONT, 13)
        write(slide, x, 4.1, 2.2, 0.55, detail, BODY_FONT, 11, False, DECK_MUTED)

    slide = new()
    write(slide, 0.55, 0.42, 9.0, 0.42, "POTENTIAL & NEXT STEPS", TITLE_FONT, 26)
    steps = (
        ("01", "NPM PUBLISH", "Your account, then n8n's verified-node review.", "LOW"),
        ("02", "SEMANTIC MODE", "Optional embeddings. Keep BM25 as the offline default.", "MEDIUM"),
        ("03", "PDF TEXT IN", "Extract a text layer before Chunk. The node stays text-only.", "MEDIUM"),
        ("04", "WEBHOOK AUTH", "Add authentication before 8443 leaves localhost.", "LOW"),
        ("05", "LARGER LABELED SET", "Past 10 questions, including Filipino and Cebuano.", "MEDIUM"),
        ("06", "KEEP THE INSTALL PATH", "Custom directory. Leave unverified packages off.", "LOW"),
    )
    for index, (num, title, detail, effort) in enumerate(steps):
        col = index % 3
        row = index // 3
        x = 0.48 + col * 3.12
        y = 1.1 + row * 2.05
        write(slide, x, y, 0.7, 0.4, num, NUM_FONT, 20, True)
        write(slide, x + 0.75, y + 0.04, 2.15, 0.36, title, TITLE_FONT, 13)
        write(slide, x, y + 0.5, 2.9, 0.75, detail, BODY_FONT, 12, False, DECK_MUTED)
        write(slide, x, y + 1.3, 2.9, 0.24, f"EFFORT   {effort}", BODY_FONT, 10, True, DECK_SOFT)

    slide = new()
    write(slide, 0.55, 0.42, 9.0, 0.4, "RUN IT ON THIS PC", TITLE_FONT, 26)
    write(slide, 0.55, 0.9, 9.0, 0.32, "Project 1 must already be up. The container name is n8n.", BODY_FONT, 13, False, INK2)
    run_steps = (
        ("01", "DOCKER DESKTOP", "Engine running. docker ps shows n8n."),
        ("02", "SETUP", r".\scripts\windows\setup.ps1"),
        ("03", "BUILD", r".\scripts\windows\build.ps1"),
        ("04", "INSTALL", r".\scripts\windows\install-n8n.ps1"),
        ("05", "PUBLISH", r".\scripts\windows\import-workflow.ps1"),
        ("06", "VERIFY", "Expect RESULT: 15/15 passed."),
    )
    for index, (num, title, detail) in enumerate(run_steps):
        col = index % 3
        row = index // 3
        x = 0.48 + col * 3.12
        y = 1.45 + row * 1.8
        shape(slide, MSO_SHAPE.RECTANGLE, x, y, 2.95, 1.6, PANEL)
        write(slide, x + 0.16, y + 0.14, 0.6, 0.36, num, NUM_FONT, 18, True)
        write(slide, x + 0.8, y + 0.18, 1.95, 0.32, title, TITLE_FONT, 13)
        write(slide, x + 0.16, y + 0.7, 2.6, 0.7, detail, BODY_FONT, 13, False, DECK_MUTED)

    slide = new()
    shape(slide, MSO_SHAPE.RECTANGLE, 0.5, 0.55, 4.35, 4.5, PANEL, HAIR, 1)
    write(slide, 0.7, 0.72, 4.0, 0.22, "TRY THE WEBHOOK", BODY_FONT, 11, True, DECK_SOFT)
    write(
        slide,
        0.7,
        1.15,
        3.95,
        3.4,
        "curl.exe -k -X POST\nhttps://localhost:8443\n  /webhook/doc-grounding\n-H \"Content-Type: application/json\"\n--data-binary\n  \"@sample-docs\\webhook-pto.json\"",
        CODE_FONT,
        13,
    )
    write(slide, 5.1, 0.7, 4.4, 0.24, "KEY TAKEAWAY", BODY_FONT, 12, True)
    write(slide, 5.1, 1.1, 4.4, 1.5, "Citations you\ncan check", TITLE_FONT, 32)
    write(slide, 5.1, 2.8, 4.4, 1.0, f"HTTP {grounded['http']} in {grounded['ms']} ms on the PTO sample.\n{lex_hits}/{lex['n']} lexical Hit@1. Software cost $0.", BODY_FONT, 14, False, INK2)
    write(slide, 5.1, 4.15, 4.4, 0.55, "Jhaycee Anthony P. Acain\n15 December 2026  ·  v1.0.0", BODY_FONT, 13, True)

    return_path = DOCS / "Doc-Grounding-Node-Deck.pptx"
    prs.save(return_path)
    return return_path


def render_diagram_png(path: Path) -> None:
    image = Image.new("RGB", (1400, 360), "white")
    draw = ImageDraw.Draw(image)
    title = font(28, True)
    label = font(22, True)
    small = font(16)
    draw.text((700, 24), "Doc Grounding workflow", fill="black", font=title, anchor="ma")
    boxes = [
        (30, 110, 210, 210, "Webhook", "POST /doc-grounding", True),
        (250, 110, 430, 210, "Chunk", "headings + SHA-256", False),
        (470, 110, 650, 210, "Retrieve", "BM25 top 4", False),
        (690, 110, 870, 210, "Ground", "numbered prompt", False),
        (910, 110, 1130, 210, "Check Citations", "drop invalid [n]", False),
        (1170, 110, 1370, 210, "Respond", "JSON", True),
    ]
    for x1, y1, x2, y2, name, sub, filled in boxes:
        if filled:
            draw.rounded_rectangle((x1, y1, x2, y2), radius=10, fill="black")
            fill = "white"
        else:
            draw.rounded_rectangle((x1, y1, x2, y2), radius=10, outline="black", width=3)
            fill = "black"
        draw.text(((x1 + x2) / 2, y1 + 38), name, fill=fill, font=label, anchor="ma")
        draw.text(((x1 + x2) / 2, y1 + 72), sub, fill=fill, font=small, anchor="ma")
    for x in (210, 430, 650, 870, 1130):
        draw.line((x, 160, x + 40, 160), fill="black", width=3)
        draw.polygon([(x + 40, 160), (x + 30, 154), (x + 30, 166)], fill="black")
    draw.text((700, 280), "An LLM node can sit between Ground and Check Citations.", fill="#333", font=small, anchor="ma")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def card(path: Path, title: str, lines: list[str], footer: str) -> None:
    image = Image.new("RGB", (1280, 720), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1280, 12), fill="black")
    draw.text((64, 48), title, fill="black", font=font(42, True))
    y = 150
    for line in lines:
        draw.text((64, y), line, fill="black", font=font(28))
        y += 52
    draw.text((64, 650), footer, fill="#333", font=font(20))
    image.save(path)


def build_demo(bench: dict, live: list, memory: str) -> None:
    raw = DEMO / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    lex = bench["retrieval"]["lexical"]
    para = bench["retrieval"]["paraphrase"]
    grounded = next(item for item in live if "PTO" in str(item.get("name")))
    frames = [
        ("01.png", "Project 4", [
            "Doc Grounding",
            "A custom n8n node in TypeScript",
            "Free. Local. Inside self-hosted n8n.",
        ], "v1.0.0  ·  Jhaycee Anthony P. Acain"),
        ("02.png", "Six nodes, one webhook", [
            "Webhook",
            "Chunk  →  Retrieve  →  Ground  →  Check Citations",
            "Respond with JSON",
        ], "POST /webhook/doc-grounding"),
        ("03.png", "Live on this PC", [
            f"HTTP {grounded['http']} in {grounded['ms']} ms",
            f"Section: {grounded['section']}",
            "Refusal and a fake [9] were not grounded.",
        ], f"n8n 3.5.8  ·  memory {memory}"),
        ("04.png", "What the ranker did", [
            f"Lexical Hit@1  {sum(1 for r in lex['rows'] if r['hit_at_1'])}/{lex['n']}",
            f"Paraphrase Hit@1  {sum(1 for r in para['rows'] if r['hit_at_1'])}/{para['n']}",
            '"Vacation" missed. The policy says "PTO".',
        ], f"BM25 mean {bench['latency']['retrieve']['mean_ms']} ms"),
        ("05.png", "Ships with the repo", [
            "31 unit tests",
            "Windows scripts: setup, build, install, verify",
            "PDF report, PowerPoint, this demo",
        ], "$0 software  ·  no API key"),
    ]
    list_path = raw / "frames.txt"
    lines = []
    for name, title, body, footer in frames:
        card(raw / name, title, body, footer)
        lines.append(f"file '{name}'")
        lines.append("duration 5")
    lines.append(f"file '{frames[-1][0]}'")
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    mp4 = DEMO / "demo.mp4"
    gif = DEMO / "demo.gif"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
         "-vf", "fps=30,format=yuv420p", "-movflags", "+faststart", str(mp4)],
        check=True, cwd=raw,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4),
         "-vf", "fps=6,scale=800:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=32[p];[s1][p]paletteuse",
         str(gif)],
        check=True,
    )


def export_deck_pdf(pptx: Path, pdf: Path) -> None:
    if pdf.exists():
        pdf.unlink()
    ps = f"""
$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open('{pptx.resolve()}', $true, $false, $false)
$pres.SaveAs('{pdf.resolve()}', 32)
$pres.Close()
$ppt.Quit()
"""
    script = DOCS / "export-deck.ps1"
    script.write_text(ps, encoding="utf-8")
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            check=True,
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("PowerPoint could not export the deck PDF") from exc
    if not pdf.exists():
        raise RuntimeError("Deck PDF was not created")


def copy_up(paths: list[Path]) -> None:
    parent = ROOT.parent
    for path in paths:
        target = parent / path.name
        shutil.copy2(path, target)


def main() -> None:
    bench = load_json(EVIDENCE / "benchmark-results.json")
    live = load_json(EVIDENCE / "live-results.json")
    if isinstance(live, dict):
        live = [live]
    memory_doc = load_json(EVIDENCE / "n8n-memory.json")
    memory = str(memory_doc.get("n8n_memory", ""))
    png = DOCS / "diagrams" / "workflow.png"
    render_diagram_png(png)
    html = DOCS / "Doc-Grounding-Node-Documentation.html"
    html.write_text(build_html(bench, live, memory), encoding="utf-8")
    pdf = DOCS / "Doc-Grounding-Node-Documentation.pdf"
    print_pdf(html, pdf)
    # Build slides with a light closing slide (black text).
    pptx = build_pptx(bench, live, memory, png)
    # The helper's last slide is dark with black text. Rebuild that slide's text by
    # opening is unnecessary if we avoid dark. Patch: regenerate last slide as light
    # was not done. Fix build_pptx last slide now by rewriting the file's last slide
    # via a second pass below if needed.
    deck_pdf = DOCS / "Doc-Grounding-Node-Deck.pdf"
    export_deck_pdf(pptx, deck_pdf)
    build_demo(bench, live, memory)
    copy_up([pdf, pptx, deck_pdf, DEMO / "demo.mp4", DEMO / "demo.gif"])
    print("WROTE", pdf, pptx, deck_pdf)


if __name__ == "__main__":
    main()
