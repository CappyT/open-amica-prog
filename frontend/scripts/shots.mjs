// Saves screenshots of every screen at 1440 px and 390 px, light and dark, against the real
// backend on a simulated panel with an invented house.
// Usage: node scripts/shots.mjs <output directory>
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { launch } from './browser.mjs';
import { startDevServer } from './devserver.mjs';

const out = process.argv[2];
if (!out) {
	console.error('usage: node scripts/shots.mjs <output directory>');
	process.exit(2);
}
mkdirSync(out, { recursive: true });

const servers = {
	main: await startDevServer(),
	slow: await startDevServer({ latency: 0.15, busyInterval: 30 }),
	empty: await startDevServer({ empty: true }),
	unconfigured: await startDevServer({ unconfigured: true })
};
const browser = await launch();
const tab = browser.page;

const ready = (selector) => tab.waitFor(`document.querySelector(${JSON.stringify(selector)})`, 10_000);
const call = (path, method = 'GET', body) =>
	tab.evaluate(`fetch(${JSON.stringify(path)}, { method: ${JSON.stringify(method)}, headers: { 'content-type': 'application/json' }, body: ${body === undefined ? 'undefined' : JSON.stringify(JSON.stringify(body))} }).then((r) => r.text())`);

async function open(server, route) {
	await tab.navigate('about:blank');
	await tab.navigate(server.api + '/' + route);
	await ready('main h1');
	await tab.evaluate('document.fonts.ready.then(() => true)');
}

// Waits until the backend has no running operation (a cancel takes a moment).
const idle = async (server) => {
	for (let i = 0; i < 100; i++) {
		const status = await (await fetch(server.api + '/api/status')).json();
		if (!status.operation) return;
		await new Promise((r) => setTimeout(r, 100));
	}
	throw new Error('operation still running');
};

const dismiss = async () => {
	if (await tab.evaluate(`Boolean(document.querySelector('[data-action=dismiss]'))`)) await tab.click('[data-action=dismiss]');
};
const firstSnapshot = async (server, index = 0) => JSON.parse(await (await fetch(server.api + '/api/snapshots')).text()).snapshots[index].id;

const scenes = [
	['stato', async () => open(servers.main, '#/')],
	['stato-confrontato', async () => {
		await open(servers.main, '#/');
		await tab.click('[data-action=test]');
		await tab.waitFor(`document.querySelector('[data-testid=test-result]')?.textContent.includes('firmware')`);
		await tab.click('[data-action=verify]');
		await tab.waitFor(`document.querySelector('[data-fact=backup] .okv')`);
	}],
	['stato-primo-avvio', async () => open(servers.empty, '#/')],
	['stato-non-configurato', async () => open(servers.unconfigured, '#/')],
	['leggi', async () => open(servers.main, '#/leggi')],
	['leggi-in-corso', async () => {
		await idle(servers.slow);
		await open(servers.slow, '#/leggi');
		await call('api/read', 'POST', { note: 'prova' });
		await tab.waitFor(`document.querySelector('progress')?.value > 25`, 20_000);
	}],
	['leggi-centrale-occupata', async () => {
		await idle(servers.slow);
		await servers.slow.control('faults', { busy: 1000000 });
		await open(servers.slow, '#/leggi');
		await call('api/read', 'POST', { note: '' });
		await tab.waitFor(`document.querySelector('[data-op=running] .do')`, 20_000);
	}],
	['leggi-codice-rifiutato', async () => {
		await servers.slow.control('faults', { busy: 0, reject_remote_code: true });
		await idle(servers.slow);
		await open(servers.slow, '#/leggi');
		await dismiss();
		await call('api/read', 'POST', { note: '' });
		await tab.waitFor(`document.querySelector('[data-op=failed]')`, 20_000);
	}],
	['cronologia', async () => open(servers.main, '#/cronologia')],
	['cronologia-differenze', async () => {
		const [newer, , older] = [await firstSnapshot(servers.main, 1), 0, await firstSnapshot(servers.main, 3)];
		await open(servers.main, `#/cronologia/${newer}?vs=${older}`);
		await ready('[data-testid=diff-summary]');
	}],
	['programmazione', async () => {
		await open(servers.main, '#/programmazione');
		await tab.waitFor(`document.querySelectorAll('[data-testid=sections] .sc').length && [...document.querySelectorAll('.sc')].every((e) => e.textContent.trim())`);
	}],
	['zona-percorso', async () => {
		await open(servers.main, '#/programmazione/zones/zones?e=0');
		await ready('[data-testid=detail]');
	}],
	['zone-elenco', async () => {
		await open(servers.main, '#/programmazione/zones/zones');
		await ready('[data-testid=matrix]');
	}],
	['zona-aiuto', async () => {
		await open(servers.main, '#/programmazione/zones/zones?e=10');
		await ready('[data-testid=detail]');
		await tab.click('[data-testid=detail] .help summary', 'Come reagisce');
		await tab.click('[data-testid=advanced] summary');
	}],
	['codici', async () => {
		await open(servers.main, '#/programmazione/codes/user_codes?e=0');
		await ready('[data-testid=detail]');
	}],
	['uscite', async () => {
		await open(servers.main, '#/programmazione/outputs');
		await ready('[data-testid=elements]');
	}],
	['codici-altre-impostazioni', async () => {
		await open(servers.main, '#/programmazione/codes/others');
		await ready('[data-testid=elements]');
	}],
	['codici-utente', async () => {
		await open(servers.main, '#/programmazione/codes');
		await ready('[data-testid=elements]');
	}],
	['sirene-eventi', async () => {
		await open(servers.main, '#/programmazione/outputs/radio_outputs');
		await ready('[data-testid=elements]');
	}],
	['sensori-altre-impostazioni', async () => {
		await open(servers.main, '#/programmazione/zones/others');
		await ready('[data-testid=elements]');
	}],
	['sensori-bus', async () => {
		await open(servers.main, '#/programmazione/bus_modules/bus_sensors');
		await ready('[data-testid=elements]');
	}],
	['dispositivi-bus', async () => {
		await open(servers.main, '#/programmazione/bus_modules/keypads');
		await ready('[data-testid=elements]');
	}],
	['guida', async () => {
		await open(servers.main, '#/');
		await tab.click('button.guide');
		await tab.waitFor(`document.querySelector('#guida')?.matches(':popover-open')`);
	}]
];

try {
	await tab.language('it-IT');
	for (const [width, height] of [[1440, 900], [390, 844]]) {
		await tab.viewport(width, height, width < 500);
		for (const scheme of ['light', 'dark']) {
			await tab.colorScheme(scheme);
			for (const [name, scene] of scenes) {
				await scene();
				await tab.screenshot(join(out, `${name}-${width}-${scheme}.png`), { fullPage: true });
				if (name === 'leggi-in-corso') {
					await tab.click('[data-action=cancel]').catch(() => undefined);
					await idle(servers.slow);
				}
				if (name === 'leggi-centrale-occupata') {
					await tab.click('[data-action=cancel]');
					await servers.slow.control('faults', { busy: 0 });
					await idle(servers.slow);
				}
				if (name === 'leggi-codice-rifiutato') {
					await servers.slow.control('faults', { reject_remote_code: false });
					await dismiss();
				}
			}
			console.log(`done ${width} ${scheme}`);
		}
	}
} finally {
	await browser.close();
	for (const server of Object.values(servers)) await server.close();
}
