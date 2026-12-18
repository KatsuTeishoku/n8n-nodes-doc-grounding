# Changelog

## 1.0.0 — 2026-12-15

First release of the Doc Grounding custom node.

- TypeScript node `CUSTOM.docGrounding` with Chunk, Retrieve, Ground, and Check Citations.
- BM25 retrieval, heading-aware chunking, and citation post-checks. No network calls and no API key.
- Windows PowerShell scripts to build, install into self-hosted n8n 3.5.8, publish the webhook workflow, and verify.
- Command Prompt wrappers `startDocGrounding.cmd` and `stopDocGrounding.cmd`. Start installs the node into the running Project 1 n8n. Stop removes the node and leaves the workflows in the database.
- Install path is `/home/node/.n8n/custom`. Unverified community-package installs stay disabled.
- Measured on this PC: 31/31 unit tests, lexical Hit@1 8/8, live webhook 3/3 HTTP 200.
- README quotes those measured means: chunk 0.129 ms (n=50) and retrieve 0.101 ms (n=100).
- Deck uses the 10 by 5.625 inch Project 1 theme.
