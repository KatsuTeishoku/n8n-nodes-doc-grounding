const assert = require('node:assert/strict');
const test = require('node:test');
const { DocGrounding } = require('../dist/nodes/DocGrounding/DocGrounding.node.js');
const core = require('../dist/nodes/DocGrounding/core.js');

const HANDBOOK = [
	'# Leave Policy',
	'',
	'## Paid Time Off',
	'',
	'Regular full-time employees earn 18 PTO days per year.',
	'',
	'## Sick Leave',
	'',
	'Employees receive 10 sick days per year.',
].join('\n');

test('node description exposes four operations', () => {
	const node = new DocGrounding();
	assert.equal(node.description.name, 'docGrounding');
	assert.equal(node.description.usableAsTool, true);
	const operation = node.description.properties.find((property) => property.name === 'operation');
	assert.deepEqual(
		operation.options.map((option) => option.value),
		['chunk', 'retrieve', 'ground', 'checkCitations'],
	);
});

test('empty text yields zero chunks and a stable hash', () => {
	const result = core.chunkDocument({ text: '   \n\t  ', source: 'empty.md' });
	assert.equal(result.chunk_count, 0);
	assert.deepEqual(result.chunks, []);
	assert.equal(result.content_sha256, core.sha256(core.normalizeText('   \n\t  ')));
	assert.equal(result.source, 'empty.md');
});

test('headings become a breadcrumb section', () => {
	const result = core.chunkDocument({ text: HANDBOOK, source: 'handbook.md' });
	const pto = result.chunks.find((chunk) => chunk.text.includes('18 PTO'));
	assert.ok(pto);
	assert.equal(pto.section, 'Leave Policy > Paid Time Off');
	assert.equal(pto.source, 'handbook.md');
	assert.equal(pto.sha256, core.sha256(pto.text));
	const sick = result.chunks.find((chunk) => chunk.text.includes('10 sick'));
	assert.equal(sick.section, 'Leave Policy > Sick Leave');
	assert.equal(sick.text.includes('18 PTO'), false);
});

test('CRLF and a leading BOM normalize to the same hash', () => {
	const lf = core.chunkDocument({ text: '# Title\n\nAlpha body.' });
	const crlf = core.chunkDocument({ text: '\uFEFF# Title\r\n\r\nAlpha body.' });
	assert.equal(lf.content_sha256, crlf.content_sha256);
	assert.equal(lf.chunks[0].text, crlf.chunks[0].text);
});

test('chunk size and overlap are validated', () => {
	assert.throws(() => core.chunkDocument({ text: 'hello', chunkSize: 10, overlap: 0 }), /chunkSize/);
	assert.throws(() => core.chunkDocument({ text: 'hello', chunkSize: 100, overlap: 100 }), /overlap/);
	assert.throws(() => core.chunkDocument({ text: 'hello', chunkSize: 100.5, overlap: 0 }), /chunkSize/);
});

test('text over the character cap is rejected', () => {
	const text = 'a'.repeat(core.LIMITS.maxTextChars + 1);
	assert.throws(() => core.chunkDocument({ text }), /longer than/);
});

test('a long paragraph is split and the next piece starts with the overlap', () => {
	const text = 'abcdefghijklmnopqrstuvwxyz0123456789'.repeat(8);
	const result = core.chunkDocument({ text, chunkSize: 80, overlap: 20 });
	assert.ok(result.chunk_count >= 2);
	const tail = result.chunks[0].text.slice(-20);
	assert.ok(result.chunks[1].text.startsWith(tail));
	for (const chunk of result.chunks) {
		assert.ok(chunk.chars <= 80 + 20);
	}
});

test('paragraph packing keeps a short section in one chunk', () => {
	const result = core.chunkDocument({ text: HANDBOOK, chunkSize: 900, overlap: 150 });
	assert.equal(result.chunk_count, 2);
});

test('overlap is copied onto the following chunk when paragraphs are packed separately', () => {
	const text = ['# Notes', '', 'A'.repeat(70), '', 'B'.repeat(70)].join('\n');
	const result = core.chunkDocument({ text, chunkSize: 80, overlap: 15 });
	assert.ok(result.chunk_count >= 2);
	const tail = result.chunks[0].text.slice(-15);
	assert.ok(result.chunks[1].text.includes(tail));
});

