// Proves that one build runs under a path prefix that is unknown at build time.
//
// It serves build/ under /api/hassio_ingress/<random>/, as Home Assistant ingress does. A request
// outside the prefix gets 404 and fails the check. Then headless Chrome opens each route and fails
// on a console error, an exception or a failed asset request.
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { findChrome, launch } from './browser.mjs';
import { serveBuild } from './serve.mjs';

const failures = [];
const check = (ok, message) => {
	console.log((ok ? 'ok   ' : 'FAIL ') + message);
	if (!ok) failures.push(message);
};

const prefix = '/api/hassio_ingress/' + randomBytes(24).toString('base64url');
const server = await serveBuild(prefix);
const root = server.origin + prefix + '/';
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
		const routes = [
			['#/', 'Stato della centrale'],
			['#/programmazione', 'Programmazione'],
			['#/backup', 'Backup']
		];
		for (const [route, heading] of routes) {
			await tab.evaluate(`location.hash = ${JSON.stringify(route)}`);
			const ok = await tab
				.waitFor(`document.querySelector('main h1')?.textContent === ${JSON.stringify(heading)}`, 8000)
				.then(() => true, () => false);
			check(ok, `the route ${route} renders under the prefix`);
		}
		check(
			await tab.evaluate(`document.fonts.check('16px "Atkinson Hyperlegible Next"') && [...document.fonts].some((f) => f.status === 'loaded')`),
			'the self-hosted font loads under the prefix'
		);
		await tab.evaluate(`location.hash = '#/'`);
		await tab.waitFor(`document.querySelector('main h1')`);
		await tab.evaluate(`document.querySelector('button.guide').click()`);
		check(
			Boolean(await tab.waitFor(`document.querySelector('#guida')?.matches(':popover-open')`, 4000).catch(() => false)),
			'the guide panel opens'
		);
		check(errors.length === 0, `the browser logged no error${errors.length ? ': ' + errors.join(' | ') : ''}`);
	}
	check(server.escaped.length === 0, `no request left the prefix${server.escaped.length ? ': ' + server.escaped.join(', ') : ''}`);
	check(server.missing.length === 0, `no asset answered 404${server.missing.length ? ': ' + server.missing.join(', ') : ''}`);
} finally {
	await browser?.close();
	await server.close();
}

if (failures.length > 0) {
	console.error(`\n${failures.length} check(s) failed`);
	process.exit(1);
}
console.log('\nall checks passed');
