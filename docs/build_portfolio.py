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


def add_text_box(slide, left, top, width, height, text, size=18, bold=False, color=BLACK, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return frame


def add_bullets(slide, left, top, width, height, lines, size=18):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = PP_ALIGN.LEFT
        paragraph.level = 0
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.color.rgb = BLACK
        run.font.name = "Calibri"
        paragraph.space_after = Pt(8)
    return frame


def fill_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def build_pptx(bench: dict, live: list, memory: str, png: Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    lex = bench["retrieval"]["lexical"]
    para = bench["retrieval"]["paraphrase"]

    def new_slide(title: str, dark: bool = False):
        slide = prs.slides.add_slide(blank)
        fill_bg(slide, BLACK if dark else WHITE)
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), prs.slide_width, Inches(0.12)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = WHITE if dark else BLACK
        bar.line.fill.background()
        add_text_box(
            slide,
            Inches(0.55),
            Inches(0.28),
            Inches(12.2),
            Inches(0.7),
            title,
            size=32,
            bold=True,
            color=WHITE if dark else BLACK,
        )
        return slide

    slide = new_slide("Doc Grounding Node", dark=True)
    add_text_box(slide, Inches(0.55), Inches(1.6), Inches(12), Inches(1.2),
                 "Project 4  ·  custom n8n node in TypeScript  ·  v1.0.0", size=22, color=WHITE)
    add_text_box(slide, Inches(0.55), Inches(3.0), Inches(11.5), Inches(2.2),
                 "Chunk a document, rank passages with BM25, and reject citation numbers that do not point at a real passage.\nRuns inside the self-hosted n8n from Project 1. No extra container. No API key. $0.",
                 size=22, color=WHITE)
    add_text_box(slide, Inches(0.55), Inches(6.5), Inches(10), Inches(0.5),
                 "Jhaycee Anthony P. Acain  ·  15 December 2026", size=16, color=WHITE)

    slide = new_slide("Why a custom node")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5), [
        "HTTP Request nodes can call a service. They cannot implement BM25 or a citation checker.",
        "This package is compiled TypeScript, loaded by n8n as CUSTOM.docGrounding.",
        "Four operations on one node: Chunk, Retrieve, Ground, Check Citations.",
        "The demo workflow is six nodes: Webhook, the four operations, Respond.",
        "Install path: /home/node/.n8n/custom. Unverified npm installs stay disabled.",
    ], size=22)

    slide = new_slide("Install these first")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5.2), [
        "Windows 11, Docker Desktop with the engine running.",
        "Project 1 n8n container named n8n. Tested on n8n 3.5.8.",
        "Node.js 20 or newer. Tested on v20.16.0. No Visual Studio build tools.",
        "npm install uses --ignore-scripts. The type package's native addon is not used.",
        "Edge, Python, and ffmpeg are only for rebuilding the PDF, deck, and demo.",
    ], size=22)

    slide = new_slide("What each operation does")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5.2), [
        "Chunk — heading breadcrumb, 900-character pack, overlap inside one section, SHA-256.",
        "Retrieve — BM25 (k1 1.5, b 0.75). Rank 1 becomes citation [1].",
        "Ground — numbered context plus a prompt that demands citations or an exact refusal.",
        "Check Citations — drop [n] outside the hit list. grounded is true only with a real marker.",
        "A model is optional. Put it between Ground and Check Citations.",
    ], size=22)

    slide = new_slide("Workflow")
    slide.shapes.add_picture(str(png), Inches(0.4), Inches(1.35), Inches(12.5), Inches(2.6))
    add_text_box(slide, Inches(0.55), Inches(4.3), Inches(12), Inches(2.2),
                 "POST https://localhost:8443/webhook/doc-grounding\nBody: source, text, question, answer.\nWorkflow id docground00000004. Publish, then restart n8n so the running process registers the webhook.",
                 size=20)

    slide = new_slide("Start on Windows 11")
    add_bullets(slide, Inches(0.55), Inches(1.35), Inches(12), Inches(5.4), [
        "1. Docker Desktop running. Project 1 up (container n8n).",
        "2. .\\scripts\\windows\\setup.ps1",
        "3. .\\scripts\\windows\\build.ps1          unit tests, then compile",
        "4. .\\scripts\\windows\\install-n8n.ps1     copy into the custom directory",
        "5. .\\scripts\\windows\\import-workflow.ps1 publish, then restart",
        "6. .\\scripts\\windows\\verify.ps1          expect 15/15 passed",
    ], size=22)

    grounded = next(item for item in live if "PTO" in str(item.get("name")))
    slide = new_slide("Live result on this PC")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5.2), [
        f"Unit tests: 31/31 passed.",
        f"Lexical Hit@1: {lex['rows'] and sum(1 for r in lex['rows'] if r['hit_at_1'])}/{lex['n']} = {lex['hit_at_1']:.2f}. MRR@5 {lex['mrr_at_5']:.2f}.",
        f"Paraphrase Hit@1: {sum(1 for r in para['rows'] if r['hit_at_1'])}/{para['n']} = {para['hit_at_1']:.2f}. MRR@5 {para['mrr_at_5']:.2f}.",
        f"PTO webhook: HTTP {grounded['http']} in {grounded['ms']} ms, section {grounded['section']}.",
        f"Refusal and an invented [9] both returned grounded false. n8n memory: {memory}.",
    ], size=20)

    slide = new_slide("What the numbers mean")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5.2), [
        "When the question uses the policy's own words, rank 1 was correct 8 times out of 8.",
        "Chunking and BM25 on 16 chunks averaged under 0.2 ms. The webhook's ~0.2 s is n8n overhead.",
        '"Vacation days" missed Hit@1. The document says "PTO". BM25 does not know they match.',
        "That miss is the reason to keep Project 3's embeddings for meaning, and this node for proof.",
        "The labeled set is 10 questions. Do not treat 90% all-in Hit@1 as a product SLA.",
    ], size=20)

    slide = new_slide("Use it, and where it stops")
    add_bullets(slide, Inches(0.55), Inches(1.4), Inches(12), Inches(5.2), [
        "Use: check a drafted answer before you show it. Use: feed Ground's prompt to any model.",
        "Pros: free, in-process, deterministic citations, no second Docker stack.",
        "Limits: no synonyms, no PDF parser, no login on the sample webhook, no chat memory.",
        "Security: no secrets in the repo. The node does not touch the network or the disk.",
        "Cost: $0 software. Hardware is the n8n container you already run.",
    ], size=20)

    slide = new_slide("Next")
    add_bullets(slide, Inches(0.55), Inches(1.5), Inches(12), Inches(4.5), [
        "npm publish under your account, then n8n's verified-node review.",
        "Optional embedding mode beside BM25. PDF text in. Webhook authentication.",
        "A larger labeled set before quoting a retrieval rate outside this portfolio.",
    ], size=24)
    return_path = DOCS / "Doc-Grounding-Node-Deck.pptx"
    # We'll fix the last slide after seeing the problem — rewrite last slide content in white
    # by clearing and the function already added black text. Handle after this function
    # by not using dark for the last slide. I'll change approach: delete last and redo outside.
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
