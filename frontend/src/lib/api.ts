import type {
	DiffResponse, Operation, Plan, Schema, Settings, SnapshotInfo, SnapshotList,
	SnapshotValues, Status
} from './types.ts';

/** An answer of the backend with an error, or no answer at all (status 0). */
export class ApiError extends Error {
	constructor(
		readonly status: number,
		readonly code: string,
		message: string
	) {
		super(message);
		this.name = 'ApiError';
	}
}

interface Config {
	/** The URL that relative paths resolve against: the page, so that the ingress prefix is kept. */
	base: () => string;
	fetch: typeof fetch;
}

const config: Config = {
	base: () => globalThis.location.href,
	fetch: (...args) => globalThis.fetch(...args)
};

/** Replaces the page URL or the fetch function, for tests. */
export function configureApi(options: Partial<Config>): void {
	Object.assign(config, options);
}

type Query = Record<string, string | boolean | undefined>;

/** The URL of an API path. Paths have no leading slash: the page can sit under any prefix. */
export function apiUrl(path: string, query: Query = {}): string {
	const url = new URL(path, config.base());
	url.hash = '';
	for (const [key, value] of Object.entries(query)) {
		if (value === undefined || value === false) continue;
		url.searchParams.set(key, value === true ? 'codes' : value);
	}
	return url.toString();
}

interface Options {
	method?: string;
	query?: Query;
	json?: unknown;
	body?: BodyInit;
}

async function call<T>(path: string, options: Options = {}): Promise<T> {
	const headers: Record<string, string> = {};
	let body = options.body;
	if (options.json !== undefined) {
		body = JSON.stringify(options.json);
		headers['content-type'] = 'application/json';
	}
	let response: Response;
	try {
		response = await config.fetch(apiUrl(path, options.query), { method: options.method ?? 'GET', headers, body });
	} catch (error) {
		throw new ApiError(0, 'network', error instanceof Error ? error.message : String(error));
	}
	if (response.status === 204) return undefined as T;
	let payload: unknown;
	try {
		payload = await response.json();
	} catch {
		throw new ApiError(response.status, `http_${response.status}`, response.statusText || 'unreadable answer');
	}
	if (!response.ok) {
		const error = (payload as { error?: { code?: string; message?: string } } | null)?.error;
		throw new ApiError(response.status, error?.code ?? `http_${response.status}`, error?.message ?? response.statusText);
	}
	return payload as T;
}

// show=codes unmasks the codes: pass it only after the owner presses "Mostra".
const show = (codes: boolean): Query => ({ show: codes ? 'codes' : undefined });

export const api = {
	status: () => call<Status>('api/status'),
	settings: (codes = false) => call<Settings>('api/settings', { query: show(codes) }),
	// A background operation since the review fixes: poll /api/operation like a read.
	startTest: () => call<{ operation: Operation }>('api/connection/test', { method: 'POST' }),
	startRead: (note: string) => call<{ operation: Operation }>('api/read', { method: 'POST', json: { note } }),
	startVerify: (snapshot: string) => call<{ operation: Operation }>('api/verify', { method: 'POST', json: { snapshot } }),
	operation: (codes = false) => call<{ operation: Operation | null }>('api/operation', { query: show(codes) }),
	cancel: () => call<{ operation: Operation }>('api/operation/cancel', { method: 'POST' }),
	snapshots: () => call<SnapshotList>('api/snapshots'),
	setNote: (id: string, note: string) =>
		call<SnapshotInfo>(`api/snapshots/${encodeURIComponent(id)}`, { method: 'PATCH', json: { note } }),
	deleteSnapshot: (id: string) => call<void>(`api/snapshots/${encodeURIComponent(id)}`, { method: 'DELETE' }),
	exportUrl: (id: string) => apiUrl(`api/snapshots/${encodeURIComponent(id)}/export`),
	importSnapshot: (file: Blob, note: string) =>
		call<SnapshotInfo>('api/snapshots/import', { method: 'POST', query: { note: note || undefined }, body: file }),
	values: (id: string, codes = false) =>
		call<SnapshotValues>(`api/snapshots/${encodeURIComponent(id)}/values`, { query: show(codes) }),
	diff: (from: string, to: string, codes = false) =>
		call<DiffResponse>('api/diff', { query: { from, to, ...show(codes) } }),
	plan: (base: string, target: string, codes = false) =>
		call<Plan>('api/plan', { method: 'POST', json: { base, target }, query: show(codes) }),
	startRestore: (base: string, target: string) =>
		call<{ operation: Operation }>('api/restore', { method: 'POST', json: { base, target, confirmed: true } }),
	schema: () => call<Schema>('api/schema')
};