test('plain text with no headings uses the Document section', () => {
	const result = core.chunkDocument({ text: 'Just one paragraph about routers.' });
	assert.equal(result.chunks[0].section, 'Document');
});

test('tokenize drops stopwords and keeps numbers', () => {
	assert.deepEqual(core.tokenize('How many PTO days are 18?'), ['pto', 'days', '18']);
	assert.deepEqual(core.tokenize('a an the'), []);
});

test('retrieve returns no hits for an empty query or empty corpus', () => {
	const chunks = core.chunkDocument({ text: HANDBOOK }).chunks;
	assert.deepEqual(core.retrieve(chunks, 'the a an'), []);
	assert.deepEqual(core.retrieve([], 'pto days'), []);
});

test('BM25 ranks the repeated term above a single mention', () => {
	const chunks = [
		{ chunk_index: 0, section: 'A', source: 'a.md', text: 'alpha alpha alpha beta', chars: 1, sha256: 'x' },
		{ chunk_index: 1, section: 'B', source: 'b.md', text: 'alpha gamma', chars: 1, sha256: 'y' },
	];
	const hits = core.retrieve(chunks, 'alpha', 2);
	assert.equal(hits[0].chunk_index, 0);
	assert.equal(hits[0].rank, 1);
	assert.equal(hits[0].bm25_norm, 1);
	assert.ok(hits[0].bm25 > hits[1].bm25);
	assert.ok(hits[1].bm25 > 0);
});

test('a chunk with none of the query terms is omitted', () => {
	const chunks = [
		{ chunk_index: 0, section: 'A', source: 'a.md', text: 'router label password', chars: 1, sha256: 'x' },
		{ chunk_index: 1, section: 'B', source: 'b.md', text: 'pto days policy', chars: 1, sha256: 'y' },
	];
	const hits = core.retrieve(chunks, 'router', 4);
	assert.equal(hits.length, 1);
	assert.equal(hits[0].source, 'a.md');
});

test('tied BM25 scores keep the earlier chunk first', () => {
	const chunks = [
		{ chunk_index: 0, section: 'A', source: 'a.md', text: 'backup window', chars: 1, sha256: 'x' },
		{ chunk_index: 1, section: 'B', source: 'b.md', text: 'backup window', chars: 1, sha256: 'y' },
	];
	const hits = core.retrieve(chunks, 'backup window', 2);
	assert.deepEqual(hits.map((hit) => hit.chunk_index), [0, 1]);
});

test('topK and query length are validated', () => {
	const chunks = core.chunkDocument({ text: HANDBOOK }).chunks;
	assert.throws(() => core.retrieve(chunks, 'pto', 0), /topK/);
	assert.throws(() => core.retrieve(chunks, 'pto', 21), /topK/);
	assert.throws(() => core.retrieve(chunks, 'x'.repeat(core.LIMITS.maxQueryChars + 1), 1), /query/);
});

test('PTO question hits the leave section first', () => {
	const chunks = core.chunkDocument({ text: HANDBOOK, source: 'handbook.md' }).chunks;
	const hits = core.retrieve(chunks, 'How many PTO days do employees get?', 2);
	assert.equal(hits[0].section, 'Leave Policy > Paid Time Off');
	assert.match(hits[0].text, /18 PTO/);
	assert.ok(hits[0].snippet.length <= 180);
});

test('ground numbers passages and includes the refusal sentence', () => {
	const chunks = core.chunkDocument({ text: HANDBOOK, source: 'handbook.md' }).chunks;
	const hits = core.retrieve(chunks, 'PTO days', 1);
	const grounded = core.ground('How many PTO days?', hits);
	assert.match(grounded.context, /^\[1\] handbook.md — Leave Policy > Paid Time Off/);
	assert.match(grounded.prompt, /How many PTO days\?/);
	assert.ok(grounded.prompt.includes(core.REFUSAL));
	assert.equal(grounded.citation_count, 1);
});

test('ground with no hits still returns a prompt', () => {
	const grounded = core.ground('Anything?', []);
	assert.match(grounded.context, /^$/);
	assert.match(grounded.prompt, /\(none\)/);
	assert.equal(grounded.citation_count, 0);
});

test('a valid citation is kept and marked grounded', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'PTO', source: 'handbook.md', text: '18 PTO days', snippet: '18 PTO days', bm25: 1.2, bm25_norm: 1 }];
	const result = core.checkCitations('Employees earn 18 PTO days per year [1].', hits);
	assert.equal(result.grounded, true);
	assert.equal(result.valid_count, 1);
	assert.equal(result.invalid_removed, 0);
	assert.equal(result.citations[0].index, 1);
	assert.equal(result.citations[0].section, 'PTO');
	assert.equal(result.citations[0].score, 1.2);
});

