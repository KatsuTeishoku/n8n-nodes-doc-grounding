#!/bin/sh
# Copies the staged package into n8n's custom-node directory.
# BusyBox sh. No bash features.
set -eu
DEST=/home/node/.n8n/custom/n8n-nodes-doc-grounding
STAGE=${1:-/tmp/doc-grounding-stage}
rm -rf "$DEST"
mkdir -p "$DEST/node_modules"
cp -R "$STAGE"/. "$DEST"/
ln -sfn /usr/local/lib/node_modules/n8n/node_modules/n8n-workflow "$DEST/node_modules/n8n-workflow"
chmod -R a+rX "$DEST"
chown -R node:node "$DEST" 2>/dev/null || true
test -f "$DEST/dist/nodes/DocGrounding/DocGrounding.node.js"
echo INSTALL_SCRIPT_OK
