# Troubleshooting and FAQ

## Windows 11

| Symptom | Fix |
|---|---|
| `SETUP: FAILED` and Docker engine is not reachable | Start Docker Desktop and wait until it says Engine running. |
| `container 'n8n' is not running` | Start Project 1 (`startN8Nserver.cmd` in the self-hosted folder). |
| `npm ci` fails with `EBUSY` or `unlink` | Windows Defender has a file in `node_modules` open. Close other tools and run `.\scripts\windows\build.ps1` again. If `node_modules\typescript` is already there, the script skips `npm ci`. |
| `install inside the container failed` | Read the lines above the error. A missing `dist/` means the build did not run. Run `.\scripts\windows\build.ps1` first. |
| `rm: can't remove '/tmp/...' Permission denied` | This container drops all Linux capabilities, and `/tmp` is sticky. The installer uses a new `/tmp/dgstage-<time>` directory and does not need to delete the old one. |
| Webhook returns 404 `not registered` | The workflow was imported but not published, or n8n was not restarted after publish. Run `.\scripts\windows\import-workflow.ps1` and wait until n8n is healthy. |
| Execution fails with `Unrecognized node type: CUSTOM.docGrounding` | The file is not in `/home/node/.n8n/custom`, or n8n was not restarted after the copy. Run `.\scripts\windows\install-n8n.ps1`. |
| `sh: set: not found` or `^M` in a shell script | The installer strips CR before running the shell script. If you run the `.sh` file yourself inside the container, convert it to LF first. |
| First `n8n import:workflow` is slow | The CLI boots a second n8n process and waits for the Postgres migration lock. One to two minutes is normal. |

## FAQ

**Does this replace Project 3?** No. Project 3 is a vector database and a local LLM. This node is the deterministic piece you can drop on an n8n canvas: chunk, rank with BM25, and check citation markers. You can put an AI node between Ground and Check Citations.

**Why is the node type `CUSTOM.docGrounding` and not the package name?** n8n's custom-directory loader registers every node under the package name `CUSTOM`.

**Do I have to publish the package on npm?** No. `npm pack` builds a tarball when you want one. This project installs the built files into the self-hosted n8n directly. A public npm listing needs your npm account and, on n8n 3.5, `N8N_UNVERIFIED_PACKAGES_ENABLED=true` until n8n verifies the package. This install path does not turn that setting on.

**Why did "vacation days" miss?** BM25 matches words, not synonyms. The sample policy says "PTO", not "vacation". The lexical questions scored Hit@1 of 8/8. The paraphrase "vacation days" ranked the right passage second.

**Can it read a PDF?** Not inside the node. Extract text first (Project 3's upload path, or any PDF-to-text step) and pass the text to Chunk.

**What does uninstall remove?** `.\scripts\windows\uninstall-n8n.ps1` deletes the custom node files and restarts n8n. The workflow stays in the n8n database and will fail until you install the node again.