test('an out-of-range marker is removed and the answer is not grounded', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'PTO', source: 'a.md', text: '18 days', snippet: '18 days', bm25: 1, bm25_norm: 1 }];
	const result = core.checkCitations('They get 18 days [9].', hits);
	assert.equal(result.cleaned_answer, 'They get 18 days.');
	assert.equal(result.invalid_removed, 1);
	assert.equal(result.grounded, false);
	assert.equal(result.citations.length, 0);
});

test('a mixed marker keeps only the valid index', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'PTO', source: 'a.md', text: '18 days', snippet: '18 days', bm25: 1, bm25_norm: 1 }];
	const result = core.checkCitations('See [1, 9] for the cap.', hits);
	assert.equal(result.cleaned_answer, 'See [1] for the cap.');
	assert.equal(result.invalid_removed, 1);
	assert.equal(result.grounded, true);
});

test('the exact refusal sentence is not grounded', () => {
	const result = core.checkCitations(core.REFUSAL, []);
	assert.equal(result.refusal, true);
	assert.equal(result.grounded, false);
});

test('a trailing refusal is stripped when a real citation remains', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'PTO', source: 'a.md', text: '18 days', snippet: '18 days', bm25: 1, bm25_norm: 1 }];
	const result = core.checkCitations(`Employees earn 18 days [1]. ${core.REFUSAL}`, hits);
	assert.equal(result.cleaned_answer, 'Employees earn 18 days [1].');
	assert.equal(result.grounded, true);
	assert.equal(result.refusal, false);
});

test('duplicate markers count as one citation', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'PTO', source: 'a.md', text: '18 days', snippet: '18 days', bm25: 1, bm25_norm: 1 }];
	const result = core.checkCitations('Eighteen [1]. Again [1].', hits);
	assert.equal(result.valid_count, 1);
	assert.equal(result.citations.length, 1);
});

test('answer length is capped', () => {
	assert.throws(() => core.checkCitations('a'.repeat(core.LIMITS.maxAnswerChars + 1), []), /answer/);
});

test('asChunks and asHits reject malformed input', () => {
	assert.throws(() => core.asChunks(null), /chunks array/);
	assert.throws(() => core.asChunks([{ section: 'x' }]), /missing text/);
	assert.throws(() => core.asHits('nope'), /hits array/);
	const chunks = core.asChunks([{ text: 'hello world', source: 'n.md' }]);
	assert.equal(chunks[0].chunk_index, 0);
	assert.equal(chunks[0].section, 'Document');
});

test('sha256 is 64 hex characters and changes with the text', () => {
	const left = core.sha256('alpha');
	const right = core.sha256('beta');
	assert.match(left, /^[a-f0-9]{64}$/);
	assert.notEqual(left, right);
});

test('chunk indexes are contiguous from zero', () => {
	const text = Array.from({ length: 6 }, (_, i) => `# S${i}\n\n${'word '.repeat(30)}`).join('\n\n');
	const result = core.chunkDocument({ text, chunkSize: 80, overlap: 10 });
	result.chunks.forEach((chunk, index) => assert.equal(chunk.chunk_index, index));
});

test('retrieve topK limits the hit list', () => {
	const chunks = [0, 1, 2, 3].map((index) => ({
		chunk_index: index,
		section: `S${index}`,
		source: 's.md',
		text: `policy term ${index}`,
		chars: 1,
		sha256: String(index),
	}));
	const hits = core.retrieve(chunks, 'policy term', 2);
	assert.equal(hits.length, 2);
	assert.deepEqual(hits.map((hit) => hit.rank), [1, 2]);
});

test('citation regex does not treat a long digit run as many markers', () => {
	const hits = [{ rank: 1, chunk_index: 0, section: 'S', source: 's.md', text: 'body', snippet: 'body', bm25: 1, bm25_norm: 1 }];
	const result = core.checkCitations('Value [12345] is not a citation, but [1] is.', hits);
	assert.equal(result.valid_count, 1);
	assert.match(result.cleaned_answer, /\[12345\]/);
	assert.match(result.cleaned_answer, /\[1\]/);
});
