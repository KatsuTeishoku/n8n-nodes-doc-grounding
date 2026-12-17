import type {
	IExecuteFunctions,
	INodeExecutionData,
	INodeType,
	INodeTypeDescription,
	NodeOperationError as NodeOperationErrorType,
} from 'n8n-workflow';

function asNodeError(ctx: IExecuteFunctions, error: Error, itemIndex: number): NodeOperationErrorType {
	// Loaded only when an item fails, so unit tests can read the node description
	// without the native isolated-vm addon that n8n-workflow optionally builds.
	const workflow = require('n8n-workflow') as typeof import('n8n-workflow');
	return new workflow.NodeOperationError(ctx.getNode(), error, { itemIndex });
}

import {
	LIMITS,
	asChunks,
	asHits,
	checkCitations,
	chunkDocument,
	ground,
	retrieve,
} from './core';

type Operation = 'chunk' | 'retrieve' | 'ground' | 'checkCitations';

function readString(value: unknown): string {
	return typeof value === 'string' ? value : '';
}

function fromItem(json: Record<string, unknown>, keys: string[]): string {
	const body =
		json.body && typeof json.body === 'object' ? (json.body as Record<string, unknown>) : {};
	for (const key of keys) {
		const direct = readString(json[key]).trim();
		if (direct) return direct;
		const nested = readString(body[key]).trim();
		if (nested) return nested;
	}
	return '';
}

function pick(param: string, json: Record<string, unknown>, keys: string[]): string {
	const trimmed = param.trim();
	if (trimmed) return trimmed;
	return fromItem(json, keys);
}

export class DocGrounding implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'Doc Grounding',
		name: 'docGrounding',
		icon: 'file:docGrounding.svg',
		group: ['transform'],
		version: 1,
		subtitle: '={{$parameter["operation"]}}',
		description: 'Chunk text, rank passages with BM25, build a cited prompt, and check [n] markers',
		defaults: {
			name: 'Doc Grounding',
		},
		inputs: ['main'],
		outputs: ['main'],
		usableAsTool: true,
		properties: [
			{
				displayName: 'Operation',
				name: 'operation',
				type: 'options',
				noDataExpression: true,
				options: [
					{
						name: 'Chunk',
						value: 'chunk',
						description: 'Split Markdown or plain text on headings, with overlap and a SHA-256 per chunk',
					},
					{
						name: 'Retrieve',
						value: 'retrieve',
						description: 'Rank the chunks for a question with BM25',
					},
					{
						name: 'Ground',
						value: 'ground',
						description: 'Build a numbered context block and a prompt that requires citations',
					},
					{
						name: 'Check Citations',
						value: 'checkCitations',
						description: 'Drop [n] markers that do not point at a retrieved passage',
					},
				],
				default: 'chunk',
			},
			{
				displayName: 'Text',
				name: 'text',
				type: 'string',
				typeOptions: { rows: 6 },
				default: '',
				displayOptions: { show: { operation: ['chunk'] } },
				description:
					'Document text. Leave empty to read text from the input item (json.text or json.body.text).',
			},
			{
				displayName: 'Source',
				name: 'source',
				type: 'string',
				default: '',
				displayOptions: { show: { operation: ['chunk'] } },
				description: 'File name or label stored on every chunk. Leave empty to read json.source or json.body.source.',
			},
			{
				displayName: 'Chunk Size',
				name: 'chunkSize',
				type: 'number',
				default: LIMITS.defaultChunkSize,
				typeOptions: { minValue: LIMITS.minChunkSize, maxValue: LIMITS.maxChunkSize },
				displayOptions: { show: { operation: ['chunk'] } },
				description: 'Maximum characters in a chunk before overlap is applied',
			},
			{
				displayName: 'Overlap',
				name: 'overlap',
				type: 'number',
				default: LIMITS.defaultOverlap,
				typeOptions: { minValue: 0, maxValue: LIMITS.maxChunkSize - 1 },
				displayOptions: { show: { operation: ['chunk'] } },
				description: 'Characters copied from the end of one chunk onto the start of the next',
			},
			{
				displayName: 'Question',
				name: 'question',
				type: 'string',
				default: '',
				displayOptions: { show: { operation: ['retrieve', 'ground'] } },
				description: 'Question to rank or to place in the prompt. Leave empty to read json.question or json.body.question.',
			},
			{
				displayName: 'Top K',
				name: 'topK',
				type: 'number',
				default: LIMITS.defaultTopK,
				typeOptions: { minValue: 1, maxValue: LIMITS.maxTopK },
				displayOptions: { show: { operation: ['retrieve'] } },
				description: 'How many passages to keep. Rank 1 becomes citation [1].',
			},
			{
				displayName: 'Answer',
				name: 'answer',
				type: 'string',
				typeOptions: { rows: 4 },
				default: '',
				displayOptions: { show: { operation: ['checkCitations'] } },
				description:
					'Answer text that may contain [n] markers. Leave empty to read json.answer or json.body.answer.',
			},
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const items = this.getInputData();
		const operation = this.getNodeParameter('operation', 0) as Operation;
		const out: INodeExecutionData[] = [];

		for (let i = 0; i < items.length; i++) {
			const started = Date.now();
			try {
				const json = (items[i].json ?? {}) as Record<string, unknown>;
				let extra: Record<string, unknown>;

				if (operation === 'chunk') {
					const text = pick(this.getNodeParameter('text', i, '') as string, json, ['text']);
					const source = pick(this.getNodeParameter('source', i, '') as string, json, ['source']);
					const chunkSize = this.getNodeParameter('chunkSize', i, LIMITS.defaultChunkSize) as number;
					const overlap = this.getNodeParameter('overlap', i, LIMITS.defaultOverlap) as number;
					extra = chunkDocument({ text, source, chunkSize, overlap }) as unknown as Record<string, unknown>;
				} else if (operation === 'retrieve') {
					const question = pick(this.getNodeParameter('question', i, '') as string, json, [
						'question',
						'query',
					]);
					const topK = this.getNodeParameter('topK', i, LIMITS.defaultTopK) as number;
					const hits = retrieve(asChunks(json.chunks), question, topK);
					extra = { question, top_k: topK, hit_count: hits.length, hits };
				} else if (operation === 'ground') {
					const question = pick(this.getNodeParameter('question', i, '') as string, json, [
						'question',
						'query',
					]);
					const hits = asHits(json.hits);
					extra = ground(question, hits) as unknown as Record<string, unknown>;
				} else if (operation === 'checkCitations') {
					const answer = pick(this.getNodeParameter('answer', i, '') as string, json, ['answer']);
					const hits = asHits(json.hits);
					extra = checkCitations(answer, hits) as unknown as Record<string, unknown>;
				} else {
					throw new Error(`Unknown operation: ${String(operation)}`);
				}

				out.push({
					json: {
						...json,
						...extra,
						operation,
						node_version: '1.0.0',
						latency_ms: Date.now() - started,
					},
					pairedItem: { item: i },
				});
			} catch (error) {
				if (this.continueOnFail()) {
					const message = error instanceof Error ? error.message : String(error);
					out.push({
						json: { error: message, operation },
						pairedItem: { item: i },
					});
					continue;
				}
				const wrapped = error instanceof Error ? error : new Error(String(error));
				throw asNodeError(this, wrapped, i);
			}
		}

		return [out];
	}
}
