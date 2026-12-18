# Doc Grounding — custom n8n node (Project 4) — v1.0.0

A **free, custom n8n node written in TypeScript**. It chunks Markdown or plain text, ranks passages with BM25, builds a numbered prompt, and checks `[n]` citation markers. It runs inside the self-hosted n8n from Project 1. There is no extra database, no API key, and no monthly fee.

The node type on the canvas is `CUSTOM.docGrounding`. The demo workflow is Webhook → Chunk → Retrieve → Ground → Check Citations → Respond.

![Workflow](docs/diagrams/workflow.svg)

Formal report: [`docs/Doc-Grounding-Node-Documentation.pdf`](docs/Doc-Grounding-Node-Documentation.pdf). Deck: [`docs/Doc-Grounding-Node-Deck.pptx`](docs/Doc-Grounding-Node-Deck.pptx) and [`docs/Doc-Grounding-Node-Deck.pdf`](docs/Doc-Grounding-Node-Deck.pdf).

## What you install first

| Tool | Why | Notes |
|---|---|---|
| Windows 11 64-bit | The scripts are PowerShell | Tested on this PC with PowerShell 5.1 |
| Docker Desktop, engine running | Hosts n8n | Already required by Project 1 |
| Project 1 self-hosted n8n | The editor that loads this node | Container name `n8n`, image `n8nio/n8n`, tested **3.5.8** |
| Node.js 20 LTS or newer | Compiles the TypeScript | Tested **v20.16.0** with npm 10.8.1 |
| Git for Windows | Optional, to clone | |

No Visual Studio build tools. `npm install` is run with `--ignore-scripts` because the type package `n8n-workflow` optionally compiles `isolated-vm`, and this node never calls that addon.

Python 3.11, Pillow, and python-pptx are only needed to rebuild the PDF, the deck, and the demo. Microsoft Edge is used to print the PDF. ffmpeg is used for the GIF and MP4.

## Windows 11 quick start

Project 1 must already be running (`docker ps` shows `n8n`). From Command Prompt in this folder, `startDocGrounding.cmd` builds the node if needed and installs it. `stopDocGrounding.cmd` removes the node. Workflows stay in the database. The same steps in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\windows\setup.ps1
.\scripts\windows\build.ps1
.\scripts\windows\install-n8n.ps1
.\scripts\windows\import-workflow.ps1
.\scripts\windows\verify.ps1
```

`verify.ps1` repeats the build, install, and publish, then calls the webhook three times. Expect `RESULT: 15/15 passed`.

Try it yourself:

```powershell
curl.exe -k -X POST https://localhost:8443/webhook/doc-grounding -H "Content-Type: application/json" --data-binary "@sample-docs\webhook-pto.json"
```

Or open https://localhost:8443, accept the local certificate, and search the node panel for **Doc Grounding** under Custom.

`.\scripts\windows\uninstall-n8n.ps1` removes the node files and restarts n8n. The workflow row stays in the database.

## How it works

n8n scans `/home/node/.n8n/custom` at startup and loads every `*.node.js` file. The installer copies the compiled node there and restarts the container. That is separate from the community-nodes npm installer, so `N8N_UNVERIFIED_PACKAGES_ENABLED` stays at its default (`false`).

```
Browser / curl --HTTPS 8443--> Caddy --> n8n
                                         |
                                         +--> CUSTOM.docGrounding (in-process)
                                                chunk -> BM25 -> prompt -> citation check
```

| Operation | Reads | Writes |
|---|---|---|
| Chunk | `text`, `source` | `chunks[]` with section breadcrumb and SHA-256 |
| Retrieve | `chunks`, `question` | `hits[]`, rank 1 is citation `[1]` |
| Ground | `hits`, `question` | `context` and a prompt that requires citations |
| Check Citations | `hits`, `answer` | `cleaned_answer`, `citations`, `grounded` |

Overlap is copied only inside the same section, so a short "Sick Leave" chunk does not absorb the "PTO" paragraph. Empty text returns zero chunks. Out-of-range markers such as `[9]` are removed. The exact sentence `I don't have that in the provided documents.` is a refusal, not a grounded answer.

## Measured on this PC

Numbers are written by `scripts/benchmark.js` and `verify.ps1` into `test-evidence/`. Re-run those commands to replace them. Summary from the v1.0.0 run:

| Measure | Result |
|---|---|
| Unit tests | 31/31 |
| Lexical Hit@1 (8 questions) | 8/8 = 1.00 |
| Paraphrase Hit@1 (2 questions) | 1/2 = 0.50 |
| Chunk / retrieve mean latency | 0.129 ms (n=50) / 0.101 ms (n=100) |
| Live webhook, grounded PTO answer | HTTP 200, section `Leave Policy > Paid Time Off` |
| Software cost | $0 |

The paraphrase miss is the finding: the question said "vacation" and the policy says "PTO". BM25 does not bridge synonyms. That is why Project 3's embeddings still matter when you need meaning rather than words.

## Practical use

- A form posts a policy and a drafted answer. The workflow returns whether every `[n]` points at a real passage.
- Put any chat model between Ground and Check Citations. Ground builds the prompt. Check Citations refuses markers the model invented.
- The node can be used as an n8n AI tool (`usableAsTool: true`) from an AI Agent node on the same canvas.

## Limits

BM25 is lexical. There is no PDF parser, no conversation memory, and no per-user permissions. The production webhook on this stack has no login of its own. See [SECURITY.md](SECURITY.md) and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Layout

```
nodes/DocGrounding/     TypeScript node and BM25 core
test/core.test.js       31 unit tests
sample-docs/            8 short policies used by the benchmark
workflows/              n8n workflow JSON
scripts/windows/        setup, build, install, import, verify, uninstall
docs/                   PDF, deck, diagram, troubleshooting
demo/                   GIF and MP4
test-evidence/          benchmark and live webhook results
```

## License

[MIT](LICENSE) © 2026 Jhaycee Anthony P. Acain.
