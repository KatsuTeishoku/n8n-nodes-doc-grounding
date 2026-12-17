# Security and secrets checklist

Status for v1.0.0, reviewed against the source and the live install on n8n 3.5.8.

| # | Check | Result |
|---|---|---|
| 1 | No API keys, passwords, or `.env` files in the repo | PASS |
| 2 | The node does not read the filesystem or open a network connection | PASS |
| 3 | User text is data. It is never passed to `eval` or a shell | PASS |
| 4 | Text, query, answer, chunk count, and chunk length are capped | PASS |
| 5 | Citation matcher is bounded (`\d{1,4}`, at most 13 numbers) | PASS |
| 6 | Install does not set `N8N_UNVERIFIED_PACKAGES_ENABLED` | PASS |
| 7 | Package `files` ships `dist` only, not `node_modules` | PASS |
| 8 | Workflow stores no credentials | PASS |
| 9 | Dev dependency tree (`n8n-workflow`) reports npm audit findings | WARN |
| 10 | Production webhook has no authentication of its own | WARN |

WARN 9: `npm audit` reports 3 high findings inside the **dev** dependency `n8n-workflow` (pulled in so TypeScript can typecheck). Those packages are not copied into the n8n container and are not published in the tarball. The node is compiled JavaScript plus one SVG.

WARN 10: `POST https://localhost:8443/webhook/doc-grounding` is reachable by anyone who can open that port. On this PC it is localhost. Before exposing Caddy beyond the machine, put an authentication layer in front of the webhook (n8n webhook authentication, or a reverse-proxy rule). The node itself does not add a secret.

The custom directory `/home/node/.n8n/custom` is trusted code, the same trust level as an administrator who can change the n8n container. Do not copy unreviewed packages into that folder.
