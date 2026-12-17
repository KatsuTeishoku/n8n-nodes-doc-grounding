const fs = require('fs');
const path = require('path');
const core = require('../dist/nodes/DocGrounding/core.js');

const docsDir = path.join(__dirname, '..', 'sample-docs');
const outDir = path.join(__dirname, '..', 'test-evidence');
fs.mkdirSync(outDir, { recursive: true });

const files = fs.readdirSync(docsDir).filter((name) => name.endsWith('.md')).sort();
const chunks = [];
for (const file of files) {
	const text = fs.readFileSync(path.join(docsDir, file), 'utf8');
	const result = core.chunkDocument({ text, source: file, chunkSize: 900, overlap: 150 });
	chunks.push(...result.chunks);
}

const cases = [
	{ id: 'L1', kind: 'lexical', question: 'How many PTO days do full-time employees earn?', source: 'leave-policy.md', needle: '18 PTO' },
	{ id: 'L2', kind: 'lexical', question: 'Page the on-call engineer within how many minutes for a Sev-1?', source: 'incident-runbook.md', needle: '15 minutes' },
	{ id: 'L3', kind: 'lexical', question: 'How many times are failed webhooks retried?', source: 'api-pricing.md', needle: '5 times' },
	{ id: 'L4', kind: 'lexical', question: 'How many approvals does every pull request need?', source: 'onboarding.md', needle: '2 approvals' },
	{ id: 'L5', kind: 'lexical', question: 'Where is the guest Wi-Fi password printed?', source: 'office-wifi.md', needle: 'router label' },
	{ id: 'L6', kind: 'lexical', question: 'What is the meal reimbursement cap in PHP?', source: 'reimbursement.md', needle: '25000' },
	{ id: 'L7', kind: 'lexical', question: 'What time do database backups run?', source: 'backups.md', needle: '02:30' },
	{ id: 'L8', kind: 'lexical', question: 'What are the front desk opening hours?', source: 'office-hours.md', needle: '09:00' },
	{ id: 'P1', kind: 'paraphrase', question: 'How many vacation days do staff receive each year?', source: 'leave-policy.md', needle: '18 PTO' },
	{ id: 'P2', kind: 'paraphrase', question: 'When is the nightly database copy job?', source: 'backups.md', needle: '02:30' },
];

function evaluate(list) {
	let hit = 0;
	let rr = 0;
	const rows = [];
	for (const item of list) {
		const hits = core.retrieve(chunks, item.question, 5);
		const rank = hits.findIndex((hitRow) => hitRow.source === item.source && hitRow.text.includes(item.needle));
		const at1 = rank === 0;
		if (at1) hit += 1;
		if (rank >= 0) rr += 1 / (rank + 1);
		rows.push({
			id: item.id,
			kind: item.kind,
			question: item.question,
			expected_source: item.source,
			rank: rank >= 0 ? rank + 1 : null,
			hit_at_1: at1,
			top_source: hits[0] ? hits[0].source : null,
			top_section: hits[0] ? hits[0].section : null,
		});
	}
	return {
		n: list.length,
		hit_at_1: list.length ? hit / list.length : 0,
		mrr_at_5: list.length ? rr / list.length : 0,
		rows,
	};
}

function timeCall(fn, reps) {
	const samples = [];
	for (let i = 0; i < reps; i++) {
		const started = process.hrtime.bigint();
		fn();
		const elapsed = Number(process.hrtime.bigint() - started) / 1e6;
		samples.push(elapsed);
	}
	samples.sort((a, b) => a - b);
	const sum = samples.reduce((total, value) => total + value, 0);
	const at = (q) => samples[Math.min(samples.length - 1, Math.floor(q * (samples.length - 1)))];
	return {
		n: reps,
		mean_ms: Math.round((sum / samples.length) * 1000) / 1000,
		p50_ms: Math.round(at(0.5) * 1000) / 1000,
		p95_ms: Math.round(at(0.95) * 1000) / 1000,
		min_ms: Math.round(samples[0] * 1000) / 1000,
		max_ms: Math.round(samples[samples.length - 1] * 1000) / 1000,
	};
}

const handbook = files.map((file) => fs.readFileSync(path.join(docsDir, file), 'utf8')).join('\n\n');
const lexical = evaluate(cases.filter((item) => item.kind === 'lexical'));
const paraphrase = evaluate(cases.filter((item) => item.kind === 'paraphrase'));
const all = evaluate(cases);

const report = {
	measured_at: new Date().toISOString(),
	node: process.version,
	platform: process.platform,
	chunk_count: chunks.length,
	document_count: files.length,
	handbook_chars: handbook.length,
	retrieval: { lexical, paraphrase, all },
	latency: {
		chunk: timeCall(() => core.chunkDocument({ text: handbook, source: 'all.md' }), 50),
		retrieve: timeCall(() => core.retrieve(chunks, 'How many PTO days do full-time employees earn?', 4), 100),
		check: timeCall(() => {
			const hits = core.retrieve(chunks, 'How many PTO days do full-time employees earn?', 4);
			core.checkCitations('Regular full-time employees earn 18 PTO days per year [1].', hits);
		}, 100),
	},
};

const outFile = path.join(outDir, 'benchmark-results.json');
fs.writeFileSync(outFile, JSON.stringify(report, null, 2));
const lines = [
	`documents: ${report.document_count}`,
	`chunks: ${report.chunk_count}`,
	`lexical Hit@1: ${lexical.hit_at_1} (${lexical.rows.filter((row) => row.hit_at_1).length}/${lexical.n}) MRR@5 ${lexical.mrr_at_5}`,
	`paraphrase Hit@1: ${paraphrase.hit_at_1} (${paraphrase.rows.filter((row) => row.hit_at_1).length}/${paraphrase.n}) MRR@5 ${paraphrase.mrr_at_5}`,
	`all Hit@1: ${all.hit_at_1} MRR@5 ${all.mrr_at_5}`,
	`chunk mean ${report.latency.chunk.mean_ms} ms (n=${report.latency.chunk.n})`,
	`retrieve mean ${report.latency.retrieve.mean_ms} ms (n=${report.latency.retrieve.n})`,
	`retrieve+check mean ${report.latency.check.mean_ms} ms (n=${report.latency.check.n})`,
];
fs.writeFileSync(path.join(outDir, 'benchmark-summary.txt'), lines.join('\n') + '\n');
console.log(lines.join('\n'));
