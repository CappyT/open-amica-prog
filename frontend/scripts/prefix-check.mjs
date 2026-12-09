// Proves that one build runs under a path prefix that is unknown at build time.
//
// It starts the real backend on a simulated panel and mounts it behind a proxy under
// /api/hassio_ingress/<random>/, as Home Assistant ingress does. The proxy strips the prefix. A
// request outside the prefix gets 404 and fails the check. Headless Chrome opens each route and
// fails on a console error, an exception or a failed request.
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { findChrome, launch } from './browser.mjs';
import { startDevServer } from './devserver.mjs';
import { startPrefixProxy } from './proxy.mjs';

const failures = [];
const check = (ok, message) => {
	console.log((ok ? 'ok   ' : 'FAIL ') + message);
	if (!ok) failures.push(message);
};

const prefix = '/api/hassio_ingress/' + randomBytes(24).toString('base64url');
const backend = await startDevServer();
const proxy = await startPrefixProxy(backend.api, prefix);
const root = proxy.origin + prefix + '/';
let browser;

try {
	const index = readFileSync(new URL('../build/index.html', import.meta.url), 'utf8');
	check(!/(?:href|src)="\/(?!\/)|import\("\//.test(index), 'index.html has no root-relative URL');

	const chrome = findChrome();
	if (!chrome) check(false, 'no Chrome found: set CHROME');
	else {
		browser = await launch({ chrome });
		const tab = browser.page;
		const errors = [];
		await tab.call('Log.enable');
		await tab.call('Network.enable');
		tab.on('Runtime.exceptionThrown', (p) => errors.push(p.exceptionDetails.exception?.description ?? p.exceptionDetails.text));
		tab.on('Log.entryAdded', (p) => p.entry.level === 'error' && errors.push(`${p.entry.text} ${p.entry.url ?? ''}`));
		tab.on('Network.responseReceived', (p) => p.response.status >= 400 && errors.push(`${p.response.status} ${p.response.url}`));
		tab.on('Network.loadingFailed', (p) => errors.push('request failed: ' + p.errorText));

		await tab.language('it-IT');
		await tab.navigate(root);
		const snapshots = await tab.evaluate(`fetch('api/snapshots').then((r) => r.json())`);
		const id = snapshots.snapshots[0].id;
		const routes = [
			['#/', 'Stato della centrale'],
			['#/programmazione', 'Programmazione'],
			['#/programmazione/zones/zones', 'Sensori'],
			['#/leggi', 'Leggi la centrale'],
			['#/cronologia', 'Cronologia'],
			[`#/cronologia/${id}`, /^Backup, /]
		];
		for (const [route, heading] of routes) {
			await tab.evaluate(`location.hash = ${JSON.stringify(route)}`);
			const expression =
				heading instanceof RegExp
					? `${heading}.test(document.querySelector('main h1')?.textContent ?? '')`
					: `document.querySelector('main h1')?.textContent === ${JSON.stringify(heading)}`;
			const ok = await tab.waitFor(expression, 8000).then(() => true, () => false);
			check(ok, `the route ${route} renders under the prefix`);
		}
		check(
			await tab.evaluate(`document.fonts.check('16px "Atkinson Hyperlegible Next"') && [...document.fonts].some((f) => f.status === 'loaded')`),
			'the self-hosted font loads under the prefix'
		);
		await tab.evaluate(`location.hash = '#/'`);
		await tab.waitFor(`document.querySelector('main h1')`);
		await tab.waitFor(`document.querySelector('[data-fact=backup]')`);
		check(
			await tab.waitFor(`document.querySelector('[data-testid=connection] [data-value]')?.textContent === '127.0.0.1'`, 8000).then(() => true, () => false),
			'the page reads the settings through the prefix'
		);
		await tab.evaluate(`document.querySelector('button.guide').click()`);
		check(
			Boolean(await tab.waitFor(`document.querySelector('#guida')?.matches(':popover-open')`, 4000).catch(() => false)),
			'the guide panel opens'
		);
		// The export link is a plain URL: it must carry the prefix too.
		await tab.evaluate(`location.hash = ${JSON.stringify('#/cronologia/' + id)}`);
		await tab.waitFor(`document.querySelector('[data-action=export]')`);
		await tab.click('[data-action=export]');
		const href = await tab.waitFor(`document.querySelector('[data-action=export-download]')?.href`);
		check(href.startsWith(root + 'api/snapshots/'), 'the export link keeps the prefix');
		check(errors.length === 0, `the browser logged no error${errors.length ? ': ' + errors.join(' | ') : ''}`);
	}
	check(proxy.escaped.length === 0, `no request left the prefix${proxy.escaped.length ? ': ' + proxy.escaped.join(', ') : ''}`);
	check(proxy.served.some((r) => r.startsWith('GET /api/status')), 'the API calls went through the prefix');
	check(proxy.served.some((r) => r.startsWith('GET /api/schema')) , 'the schema came through the prefix');
} finally {
	await browser?.close();
	await proxy.close();
	await backend.close();
}

if (failures.length > 0) {
	console.error(`\n${failures.length} check(s) failed`);
	process.exit(1);
}
console.log('\nall checks passed');
