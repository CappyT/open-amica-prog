import { afterEach, describe, expect, it } from 'vitest';
import { api, ApiError, apiUrl, configureApi } from '../src/lib/api.ts';

const PAGE = 'https://ha.example/api/hassio_ingress/Zk3qPjT/';

interface Seen {
	url: string;
	init?: RequestInit;
}

function fake(status: number, body: unknown, seen: Seen[] = []): typeof fetch {
	return (async (url: string, init?: RequestInit) => {
		seen.push({ url, init });
		const text = body === undefined ? '' : JSON.stringify(body);
		return new Response(status === 204 ? null : text, { status, headers: { 'content-type': 'application/json' } });
	}) as unknown as typeof fetch;
}

afterEach(() => configureApi({ base: () => globalThis.location?.href ?? PAGE }));

describe('apiUrl', () => {
	it('keeps the ingress prefix of the page', () => {
		configureApi({ base: () => PAGE + '#/programmazione' });
		expect(apiUrl('api/status')).toBe(PAGE + 'api/status');
	});
	it('also works when the page has no trailing slash after the prefix path segment name', () => {
		configureApi({ base: () => 'https://ha.example/x/index.html#/' });
		expect(apiUrl('api/status')).toBe('https://ha.example/x/api/status');
	});
	it('adds show=codes only when asked', () => {
		configureApi({ base: () => PAGE });
		expect(apiUrl('api/settings', { show: undefined })).toBe(PAGE + 'api/settings');
		expect(apiUrl('api/settings', { show: 'codes' })).toBe(PAGE + 'api/settings?show=codes');
	});
});

describe('api calls', () => {
	it('asks the settings masked by default and unmasked on request', async () => {
		const seen: Seen[] = [];
		configureApi({ base: () => PAGE, fetch: fake(200, { host: 'x' }, seen) });
		await api.settings();
		await api.settings(true);
		expect(seen.map((s) => s.url)).toEqual([PAGE + 'api/settings', PAGE + 'api/settings?show=codes']);
	});
	it('sends JSON bodies', async () => {
		const seen: Seen[] = [];
		configureApi({ base: () => PAGE, fetch: fake(202, { operation: {} }, seen) });
		await api.startRead('after the sensor change');
		expect(seen[0]!.init?.method).toBe('POST');
		expect(seen[0]!.init?.body).toBe('{"note":"after the sensor change"}');
		expect((seen[0]!.init?.headers as Record<string, string>)['content-type']).toBe('application/json');
	});
	it('sends an imported file as the raw body with the note in the query', async () => {
		const seen: Seen[] = [];
		configureApi({ base: () => PAGE, fetch: fake(201, { id: 'a' }, seen) });
		const file = new Blob(['OAPIMG1\n']);
		await api.importSnapshot(file, 'copy');
		expect(seen[0]!.url).toBe(PAGE + 'api/snapshots/import?note=copy');
		expect(seen[0]!.init?.body).toBe(file);
	});
	it('encodes a snapshot id in the path', async () => {
		const seen: Seen[] = [];
		configureApi({ base: () => PAGE, fetch: fake(204, undefined, seen) });
		await api.deleteSnapshot('a/b');
		expect(seen[0]!.url).toBe(PAGE + 'api/snapshots/a%2Fb');
	});
	it('turns an error body into an ApiError', async () => {
		configureApi({ base: () => PAGE, fetch: fake(409, { error: { code: 'operation_running', message: 'operation 1 is running' } }) });
		const error = await api.startRead('').catch((e: unknown) => e);
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 409, code: 'operation_running', message: 'operation 1 is running' });
	});
	it('reports a missing backend as status 0', async () => {
		configureApi({
			base: () => PAGE,
			fetch: (async () => {
				throw new TypeError('Failed to fetch');
			}) as unknown as typeof fetch
		});
		const error = await api.status().catch((e: unknown) => e);
		expect(error).toMatchObject({ status: 0, code: 'network' });
	});
	it('reports an answer that is not JSON', async () => {
		configureApi({ base: () => PAGE, fetch: (async () => new Response('<html>', { status: 502 })) as unknown as typeof fetch });
		const error = await api.status().catch((e: unknown) => e);
		expect(error).toMatchObject({ status: 502, code: 'http_502' });
	});
});
