const fs = require('fs');
const path = require('path');

const srcDir = path.join(__dirname, '..', 'nodes', 'DocGrounding');
const destDir = path.join(__dirname, '..', 'dist', 'nodes', 'DocGrounding');
fs.mkdirSync(destDir, { recursive: true });
for (const name of ['docGrounding.svg', 'DocGrounding.node.json']) {
	fs.copyFileSync(path.join(srcDir, name), path.join(destDir, name));
}
