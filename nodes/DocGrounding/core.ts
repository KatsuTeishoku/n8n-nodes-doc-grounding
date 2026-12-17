import { createHash } from 'crypto';

export const NODE_VERSION = '1.0.0';

export const REFUSAL = "I don't have that in the provided documents.";

export const LIMITS = {
	maxTextChars: 500_000,
	maxChunks: 2_000,
	maxChunkChars: 20_000,
	minChunkSize: 80,
	maxChunkSize: 8_000,
	maxQueryChars: 2_000,
	maxAnswerChars: 20_000,
	maxTopK: 20,
	defaultChunkSize: 900,
	defaultOverlap: 150,
	defaultTopK: 4,
	k1: 1.5,
	b: 0.75,
} as const;

const STOPWORDS = new Set([
	'a', 'an', 'the', 'of', 'to', 'and', 'or', 'in', 'on', 'for', 'is', 'are',
	'was', 'were', 'be', 'by', 'with', 'from', 'at', 'as', 'that', 'this', 'it',
	'its', 'do', 'does', 'did', 'how', 'what', 'when', 'where', 'who', 'which',
	'many', 'much',
]);

export class DocGroundingError extends Error {
	constructor(message: string) {
		super(message);
		this.name = 'DocGroundingError';
	}
}

export interface Chunk {
	chunk_index: number;
	section: string;
	source: string;
	text: string;
	chars: number;
	sha256: string;
}

export interface ChunkResult {
	source: string;
	content_sha256: string;
	normalized_chars: number;
	chunk_size: number;
	overlap: number;
	chunk_count: number;
	chunks: Chunk[];
}

export interface Hit {
	rank: number;
	chunk_index: number;
	section: string;
	source: string;
	text: string;
	snippet: string;
	bm25: number;
	bm25_norm: number;
}

export interface GroundResult {
	question: string;
	context: string;
	prompt: string;
	citation_count: number;
}

export interface Citation {
	index: number;
	chunk_index: number;
	section: string;
	source: string;
	snippet: string;
	score: number | null;
}

export interface CheckResult {
	cleaned_answer: string;
	citations: Citation[];
	valid_count: number;
	invalid_removed: number;
	refusal: boolean;
	grounded: boolean;
}

export function sha256(text: string): string {
	return createHash('sha256').update(text, 'utf8').digest('hex');
}

export function normalizeText(text: string): string {
	return text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
}

export function tokenize(text: string): string[] {
	const raw = text.toLowerCase().split(/[^a-z0-9]+/);
	const out: string[] = [];
	for (const token of raw) {
		if (!token) continue;
		if (STOPWORDS.has(token)) continue;
		if (token.length < 2 && !/^\d+$/.test(token)) continue;
		out.push(token);
	}
	return out;
}

function snippetOf(text: string, max = 180): string {
	const flat = text.replace(/\s+/g, ' ').trim();
	if (flat.length <= max) return flat;
	return `${flat.slice(0, max - 1)}…`;
}

function round6(n: number): number {
	return Math.round(n * 1e6) / 1e6;
}

function assertChunkOptions(chunkSize: number, overlap: number): void {
	if (!Number.isInteger(chunkSize) || chunkSize < LIMITS.minChunkSize || chunkSize > LIMITS.maxChunkSize) {
		throw new DocGroundingError(
			`chunkSize must be an integer from ${LIMITS.minChunkSize} to ${LIMITS.maxChunkSize}`,
		);
	}
	if (!Number.isInteger(overlap) || overlap < 0 || overlap >= chunkSize) {
		throw new DocGroundingError('overlap must be an integer greater than or equal to 0 and smaller than chunkSize');
	}
}

interface Section {
	section: string;
	paragraphs: string[];
}

function splitSections(text: string): Section[] {
	const lines = text.split('\n');
	const stack: Array<{ level: number; title: string }> = [];
	const sections: Array<{ section: string; body: string[] }> = [];
	let current = { section: 'Document', body: [] as string[] };

	const flush = (): void => {
		const body = current.body.join('\n').trim();
		if (body) sections.push({ section: current.section, body: [body] });
		current = { section: current.section, body: [] };
	};

	for (const line of lines) {
		const heading = /^(#{1,6})\s+(\S.*)$/.exec(line);
		if (!heading) {
			current.body.push(line);
			continue;
		}
		flush();
		const level = heading[1].length;
		const title = heading[2].trim();
		while (stack.length > 0 && stack[stack.length - 1].level >= level) stack.pop();
		stack.push({ level, title });
		current = { section: stack.map((item) => item.title).join(' > '), body: [] };
	}
	flush();

	if (sections.length === 0 && text.trim()) {
		return [{ section: 'Document', paragraphs: [text.trim()] }];
	}

	return sections.map((section) => ({
		section: section.section,
		paragraphs: section.body
			.join('\n')
			.split(/\n{2,}/)
			.map((paragraph) => paragraph.trim())
			.filter((paragraph) => paragraph.length > 0),
	}));
}

function splitLong(text: string, chunkSize: number, overlap: number): string[] {
	const step = chunkSize - overlap;
	const parts: string[] = [];
	for (let i = 0; i < text.length; i += step) {
		parts.push(text.slice(i, i + chunkSize));
		if (i + chunkSize >= text.length) break;
	}
	return parts;
}

export function chunkDocument(input: {
	text: string;
	source?: string;
	chunkSize?: number;
	overlap?: number;
}): ChunkResult {
	const source = (input.source ?? '').trim();
	const chunkSize = input.chunkSize ?? LIMITS.defaultChunkSize;
	const overlap = input.overlap ?? LIMITS.defaultOverlap;
	assertChunkOptions(chunkSize, overlap);

	const normalized = normalizeText(input.text ?? '');
	if (normalized.length > LIMITS.maxTextChars) {
		throw new DocGroundingError(`text is longer than ${LIMITS.maxTextChars} characters`);
	}

	const pieces: Array<{ section: string; text: string }> = [];
	if (normalized.trim()) {
		for (const section of splitSections(normalized)) {
			let buffer = '';
			const flush = (): void => {
				const trimmed = buffer.trim();
				if (trimmed) pieces.push({ section: section.section, text: trimmed });
				buffer = '';
			};
			for (const paragraph of section.paragraphs) {
				if (paragraph.length > chunkSize) {
					flush();
					for (const part of splitLong(paragraph, chunkSize, overlap)) {
						pieces.push({ section: section.section, text: part });
					}
					continue;
				}
				const next = buffer ? `${buffer}\n\n${paragraph}` : paragraph;
				if (next.length <= chunkSize) buffer = next;
				else {
					flush();
					buffer = paragraph;
				}
			}
			flush();
		}
	}

	if (overlap > 0) {
		for (let i = 1; i < pieces.length; i++) {
			if (pieces[i].section !== pieces[i - 1].section) continue;
			const tail = pieces[i - 1].text.slice(-overlap);
			if (!tail || pieces[i].text.startsWith(tail)) continue;
			const merged = `${tail}\n${pieces[i].text}`;
			pieces[i].text = merged.length > chunkSize + overlap ? merged.slice(0, chunkSize + overlap) : merged;
		}
	}

	if (pieces.length > LIMITS.maxChunks) {
		throw new DocGroundingError(`document produced more than ${LIMITS.maxChunks} chunks`);
	}

	const chunks: Chunk[] = pieces.map((piece, index) => ({
		chunk_index: index,
		section: piece.section,
		source,
		text: piece.text,
		chars: piece.text.length,
		sha256: sha256(piece.text),
	}));

	return {
		source,
		content_sha256: sha256(normalized),
		normalized_chars: normalized.length,
		chunk_size: chunkSize,
		overlap,
		chunk_count: chunks.length,
		chunks,
	};
}

function termFreq(tokens: string[]): Map<string, number> {
	const freq = new Map<string, number>();
	for (const token of tokens) freq.set(token, (freq.get(token) ?? 0) + 1);
	return freq;
}

export function retrieve(chunks: Chunk[], query: string, topK: number = LIMITS.defaultTopK): Hit[] {
	if (!Number.isInteger(topK) || topK < 1 || topK > LIMITS.maxTopK) {
		throw new DocGroundingError(`topK must be an integer from 1 to ${LIMITS.maxTopK}`);
	}
	if (query.length > LIMITS.maxQueryChars) {
		throw new DocGroundingError(`query is longer than ${LIMITS.maxQueryChars} characters`);
	}
	if (chunks.length > LIMITS.maxChunks) {
		throw new DocGroundingError(`chunks exceed the limit of ${LIMITS.maxChunks}`);
	}

	const docs = chunks.map((chunk, index) => {
		if (!chunk || typeof chunk.text !== 'string') {
			throw new DocGroundingError(`chunk ${index} is missing text`);
		}
		if (chunk.text.length > LIMITS.maxChunkChars) {
			throw new DocGroundingError(`chunk ${index} is longer than ${LIMITS.maxChunkChars} characters`);
		}
		const tokens = tokenize(chunk.text);
		return { chunk, tokens, freq: termFreq(tokens) };
	});

	const queryTokens = [...new Set(tokenize(query))];
	if (queryTokens.length === 0 || docs.length === 0) return [];

	const docFreq = new Map<string, number>();
	for (const doc of docs) {
		for (const token of new Set(doc.tokens)) {
			docFreq.set(token, (docFreq.get(token) ?? 0) + 1);
		}
	}

	const avgdl = docs.reduce((sum, doc) => sum + doc.tokens.length, 0) / docs.length;
	const nDocs = docs.length;
	const k1 = LIMITS.k1;
	const b = LIMITS.b;

	const scored = docs.map((doc) => {
		let score = 0;
		const dl = doc.tokens.length;
		for (const token of queryTokens) {
			const freq = doc.freq.get(token) ?? 0;
			if (freq === 0) continue;
			const nQi = docFreq.get(token) ?? 0;
			const idf = Math.log(1 + (nDocs - nQi + 0.5) / (nQi + 0.5));
			const denom = freq + k1 * (1 - b + b * (dl / (avgdl || 1)));
			score += idf * ((freq * (k1 + 1)) / denom);
		}
		return { chunk: doc.chunk, score };
	});

	scored.sort((left, right) => {
		if (right.score !== left.score) return right.score - left.score;
		return left.chunk.chunk_index - right.chunk.chunk_index;
	});

	const pool = scored.filter((item) => item.score > 0).slice(0, topK);
	const max = pool.length > 0 ? pool[0].score : 0;
	return pool.map((item, index) => ({
		rank: index + 1,
		chunk_index: item.chunk.chunk_index,
		section: item.chunk.section || 'Document',
		source: item.chunk.source || '',
		text: item.chunk.text,
		snippet: snippetOf(item.chunk.text),
		bm25: round6(item.score),
		bm25_norm: max > 0 ? round6(item.score / max) : 0,
	}));
}

export function ground(question: string, hits: Hit[]): GroundResult {
	if (question.length > LIMITS.maxQueryChars) {
		throw new DocGroundingError(`question is longer than ${LIMITS.maxQueryChars} characters`);
	}
	const blocks = hits.map((hit) => {
		const where = hit.source ? `${hit.source} — ${hit.section}` : hit.section;
		return `[${hit.rank}] ${where}\n${hit.text}`;
	});
	const context = blocks.join('\n\n');
	const prompt = [
		'Answer the question using only the numbered context.',
		'Put a citation like [1] on every sentence that uses the context.',
		`If the context does not contain the answer, reply exactly: ${REFUSAL}`,
		'',
		'Context:',
		context || '(none)',
		'',
		`Question: ${question}`,
	].join('\n');
	return {
		question,
		context,
		prompt,
		citation_count: hits.length,
	};
}

const CITE_RE = /\[(\d{1,4}(?:\s*,\s*\d{1,4}){0,12})\]/g;

export function checkCitations(answer: string, hits: Hit[]): CheckResult {
	if (answer.length > LIMITS.maxAnswerChars) {
		throw new DocGroundingError(`answer is longer than ${LIMITS.maxAnswerChars} characters`);
	}
	const byRank = new Map<number, Hit>();
	for (const hit of hits) {
		if (!Number.isInteger(hit.rank) || hit.rank < 1) continue;
		byRank.set(hit.rank, hit);
	}

	let invalidRemoved = 0;
	const seen: number[] = [];
	const cleaned = answer.replace(CITE_RE, (_match, group: string) => {
		const numbers = group.split(',').map((part) => Number(part.trim()));
		const valid: number[] = [];
		for (const n of numbers) {
			if (byRank.has(n)) {
				valid.push(n);
				if (!seen.includes(n)) seen.push(n);
			} else {
				invalidRemoved += 1;
			}
		}
		if (valid.length === 0) return '';
		return `[${valid.join(', ')}]`;
	});

	let cleanedAnswer = cleaned.replace(/[ \t]{2,}/g, ' ').replace(/\s+([.,;:!?])/g, '$1').trim();
	if (seen.length > 0 && cleanedAnswer.endsWith(REFUSAL)) {
		cleanedAnswer = cleanedAnswer.slice(0, -REFUSAL.length).trim();
	}

	const refusal = cleanedAnswer === REFUSAL;
	const citations: Citation[] = seen.map((index) => {
		const hit = byRank.get(index);
		return {
			index,
			chunk_index: hit?.chunk_index ?? -1,
			section: hit?.section ?? '',
			source: hit?.source ?? '',
			snippet: hit ? snippetOf(hit.text) : '',
			score: hit ? hit.bm25 : null,
		};
	});

	return {
		cleaned_answer: cleanedAnswer,
		citations,
		valid_count: seen.length,
		invalid_removed: invalidRemoved,
		refusal,
		grounded: seen.length > 0 && !refusal,
	};
}

export function asChunks(value: unknown): Chunk[] {
	if (!Array.isArray(value)) {
		throw new DocGroundingError('Input has no chunks array. Run the Chunk operation first.');
	}
	return value.map((item, index) => {
		if (!item || typeof item !== 'object') throw new DocGroundingError(`chunk ${index} is not an object`);
		const row = item as Record<string, unknown>;
		if (typeof row.text !== 'string' || row.text.length === 0) {
			throw new DocGroundingError(`chunk ${index} is missing text`);
		}
		return {
			chunk_index: typeof row.chunk_index === 'number' ? row.chunk_index : index,
			section: typeof row.section === 'string' ? row.section : 'Document',
			source: typeof row.source === 'string' ? row.source : '',
			text: row.text,
			chars: typeof row.chars === 'number' ? row.chars : row.text.length,
			sha256: typeof row.sha256 === 'string' ? row.sha256 : '',
		};
	});
}

export function asHits(value: unknown): Hit[] {
	if (!Array.isArray(value)) {
		throw new DocGroundingError('Input has no hits array. Run the Retrieve operation first.');
	}
	return value.map((item, index) => {
		if (!item || typeof item !== 'object') throw new DocGroundingError(`hit ${index} is not an object`);
		const row = item as Record<string, unknown>;
		if (typeof row.text !== 'string') throw new DocGroundingError(`hit ${index} is missing text`);
		const rank = typeof row.rank === 'number' ? row.rank : index + 1;
		return {
			rank,
			chunk_index: typeof row.chunk_index === 'number' ? row.chunk_index : index,
			section: typeof row.section === 'string' ? row.section : 'Document',
			source: typeof row.source === 'string' ? row.source : '',
			text: row.text,
			snippet: typeof row.snippet === 'string' ? row.snippet : snippetOf(row.text),
			bm25: typeof row.bm25 === 'number' ? row.bm25 : 0,
			bm25_norm: typeof row.bm25_norm === 'number' ? row.bm25_norm : 0,
		};
	});
}
