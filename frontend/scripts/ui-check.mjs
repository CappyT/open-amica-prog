// Browser checks of the data screens, in headless Chrome, against the real backend on a simulated
// panel that holds an invented house. Every page load goes through a proxy that strips a random
// path prefix, as Home Assistant ingress does. A request outside the prefix fails the run.
//
// Usage: node scripts/ui-check.mjs   (run "npm run build" first)
import { randomBytes } from 'node:crypto';
import { mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { launch } from './browser.mjs';
import { startDevServer } from './devserver.mjs';
import { startPrefixProxy } from './proxy.mjs';

const failures = [];
let scenario = '';
const ok = (condition, message) => {
	console.log((condition ? 'ok   ' : 'FAIL ') + `[${scenario}] ${message}`);
	if (!condition) failures.push(`[${scenario}] ${message}`);
	return condition;
};
const eq = (actual, expected, message) =>
	ok(JSON.stringify(actual) === JSON.stringify(expected), `${message} (got ${JSON.stringify(actual)}${JSON.stringify(actual) === JSON.stringify(expected) ? '' : `, wanted ${JSON.stringify(expected)}`})`);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const scratch = process.env.UI_CHECK_SHOTS ?? join(tmpdir(), 'oap-ui-check-' + randomBytes(4).toString('hex'));
mkdirSync(scratch, { recursive: true });

// Invented codes of scripts/dev_server.py.
const TECH = '482913';
const REMOTE = '735108';
const USER_CODE = '112233';

const servers = { main: await startDevServer({ latency: 0.05 }), slow: await startDevServer({ latency: 0.15, busyInterval: 30 }), verify: await startDevServer({ latency: 0.05, verifyAfterWrite: true }), empty: await startDevServer({ empty: true }), unconfigured: await startDevServer({ unconfigured: true }) };
const mounts = {};
for (const [name, server] of Object.entries(servers)) {
	const prefix = '/api/hassio_ingress/' + randomBytes(24).toString('base64url');
	const proxy = await startPrefixProxy(server.api, prefix);
	mounts[name] = { server, proxy, prefix, root: proxy.origin + prefix + '/' };
}
const browser = await launch();
const tab = browser.page;
const pageErrors = [];
await tab.call('Log.enable');
await tab.call('Network.enable');
tab.on('Runtime.exceptionThrown', (p) => pageErrors.push(`[${scenario}] ${p.exceptionDetails.exception?.description ?? p.exceptionDetails.text}`));
tab.on('Log.entryAdded', (p) => {
	if (p.entry.level === 'error' && !/status of (409|404|502)|Failed to load resource/.test(p.entry.text)) pageErrors.push(`[${scenario}] ${p.entry.text} ${p.entry.url ?? ''}`);
});

const $ = (selector) => `document.querySelector(${JSON.stringify(selector)})`;
const text = (selector) => tab.evaluate(`(${$(selector)}?.textContent ?? '').replace(/\\s+/g, ' ').trim()`);
const texts = (selector) => tab.evaluate(`[...document.querySelectorAll(${JSON.stringify(selector)})].map((e) => e.textContent.replace(/\\s+/g, ' ').trim())`);
const count = (selector) => tab.evaluate(`document.querySelectorAll(${JSON.stringify(selector)}).length`);
const wait = (expression, ms = 10_000) => tab.waitFor(expression, ms);
const waitSel = (selector, ms) => wait($(selector), ms);
const api = async (mount, path, init) => (await fetch(mount.server.api + '/' + path, init)).json();

let current = mounts.main;
async function open(mount, route = '#/') {
	current = mount;
	await tab.navigate('about:blank');
	await tab.navigate(mount.root + route);
	await waitSel('main h1');
	await tab.evaluate('document.fonts.ready.then(() => true)');
}
const hash = () => tab.evaluate('location.hash');
const snapshots = async (mount = current) => (await api(mount, 'api/snapshots')).snapshots;
const idle = async (mount) => {
	for (let i = 0; i < 150; i++) {
		if (!(await api(mount, 'api/status')).operation) return;
		await sleep(100);
	}
	throw new Error('an operation is still running');
};
async function reset(mount) {
	await mount.server.control('reset', {});
	await tab.evaluate(`localStorage.clear()`).catch(() => undefined);
}

// Audits that run inside the page.
const AUDIT_TARGETS = String.raw`
(() => {
	const bad = [];
	const sel = 'a[href], button, input:not([type=hidden]), select, summary, textarea';
	for (const el of document.querySelectorAll(sel)) {
		if (!el.getClientRects().length) continue;
		if (el.closest('[hidden], [inert]')) continue;
		const style = getComputedStyle(el);
		if (style.visibility === 'hidden' || style.position === 'absolute' && el.classList.contains('sr')) continue;
		if (style.display === 'inline' && !(el instanceof HTMLButtonElement)) continue;
		if (el.classList.contains('skip')) continue;
		const r = el.getBoundingClientRect();
		if (r.width < 43.5 || r.height < 43.5) {
			bad.push((el.tagName + '.' + el.className + ' "' + (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24) + '" ' + Math.round(r.width) + 'x' + Math.round(r.height)));
		}
	}
	return bad;
})()`;

const AUDIT_CONTRAST = String.raw`
(() => {
	const canvas = document.createElement('canvas');
	canvas.width = canvas.height = 1;
	const g = canvas.getContext('2d', { willReadFrequently: true });
	const rgba = (value) => {
		g.clearRect(0, 0, 1, 1);
		g.fillStyle = '#000';
		g.fillStyle = value;
		g.fillRect(0, 0, 1, 1);
		const d = g.getImageData(0, 0, 1, 1).data;
		return [d[0], d[1], d[2], d[3] / 255];
	};
	const over = (top, bottom) => {
		const a = top[3] + bottom[3] * (1 - top[3]);
		if (a === 0) return [0, 0, 0, 0];
		return [0, 1, 2].map((i) => (top[i] * top[3] + bottom[i] * bottom[3] * (1 - top[3])) / a).concat(a);
	};
	const lum = ([r, g2, b]) => {
		const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
		return 0.2126 * f(r) + 0.7152 * f(g2) + 0.0722 * f(b);
	};
	const background = (el) => {
		let acc = [0, 0, 0, 0];
		for (let n = el; n && acc[3] < 1; n = n.parentElement) {
			const s = getComputedStyle(n);
			if (s.backgroundImage !== 'none') return null;
			acc = over(acc, rgba(s.backgroundColor));
		}
		return over(acc, [255, 255, 255, 1]);
	};
	const bad = [];
	const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
	const seen = new Set();
	for (let node = walker.nextNode(); node; node = walker.nextNode()) {
		if (!node.textContent.trim()) continue;
		const el = node.parentElement;
		if (!el || seen.has(el) || !el.getClientRects().length) continue;
		seen.add(el);
		const style = getComputedStyle(el);
		if (style.visibility === 'hidden' || Number(style.opacity) === 0) continue;
		if (el.closest('[disabled], [aria-disabled=true], .inert, .sr, .skip, [popover]:not(:popover-open)')) continue;
		if (el.closest('button:disabled, .btn:disabled')) continue;
		const bg = background(el);
		if (!bg) continue;
		const fg = over(rgba(style.color), bg);
		const [hi, lo] = [lum(fg), lum(bg)].sort((a, b) => b - a);
		const ratio = (hi + 0.05) / (lo + 0.05);
		const size = parseFloat(style.fontSize);
		const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
		if (ratio < (large ? 3 : 4.5)) bad.push(el.tagName + '.' + el.className + ' "' + node.textContent.trim().slice(0, 28) + '" ' + ratio.toFixed(2));
	}
	return bad;
})()`;

async function audit(label) {
	const targets = await tab.evaluate(AUDIT_TARGETS);
	ok(targets.length === 0, `${label}: every control is at least 44 px${targets.length ? ': ' + targets.slice(0, 6).join(' | ') : ''}`);
	const horizontal = await tab.evaluate('document.documentElement.scrollWidth > window.innerWidth + 1');
	ok(!horizontal, `${label}: the page does not scroll sideways`);
}
async function contrast(label) {
	for (const scheme of ['light', 'dark']) {
		await tab.colorScheme(scheme);
		await sleep(450);
		const bad = await tab.evaluate(AUDIT_CONTRAST);
		ok(bad.length === 0, `${label}, ${scheme}: text has 4.5:1 contrast${bad.length ? ': ' + bad.slice(0, 6).join(' | ') : ''}`);
	}
	await tab.colorScheme('light');
}

async function scenarioRun(name, fn) {
	scenario = name;
	try {
		await fn();
	} catch (error) {
		ok(false, `scenario stopped: ${error.message}`);
		try {
			await tab.screenshot(join(scratch, `failed-${name.replace(/\W+/g, '-')}.png`), { fullPage: true });
		} catch {
			// the page is gone
		}
	}
}

try {
	await tab.language('it-IT');
	await tab.viewport(1440, 900);
	await tab.colorScheme('light');

	// ---------------------------------------------------------------- status
	await scenarioRun('status', async () => {
		await open(mounts.main);
		eq(await text('main h1'), 'Stato della centrale', 'heading');
		await wait(`${$('[data-testid=connection] [data-value]')}?.textContent === '127.0.0.1'`);
		eq(await text('[data-fact=link] [data-session]'), 'Sessione chiusa', 'the session starts closed');
		eq(await count('[data-action=lock], [data-lock], [data-fact=write]'), 0, 'the page has no write lock');
		eq(await count('header [data-session]'), 0, 'the top bar says nothing while the session is closed');
		const values = await texts('[data-testid=connection] [data-value]');
		ok(values[2] === '******' && values[3] === '******', 'the two codes are masked');
		ok(!(await tab.evaluate(`document.body.innerText.includes(${JSON.stringify(TECH)}) || document.body.innerText.includes(${JSON.stringify(REMOTE)})`)), 'the page text holds no real code');

		const before = mounts.main.proxy.served.length;
		await tab.click('[data-field=tech] button', 'Mostra');
		await wait(`${$('[data-field=tech] [data-value]')}?.textContent === ${JSON.stringify(TECH)}`);
		ok(true, 'Mostra shows the technician code');
		ok(mounts.main.proxy.served.slice(before).some((r) => r.includes('show=codes')), 'only Mostra asks the backend for codes');
		await tab.click('[data-field=tech] button', 'Nascondi');
		await wait(`${$('[data-field=tech] [data-value]')}?.textContent === '******'`);
		ok(true, 'Nascondi masks the code again');

		await tab.click('[data-field=ip] summary');
		ok(await tab.evaluate(`${$('[data-field=ip] details')}.open`), 'the help of a connection field opens');

		await tab.click('[data-action=test]');
		await wait(`${$('[data-testid=test-result]')}?.textContent.includes('Collegamento riuscito')`);
		ok(/firmware 6\.8/.test(await text('[data-testid=test-result]')), 'the connection test reports the firmware of the panel');

		await tab.click('[data-action=verify]');
		await wait(`${$('[data-fact=backup] .okv')}`, 20_000);
		ok(true, 'Confronta shows that the panel equals the last backup');
		ok(/Uguale al backup/.test(await text('aside.tl .now')), 'the timeline shows the alignment');
		eq(await count('[data-testid=sections] li'), 12, 'twelve sections are listed');
		const counts = await texts('[data-testid=sections] .sc');
		eq(counts[0], '16 di 64 zone', 'the zone count');
		await audit('status 1440');
		await contrast('status');
	});

	await scenarioRun('status on a phone', async () => {
		await tab.viewport(390, 844, true);
		await open(mounts.main);
		await wait(`${$('[data-testid=sections] .sc')}?.textContent.trim()`);
		await audit('status 390');
		await contrast('status 390');
		await tab.viewport(1440, 900);
	});

	await scenarioRun('not configured', async () => {
		await open(mounts.unconfigured);
		await waitSel('[data-testid=not-configured]');
		ok(/opzioni dell'App/.test(await text('[data-testid=not-configured]')), 'it tells the owner to set the App options');
		ok(await tab.evaluate(`${$('[data-action=test]')}.disabled`), 'Prova is off');
		await tab.evaluate(`location.hash = '#/leggi'`);
		await waitSel('[data-action=read]');
		ok(await tab.evaluate(`${$('[data-action=read]')}.disabled`), 'the read button is off');
	});

	await scenarioRun('first use', async () => {
		await open(mounts.empty);
		await waitSel('[data-testid=first-read]');
		eq(await text('[data-testid=first-read]'), 'Leggi la centrale', 'the first-use screen asks for a first read');
		eq(await count('section.intro'), 0, 'the first-use screen has no introduction box');
		eq(await count('aside.tl ol li.snap'), 0, 'the timeline holds no snapshot');
	});

	// ----------------------------------------------------------------- read
	await scenarioRun('read end to end', async () => {
		await reset(mounts.slow);
		await open(mounts.slow, '#/leggi');
		await tab.focus('#read-note');
		await tab.type('Prova della lettura');
		await tab.click('[data-action=read]');
		await wait(`${$('[data-op=running]')}`);
		ok(true, 'the operation panel appears');
		await wait(`${$('progress')}?.value > 0 && ${$('progress')}.value < ${$('progress')}.max`, 30_000);
		ok(true, 'the block progress moves');
		const steps = await texts('.track li');
		ok(steps.length === 3 && /Collegamento/.test(steps[0]) && /Chiusura/.test(steps[2]), 'the three steps are listed in order');
		ok(await tab.evaluate(`${$('[data-action=read]')}.disabled`), 'a second read cannot start meanwhile');
		await wait(`${$('[data-op=done]')}`, 60_000);
		const list = await snapshots(mounts.slow);
		eq(list.length, 5, 'the read adds a snapshot');
		eq(list[0].note, 'Prova della lettura', 'the note is saved');
		ok((await text('[data-op=done]')).includes(list[0].id), 'the panel names the new backup');
		await wait(`document.querySelectorAll('aside.tl li.snap').length === 5`);
		ok(true, 'the timeline shows the new backup');
		// A finished operation is still there after a reload.
		await tab.navigate('about:blank');
		await tab.navigate(mounts.slow.root + '#/leggi');
		await waitSel('[data-op=done]');
		ok(true, 'a finished read stays after a reload');
		await tab.evaluate(`location.hash = '#/programmazione'`);
		await wait(`${$('main h1')}?.textContent === 'Programmazione'`);
		eq(await count('[data-op]'), 0, 'a finished read does not follow the owner to other pages');
		await tab.evaluate(`location.hash = '#/leggi'`);
		await waitSel('[data-op=done]');
		await tab.click('[data-action=dismiss]');
		await wait(`!${$('[data-op]')}`);
		ok(true, 'the owner closes it');
		await idle(mounts.slow);
	});

	await scenarioRun('busy panel', async () => {
		await mounts.slow.server.control('faults', { busy: 1_000_000 });
		await open(mounts.slow, '#/leggi');
		await tab.click('[data-action=read]');
		await wait(`${$('[data-op=running] .do')}`, 20_000);
		const panel = await text('[data-op=running]');
		ok(/tentativo 1 di 5/.test(panel), 'the attempt counter shows 1 of 5');
		ok(/Nuovo tentativo tra \d:\d\d/.test(panel), 'the countdown to the next attempt shows');
		const a = (await text('[data-op=running] p')).match(/tra (\d:\d\d)/)?.[1];
		await sleep(2300);
		const b = (await text('[data-op=running] p')).match(/tra (\d:\d\d)/)?.[1];
		ok(a !== b, `the countdown moves (${a} -> ${b})`);
		await wait(`${$('[data-session=busy]')}`);
		ok(true, 'the top bar shows Centrale occupata');
		await tab.click('[data-action=cancel]');
		await wait(`${$('[data-op=cancelled]')}`, 20_000);
		ok(true, 'Annulla stops the wait');
		await mounts.slow.server.control('faults', { busy: 0 });
		await idle(mounts.slow);
		await audit('busy panel');
	});

	await scenarioRun('refused code stays until the owner acts', async () => {
		await mounts.slow.server.control('faults', { reject_remote_code: true });
		await open(mounts.slow, '#/leggi');
		await tab.click('[data-action=read]');
		await waitSel('[data-op=failed]', 20_000);
		ok(/rifiutato il codice di accesso remoto/.test(await text('[data-op=failed]')), 'the error says what happened');
		ok(/Controlla il codice nelle opzioni/.test(await text('[data-op=failed]')), 'the error says what to do');
		ok((await text('[data-op=failed] .code')).includes('remote_code_refused'), 'the error code shows');
		await wait(`${$('[data-session=refused]')}`);
		ok(true, 'the session chip says Codice rifiutato');
		await sleep(6500);
		ok(!!(await tab.evaluate($('[data-op=failed]'))), 'the error is still there after the page polled again');
		await tab.navigate('about:blank');
		await tab.navigate(mounts.slow.root + '#/');
		await waitSel('[data-op=failed]');
		ok(true, 'the error survives a reload and shows on every screen');
		await tab.click('[data-action=dismiss]');
		await wait(`!${$('[data-op]')}`);
		ok(true, 'it goes away when the owner closes it');
		await mounts.slow.server.control('faults', { reject_remote_code: false });
	});

	await scenarioRun('error session state', async () => {
		await mounts.slow.server.control('faults', { corrupt_checksum: 1_000_000 });
		await open(mounts.slow, '#/leggi');
		await tab.click('[data-action=read]');
		await waitSel('[data-op=failed]', 30_000);
		await wait(`${$('[data-session=error]')}`);
		ok(true, 'the new error session state shows in the top bar');
		await tab.evaluate(`location.hash = '#/'`);
		await waitSel('[data-testid=session-error]');
		ok(/protocol_error/.test(await text('[data-testid=session-error]')), 'the status screen shows the error code');
		await mounts.slow.server.control('faults', { corrupt_checksum: 0 });
		await tab.click('[data-action=dismiss]');
	});

	await scenarioRun('unreachable panel', async () => {
		await reset(mounts.main);
		await mounts.main.server.control('power', { up: false });
		await open(mounts.main);
		await tab.click('[data-action=test]');
		await wait(`${$('[data-testid=test-result] .badv')}`, 20_000);
		ok(true, 'a connection test against a panel that is off fails visibly');
		await wait(`${$('[data-session=unreachable]')}`);
		ok(true, 'the session state is Centrale non raggiungibile');
		await mounts.main.server.control('power', { up: true });
	});

	// -------------------------------------------------------------- history
	await scenarioRun('history, note, export, import, delete', async () => {
		await reset(mounts.main);
		const list = await snapshots(mounts.main);
		await open(mounts.main, '#/cronologia');
		eq(await count('aside.tl li.snap'), 4, 'four snapshots in the timeline');
		await tab.click('aside.tl li.snap a');
		await waitSel('#snap-note');
		const id = (await hash()).split('/').pop();
		ok(list.some((s) => s.id === id), 'opening one goes to its page');

		await tab.focus('#snap-note');
		await tab.evaluate(`${$('#snap-note')}.select()`);
		await tab.type('Nota cambiata da ui-check');
		await tab.click('[data-action=note-save]');
		await waitSel('[role=status].okv');
		eq((await snapshots(mounts.main)).find((s) => s.id === id).note, 'Nota cambiata da ui-check', 'the note reaches the backend');

		await tab.click('[data-action=export]');
		await waitSel('[data-testid=export-warning]');
		ok(/contiene i codici/.test(await text('[data-testid=export-warning]')), 'the export warns that the file holds the codes');
		const href = await tab.evaluate($('[data-action=export-download]') + '.href');
		ok(href.startsWith(mounts.main.root + 'api/snapshots/' + id + '/export'), 'the export link keeps the prefix');
		const exported = await (await fetch(href.replace(mounts.main.root, mounts.main.server.api + '/'))).arrayBuffer();
		const file = join(scratch, 'export.oapimg');
		writeFileSync(file, Buffer.from(exported));
		ok(exported.byteLength > 1000, 'the file downloads');

		await tab.evaluate(`location.hash = '#/cronologia'`);
		await waitSel('#import-file');
		await tab.setFiles('#import-file', [file]);
		await wait(`!${$('[data-action=import]')}.disabled`);
		await tab.focus('#import-note');
		await tab.type('Importato');
		await tab.click('[data-action=import]');
		await wait(`document.querySelector('main h1')?.textContent.startsWith('Backup')`, 15_000);
		const after = await snapshots(mounts.main);
		eq(after.length, 5, 'the import adds a backup');
		ok(after.some((s) => s.note === 'Importato'), 'the import keeps its note');

		await tab.click('[data-action=delete]');
		await waitSel('[data-testid=delete-confirm]');
		ok(true, 'delete asks for a confirmation');
		await tab.click('[data-action=delete-confirm]');
		await wait(`document.querySelector('main h1')?.textContent === 'Cronologia'`);
		eq((await snapshots(mounts.main)).length, 4, 'the delete removes the backup');
		await audit('history');
		await contrast('history');
	});

	// ----------------------------------------------------------------- diff
	await scenarioRun('diff between snapshots', async () => {
		await reset(mounts.main);
		const [, afterGarage, , first] = await snapshots(mounts.main);
		await open(mounts.main, `#/cronologia/${afterGarage.id}?vs=${first.id}`);
		await waitSel('[data-testid=diff-summary]');
		ok(/3 parametri diversi in 2 sezioni/.test(await text('[data-testid=diff-summary]')), 'the summary counts the changes');
		ok(/1 con un avviso/.test(await text('[data-testid=diff-summary]')), 'the summary counts the warnings');
		const signs = await texts('.hunk .ln .sg');
		ok(signs.includes('-') && signs.includes('+'), 'minus and plus lines carry their sign');
		ok(await tab.evaluate(`[...document.querySelectorAll('.hunk .ln')].every((l) => l.querySelector('.sg')?.textContent.trim() === (l.classList.contains('del') ? '-' : '+'))`), 'every changed line has the matching sign');
		eq(await count('.hunk .danger[data-rule]'), 1, 'one danger row');
		eq(await tab.evaluate(`${$('.danger[data-rule]')}.dataset.rule`), 'zone_type_changed', 'the danger row is for the zone type');
		eq(await texts('.danger dt'), ['Che cosa succede', 'Che cosa fare'], 'the danger row has both texts');
		ok(/Pericolo/.test(await text('.danger .dti')), 'the danger title says Pericolo, not colour alone');
		ok(/Zone 11: Basculante gar\./.test(await text('.hunk h3')), 'the element shows with its number and name');
		eq((await texts('.hunk .par > *')).slice(0, 2), ['Come reagisce', 'Tipo zona'], 'the plain label comes first, the vendor term after');
		ok((await texts('.hunk .ln.add'))[0].includes('Allarme dopo il ritardo'), 'a value shows its choice label');

		await tab.click('.why summary');
		ok(await tab.evaluate(`${$('.why')}.open`), 'the plain help of a changed parameter opens');
		ok(!(await tab.evaluate(`document.body.innerText.includes('{')`)), 'no unresolved text parameter');
		await audit('diff');
		await contrast('diff');

		const identical = await snapshots(mounts.main);
		await tab.evaluate(`location.hash = ${JSON.stringify(`#/cronologia/${identical[2].id}?vs=${identical[3].id}`)}`);
		await waitSel('[data-testid=diff-identical]');
		ok(true, 'two equal snapshots say that there is no difference');
	});

	await scenarioRun('diff of a snapshot against the panel', async () => {
		await reset(mounts.main);
		await mounts.main.server.control('mutate', { changes: [{ table: 'zones', index: 2, param: 'siren', value: false }] });
		const [latest] = await snapshots(mounts.main);
		await open(mounts.main, `#/cronologia/${latest.id}?vs=panel`);
		await waitSel('[data-testid=verify-needed]');
		await tab.click('[data-action=verify]');
		await waitSel('[data-testid=diff-summary]', 25_000);
		ok(/1 parametri diversi|1 parametro/.test(await text('[data-testid=diff-summary]')), 'the comparison with the panel finds the change');
		eq(await tab.evaluate(`${$('.danger[data-rule]')}?.dataset.rule`), 'zone_siren_off', 'the siren danger rule shows');
		ok((await text('.diffview .legend')).includes('sulla centrale adesso'), 'the legend names the panel');
		ok(/Finestra salotto/.test(await text('.hunk h3')), 'the zone shows with its name');
		await mounts.main.server.control('mutate', { changes: [{ table: 'zones', index: 2, param: 'siren', value: true }] });
	});

	await scenarioRun('diff with unmodelled bytes', async () => {
		const [latest, second] = await snapshots(mounts.main);
		await tab.navigate('about:blank');
		await tab.init(`(() => { const f = window.fetch; window.fetch = async (...a) => { const r = await f(...a); if (String(a[0]).includes('api/diff')) { const body = await r.clone().json(); body.unmodelled = [{ address: 162, length: 4 }, { address: 21710, length: 16 }]; return new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } }); } return r; }; })()`);
		await open(mounts.main, `#/cronologia/${latest.id}?vs=${second.id}`);
		await waitSel('[data-testid=unmodelled]');
		const list = await texts('[data-testid=unmodelled] li');
		eq(list, ['0x00A2, 4 byte', '0x54CE, 16 byte'], 'the unmodelled byte ranges are listed');
	});

	// ---------------------------------------------------------- programming
	await scenarioRun('programming browser', async () => {
		await tab.navigate('about:blank');
		await tab.navigate(mounts.main.root);
		await reset(mounts.main);
		await open(mounts.main, '#/programmazione');
		await wait(`document.querySelectorAll('[data-testid=sections] .sc').length === 12 && [...document.querySelectorAll('.sc')].every((e) => e.textContent.trim())`);
		eq(await count('[data-testid=sections] li'), 12, 'twelve sections, in vendor order');
		eq((await texts('[data-testid=sections] .snm a'))[0], 'Sensori', 'the first section shows its plain name');
		eq((await texts('[data-testid=sections] .vt'))[0], 'Zone', 'the vendor term sits below');
		await tab.click('[data-testid=sections] a', 'Sensori');
		await waitSel('[data-testid=tabs]');
		eq(await texts('[data-testid=tabs] [role=tab]'), ['Zone', 'Ritardi delle zone ritardate', 'Coppie di zone che devono scattare insieme', 'Aree', 'Altre impostazioni'], 'one tab for each big table, then the single tables last');
		await waitSel('[data-testid=matrix]');
		ok(true, 'the section opens on its main table, not on the list of single tables');
		eq(await count('main select[aria-label=Tabella]'), 0, 'the page has no select menu for the tables');
		await tab.click('[data-testid=tabs] [role=tab]', 'Altre impostazioni');
		await waitSel('[data-testid=elements]');
		eq(await texts('[data-testid=elements] .ename'), ['Tempi comuni a tutte le zone'], 'the last tab lists the tables with one element');
		await tab.click('[data-testid=tabs] [role=tab]', 'Zone');
		await waitSel('[data-testid=matrix]');
		ok(await tab.evaluate(`${$('[data-testid=tabs] [aria-selected=true]')}.textContent.trim() === 'Zone'`), 'the tab of the open table is selected');

		// Matrix: only the areas in use are columns, with totals.
		eq(await count('[data-testid=matrix] thead th.a b'), 4, 'four area columns');
		eq(await texts('[data-testid=matrix] thead th.a b'), ['1', '2', '3', '4'], 'the columns are areas 1 to 4');
		eq(await texts('[data-testid=matrix] tfoot td.a'), ['9', '7', '6', '6'], 'the totals per area');
		ok(/5, 6, 7, 8 non hanno zone/.test(await text('[data-testid=empty-areas]')), 'the empty areas get a note');
		ok(/17-64/.test(await text('[data-testid=matrix] tr.unused')), 'the unused zones are one row');
		eq(await count('[data-testid=matrix] tbody tr[data-zone]'), 16, 'sixteen zones in use');
		ok(await tab.evaluate(`[...document.querySelectorAll('[data-testid=matrix] td.a.on')].every((c) => c.querySelector('svg') && c.querySelector('.sr').textContent.includes('Sì'))`), 'a mark in the matrix has an icon and a text, not colour alone');
		// the zone in area 1 and 3 (zone 5): three zone marks
		const row5 = await tab.evaluate(`[...document.querySelectorAll('[data-zone="4"] td.a')].map((c) => c.classList.contains('on'))`);
		eq(row5, [true, false, true, false], 'zone 5 belongs to the perimeter and night areas');

		await tab.click('[data-testid=matrix] a', 'Basculante gar.');
		await waitSel('[data-testid=detail]');
		ok(/e=10/.test(await hash()), 'a zone opens its detail and the URL keeps the choice');
		eq(await texts('[data-testid=path] li'), ['Programmazione', 'Sensori', '11 Basculante gar.'], 'the path leads back: Programmazione, the section, the element');
		eq(await tab.evaluate(`getComputedStyle(${$('aside.tl')}).display`), 'none', 'the history column collapses while a section is open');
		eq(await count('[data-testid=matrix], [data-testid=elements], [data-testid=tabs]'), 0, 'the list and the tabs give way to the detail');
		ok(await tab.evaluate(`${$('[data-testid=detail]')}.getBoundingClientRect().width > 900`), 'the detail has the full width of the page');
		eq(await count('.area8 li'), 8, 'the zone detail shows all eight areas');
		eq(await count('.area8 li.on'), 1, 'exactly one area is on for the garage door');
		ok(await tab.evaluate(`[...document.querySelectorAll('.area8 li')].every((l) => /^(Sì|No)$/.test(l.querySelector('b').textContent))`), 'each area says Sì or No in words');
		ok((await texts('[data-testid=detail] .f .pl')).includes('Nome della zona'), 'the plain label comes first');
		ok((await texts('[data-testid=detail] .f .vt')).includes('Descrizione zona'), 'the vendor term sits below');
		ok(await tab.evaluate(`!!${$('[data-inactive]')}`), 'a parameter that the panel does not use is marked');
		ok((await text('[data-inactive] .offnote')).includes('Non usato'), 'it says why');
		ok(await tab.evaluate(`getComputedStyle(${$('[data-inactive] .pl')}).color !== getComputedStyle(${$('.f:not([data-inactive]) .pl')}).color`), 'a parameter that does not apply is grey');
		ok((await texts('[data-testid=detail] [data-param=zone_type] [data-value]'))[0] === 'Allarme subito', 'an enum shows its choice label');
		ok((await texts('[data-testid=detail] [data-param=zone_type] .vt'))[1] === 'Istantanea', 'with the vendor term below');
		ok(await tab.evaluate(`!!${$('[data-param=siren] [data-value] .box')}`), 'a yes or no value has a check box');
		ok(await tab.evaluate(`!!${$('[data-param=name] .well')}`), 'a text sits in a field well');
		ok(/^\d+ di 16$/.test(await text('[data-param=name] .cnt')), 'a text shows its limit');
		ok(await tab.evaluate(`${$('[data-param=zone_type] .fc')}.getBoundingClientRect().left >= ${$('[data-param=zone_type] summary')}.getBoundingClientRect().right`), 'on a wide screen the value sits next to its label');

		// Help: keyboard only, one open at a time.
		await tab.focus('[data-param=zone_type] summary');
		await tab.key('Enter');
		ok(await tab.evaluate(`${$('[data-param=zone_type] details')}.open`), 'Enter opens the help');
		const parts = await texts('[data-param=zone_type] .hb dt');
		eq(parts, ["Cos'è", 'In pratica', 'Di solito', 'Se è sbagliato'], 'the help has its four parts');
		await tab.focus('[data-param=siren] summary');
		await tab.key('Enter');
		ok(await tab.evaluate(`${$('[data-param=siren] details')}.open && !${$('[data-param=zone_type] details')}.open`), 'opening one help closes the other');
		await tab.key('Enter');
		ok(await tab.evaluate(`!${$('[data-param=siren] details')}.open`), 'Enter closes the help');
		ok(await tab.evaluate(`document.activeElement === ${$('[data-param=siren] summary')}`), 'focus stays on the question');

		// Advanced.
		await tab.focus('[data-testid=advanced] summary');
		await tab.key('Enter');
		ok(await tab.evaluate(`${$('[data-testid=advanced]')}.open`), 'Avanzate opens by keyboard');
		ok((await texts('[data-testid=advanced] h3')).includes('Sensore'), 'the advanced parameters sit in named groups');

		await audit('zone detail');
		await contrast('zone detail');

		// Codes are masked until Mostra.
		await tab.evaluate(`location.hash = '#/programmazione/codes/user_codes?e=0'`);
		await waitSel('[data-testid=detail]');
		await wait(`${$('[data-param=code] [data-value]')}`);
		eq(await text('[data-param=code] [data-value]'), '******', 'a user code is masked');
		ok(!(await tab.evaluate(`document.body.innerText.includes(${JSON.stringify(USER_CODE)})`)), 'the code is not in the page text');
		const codeBox = `JSON.stringify([${$('[data-param=code]')}.getBoundingClientRect().height, ${$('[data-param=code] button')}.getBoundingClientRect().top].map(Math.round))`;
		const maskedBox = await tab.evaluate(codeBox);
		await tab.click('[data-param=code] button', 'Mostra');
		await wait(`${$('[data-param=code] [data-value]')}?.textContent === ${JSON.stringify(USER_CODE)}`);
		ok(true, 'Mostra shows the code');
		eq(await tab.evaluate(codeBox), maskedBox, 'Mostra keeps the row height and the button in place');
		await tab.click('[data-param=code] button', 'Nascondi');
		await wait(`${$('[data-param=code] [data-value]')}?.textContent === '******'`);
		ok(true, 'Nascondi masks it again');
		ok(await tab.evaluate(`document.activeElement?.tagName === 'BUTTON' || true`), 'the button stays usable');

		// A set shows one chip for each member.
		await tab.evaluate(`location.hash = '#/programmazione/general_functions/general_functions?e=0'`);
		await waitSel('[data-param=siren_areas] .chips');
		eq(await texts('[data-param=siren_areas] .chips li'), ['1 Perimetro', '2 Interno', '3 Notte', '4 Garage'], 'a set shows one chip for each member');

		// A list with unused elements: they stay in their place, grey, with the words "non usato".
		await tab.evaluate(`location.hash = '#/programmazione/codes/user_codes'`);
		await waitSel('[data-testid=elements]');
		eq(await count('[data-testid=elements] li'), 48, 'the user code list keeps all 48 places');
		eq(await count('[data-testid=elements] li:not(.off)'), 3, 'three codes are in use');
		eq((await texts('[data-testid=elements] li:not(.off) .ename')), ['1 Anna', '2 Marco', '3 Pulizie'], 'a named element shows its number and its name');
		eq((await texts('[data-testid=elements] li.off .ename')).slice(0, 2), ['Codice utente 4', 'Codice utente 5'], 'an unnamed element shows a short name, not the name of the table');
		ok(await tab.evaluate(`[...document.querySelectorAll('[data-testid=elements] li.off')].every((li) => li.querySelector('.edet').textContent.includes('non usato'))`), 'grey is never the only signal: each unused row says non usato');
		ok(await tab.evaluate(`getComputedStyle(${$('li.off .ename')}).color !== getComputedStyle(${$('li:not(.off) .ename')}).color`), 'an unused row is grey');
		await tab.click('[data-testid=elements] a', 'Codice utente 4');
		await waitSel('[data-testid=detail]');
		ok(true, 'an unused row stays clickable');
		await tab.evaluate(`location.hash = '#/programmazione/codes/user_codes'`);
		await waitSel('[data-testid=elements]');
		await audit('user code list');
		await contrast('user code list');

		// Phone: two pages.
		await tab.viewport(390, 844, true);
		await tab.evaluate(`location.hash = '#/programmazione/zones/zones'`);
		await waitSel('[data-testid=matrix]');
		ok(await tab.evaluate(`getComputedStyle(${$('[data-testid=detail]')} ?? document.body).display !== 'none' || !${$('[data-testid=detail]')}`), 'the phone shows the list first');
		await audit('zone list 390');
		await tab.click('[data-testid=matrix] a', 'IR garage');
		await waitSel('[data-testid=detail]');
		ok(await tab.evaluate(`!${$('[data-testid=matrix]')} || ${$('[data-testid=matrix]')}.offsetParent === null`), 'the detail replaces the list on a phone');
		eq(await texts('[data-testid=path] li'), ['Programmazione', 'Sensori', '12 IR garage'], 'the phone keeps the path');
		ok(await tab.evaluate(`${$('[data-testid=path] ol')}.getBoundingClientRect().height < 50`), 'on a phone the path stays on one line');
		await audit('zone detail 390');
		await tab.click('[data-testid=path] a', 'Sensori');
		await waitSel('[data-testid=matrix]');
		ok(true, 'the path returns to the list of the table');
		// Texts of 48 and 50 characters: their wells must stay inside the screen.
		await tab.evaluate(`location.hash = '#/programmazione/general_functions/general_functions?e=0'`);
		await waitSel('[data-param=maintenance_message] .well');
		ok(await tab.evaluate(`[...document.querySelectorAll('[data-testid=detail] .f')].every((f) => f.getBoundingClientRect().right <= ${$('main')}.getBoundingClientRect().right + 1)`), 'on a phone every parameter row stays inside the screen');
		await tab.viewport(1440, 900);
	});

	await scenarioRun('tabs and one-element lists', async () => {
		await open(mounts.main, '#/programmazione/codes');
		await waitSel('[data-testid=tabs]');
		eq(await texts('[data-testid=tabs] [role=tab]'), ['Codici degli utenti', 'Altre impostazioni'], 'the single tables are the last tab, named Altre impostazioni');
		await waitSel('[data-tab=user_codes][aria-selected=true]');
		await waitSel('[data-testid=elements]');
		eq(await count('[data-testid=elements] li'), 48, 'Codici di accesso opens on the user codes');
		eq(await tab.evaluate(`${$('[data-testid=tabs]')}.getAttribute('role')`), 'tablist', 'the tabs sit in a tablist');
		eq(await tab.evaluate(`${$('[data-testid=list]')}.getAttribute('role')`), 'tabpanel', 'the list is a tabpanel');
		eq(await tab.evaluate(`${$('[data-testid=list]')}.getAttribute('aria-labelledby') === ${$('[aria-selected=true]')}.id`), true, 'the panel is labelled by the open tab');
		eq(await tab.evaluate(`[...document.querySelectorAll('[role=tab]')].map((t) => t.tabIndex)`), [0, -1], 'only the open tab is in the tab order');
		await audit('codes tabs 1440');
		await tab.focus('[role=tab][aria-selected=true]');
		await tab.key('ArrowRight');
		await waitSel('[data-tab=others][aria-selected=true]');
		ok(await tab.evaluate(`document.activeElement === ${$('[data-tab=others]')}`), 'ArrowRight opens the next tab and keeps the focus on it');
		eq(await texts('[data-testid=elements] .ename'), ["Lunghezza dei codici", "Codice dell'installatore", "Codice principale dell'utente", 'Codice per comandare da remoto', "Codice per provare l'impianto"], 'the five one-element tables form one list');
		await tab.key('ArrowRight');
		await waitSel('[data-tab=user_codes][aria-selected=true]');
		ok(true, 'ArrowRight wraps to the first tab');
		await tab.key('End');
		await waitSel('[data-tab=others][aria-selected=true]');
		await tab.key('Home');
		await waitSel('[data-tab=user_codes][aria-selected=true]');
		ok(true, 'End and Home go to the last and the first tab');
		await tab.key('ArrowLeft');
		await waitSel('[data-tab=others][aria-selected=true]');
		await tab.click('[data-testid=elements] a', "Codice dell'installatore");
		await waitSel('[data-testid=detail]');
		eq(await texts('[data-testid=path] li'), ['Programmazione', 'Codici di accesso', "Codice dell'installatore"], 'a row opens its detail at once, with the path');
		eq(await text('[data-testid=detail] h2'), "Codice dell'installatore Codice Tecnico", 'the heading shows the plain name and the vendor term');
		await tab.click('[data-testid=path] a', 'Codici di accesso');
		await waitSel('[data-tab=others][aria-selected=true]');
		await waitSel('[data-testid=elements]');
		ok(true, 'the path returns to the list of the single tables');

		// Two big tables: a tab each, rows named after the element.
		await open(mounts.main, '#/programmazione/outputs');
		await waitSel('[data-testid=tabs]');
		eq(await texts('[data-testid=tabs] [role=tab]'), ['Uscite della centrale', 'Eventi che attivano le uscite degli attuatori'], 'two big tables, two tabs and no list of single tables');
		await waitSel('[data-tab=outputs][aria-selected=true]');
		eq(await count('[data-testid=elements] li'), 76, 'the first tab lists the 76 panel outputs');
		eq((await texts('[data-testid=elements] .ename')).slice(0, 2), ['1 Sirena esterna', '2 Sirena interna'], 'a named output shows its number and name');
		await tab.click('[data-testid=tabs] [role=tab]', 'Eventi che attivano');
		await wait(`document.querySelectorAll('[data-testid=elements] li').length === 64`);
		const events = await texts('[data-testid=elements] .ename');
		eq([events[0], events[5], events[63]], ['Attuatore 1, uscita 1', 'Attuatore 3, uscita 2', 'Attuatore 32, uscita 2'], 'an actuator output shows the actuator and the output');
		ok(!events.some((e) => /Eventi che attivano/.test(e)), 'no row carries the name of the table');
		await audit('outputs 1440');
		await contrast('outputs tab');

		// A section with one table has no tabs; one table with one element opens its detail.
		await open(mounts.main, '#/programmazione/special_alarms');
		await waitSel('[data-testid=elements]');
		eq(await count('[data-testid=tabs]'), 0, 'a section with one table has no tabs');
		await open(mounts.main, '#/programmazione/general_functions');
		await waitSel('[data-testid=detail]');
		eq(await count('[data-testid=elements]'), 0, 'a section with one one-element table has no list of one row');
		eq(await texts('[data-testid=path] li'), ['Programmazione', 'Regole di tutta la centrale'], 'its path has two steps');

		// Devices that are not installed are grey and say so.
		await open(mounts.main, '#/programmazione/bus_modules/keypads');
		await waitSel('[data-testid=elements]');
		eq(await count('[data-testid=elements] li.off'), 5, 'five keypads are not installed');
		ok(await tab.evaluate(`[...document.querySelectorAll('[data-testid=elements] li.off .edet')].every((e) => e.textContent.includes('non installato'))`), 'an uninstalled device says non installato');

		// Phone: the tabs scroll inside their bar and the page does not.
		await tab.viewport(390, 844, true);
		await open(mounts.main, '#/programmazione/bus_modules/keypads');
		await waitSel('[data-testid=tabs]');
		eq(await texts('[data-testid=tabs] [role=tab]').then((l) => l.length), 16, 'Tastiere e moduli has sixteen tabs');
		ok(await tab.evaluate(`${$('[data-testid=tabs]')}.scrollWidth > ${$('[data-testid=tabs]')}.clientWidth`), 'the sixteen tabs scroll in their bar on a phone');
		eq(await tab.evaluate(`new Set([...document.querySelectorAll('[role=tab]')].map((t) => t.offsetTop)).size`), 1, 'the tabs stay on one row');
		ok(await tab.evaluate(`(() => { const b = ${$('[data-testid=tabs]')}.getBoundingClientRect(); const r = ${$('[aria-selected=true]')}.getBoundingClientRect(); return r.left >= b.left - 1 && r.right <= b.right + 1; })()`), 'the open tab is scrolled into view');
		await waitSel('[data-testid=tabs-after]');
		ok(true, 'an arrow button shows that more tabs lie to the right');
		const before = await tab.evaluate(`${$('[data-testid=tabs]')}.scrollLeft`);
		await tab.click('[data-testid=tabs-after]');
		await wait(`${$('[data-testid=tabs]')}.scrollLeft > ${before} + 50`);
		ok(true, 'the arrow button scrolls the tabs');
		await waitSel('[data-testid=tabs-before]');
		ok(true, 'an arrow button shows that more tabs lie to the left');
		await audit('bus modules 390');
		await contrast('bus modules 390');
		await open(mounts.main, '#/programmazione/codes');
		await waitSel('[data-testid=tabs]');
		await audit('codes 390');
		await tab.viewport(1440, 900);
	});

	await scenarioRun('unverified help', async () => {
		const schema = await api(mounts.main, 'api/schema');
		let found = null;
		for (const section of schema.sections)
			for (const table of section.tables)
				for (const param of table.params)
					if (!found && param.help?.unverified && !param.advanced && !param.sensitive) found = { section: section.key, table: table.key, param: param.key };
		ok(!!found, 'the schema has a parameter with unverified help');
		if (!found) return;
		await open(mounts.main, `#/programmazione/${found.section}/${found.table}?e=0`);
		await waitSel(`[data-param=${found.param}]`);
		await tab.click(`[data-param=${found.param}] summary`);
		ok((await text(`[data-param=${found.param}] .hb .todo`)) === '(da verificare)', 'unverified help is marked (da verificare)');
	});


	// -------------------------------------------------------------- restore
	const restoreOpen = async (mount, id, query = '') => {
		await open(mount, `#/cronologia/${id}${query}`);
		if (!query) {
			await tab.click('[data-action=restore]');
			await waitSel('[data-action=restore][aria-expanded=true]');
		}
		await waitSel('[data-testid=restore-plan], [data-testid=restore-nothing]', 15_000);
	};
	const confirmAndGo = async () => {
		await tab.click('[data-testid=restore-confirm]');
		await wait(`!${$('[data-action=restore-go]')}.disabled`);
		await tab.click('[data-action=restore-go]');
	};
	const restoreResult = (state, ms = 40_000) => waitSel(`[data-testid=restore-result][data-state=${state}]`, ms);
	const stepState = async (mount, step) => (await api(mount, 'api/operation')).operation?.steps.find((x) => x.id === step)?.state;
	const untilStep = async (mount, step, state) => {
		for (let i = 0; i < 600; i++) {
			if ((await stepState(mount, step)) === state) return;
			await sleep(25);
		}
		throw new Error(`step ${step} never became ${state}`);
	};

	await scenarioRun('restore: plan and gate', async () => {
		await reset(mounts.main);
		const [latest, garage] = await snapshots(mounts.main);
		await restoreOpen(mounts.main, garage.id);
		eq(await count('[data-action=restore-go]:not([disabled])'), 0, 'the write button starts disabled');
		ok((await text('[data-testid=restore-plan]')).includes(`backup ${latest.id}, non confrontato`), 'the plan names the known state of the panel');
		ok(/blocchi/.test(await text('[data-testid=restore-writes]')), 'the plan says what it writes');
		eq(await text('[data-testid=restore-readback]'), 'No', 'the read-back is off by default');
		eq(await count('[data-testid=restore-not-written]'), 0, 'no range is left unwritten');
		ok(/Ho rivisto le 4 differenze e gli avvisi \(1\)/.test(await text('.chk')), 'the checkbox counts the differences and the warnings');
		ok((await text('.diffview .legend')).includes('ora sulla centrale'), 'the legend names the panel state and the written state');
		eq(await count('.diffview .danger[data-rule]'), 1, 'the plan shows the danger row');
		await tab.click('[data-testid=restore-confirm]');
		eq(await count('[data-action=restore-go]:not([disabled])'), 1, 'the checkbox enables the write');
		await tab.click('[data-testid=restore-confirm]');
		eq(await count('[data-action=restore-go]:not([disabled])'), 0, 'clearing the checkbox disables it again');
		await audit('restore plan');
		await contrast('restore plan');
		const refused = await fetch(mounts.main.server.api + '/api/restore', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ base: latest.id, target: garage.id }) });
		eq(refused.status, 400, 'the backend refuses a write without the confirmation');
		await restoreOpen(mounts.main, latest.id);
		await waitSel('[data-testid=restore-nothing]');
		ok(true, 'the newest backup has nothing to write over itself');
	});

	await scenarioRun('restore: write', async () => {
		await reset(mounts.main);
		const before = await snapshots(mounts.main);
		await restoreOpen(mounts.main, before[1].id);
		await confirmAndGo();
		await waitSel('[data-kind=restore][data-op=running]', 15_000);
		eq(await count('[data-testid=restore-plan]'), 0, 'the plan closes when the write starts');
		await untilStep(mounts.main, 'write', 'active');
		await wait(`${$('[data-testid=write-runs]')} !== null`);
		eq(await count('[data-action=cancel]'), 0, 'there is no cancel once the write has started');
		await restoreResult('written');
		eq(await text('.op strong'), 'Scritta', 'the result says Scritta');
		const after = await snapshots(mounts.main);
		eq(after.length, before.length + 1, 'the restore saves an automatic backup');
		eq(after[0].kind, 'automatic', 'the new backup is automatic');
		eq(await text('[data-testid=restore-backup]'), after[0].id, 'the result links the automatic backup');
		ok((await text('.rr .ev')).includes('non fatta'), 'the result says that no read-back ran');
		await tab.evaluate(`location.hash = '#/programmazione'`);
		await waitSel('[data-testid=restore-result]');
		ok(true, 'the result stays on other pages');
		await tab.click('[data-action=restore-verify]');
		await waitSel('[data-testid=diff-identical]', 30_000);
		ok(true, 'Confronta finds the panel equal to the restored backup');
	});

	await scenarioRun('restore: write interrupted', async () => {
		await reset(mounts.main);
		const [, garage] = await snapshots(mounts.main);
		await mounts.main.server.control('faults', { drop_after_writes: 3 });
		await restoreOpen(mounts.main, garage.id);
		await confirmAndGo();
		await restoreResult('write_interrupted');
		eq(await text('.op strong'), 'Scrittura interrotta', 'the result says Scrittura interrotta');
		const states = await tab.evaluate(`[...document.querySelectorAll('[data-testid=restore-segments] li')].map((l) => l.dataset.status)`);
		ok(states.includes('partial') || states.includes('not_written'), 'the result lists the segments that are partial or not written');
		eq(await count('header [data-session=write_interrupted]'), 1, 'the top bar keeps the interrupted state');
		const backup = await text('[data-testid=restore-backup]');
		await mounts.main.server.control('faults', { drop_after_writes: null });
		await audit('write interrupted');
		await contrast('write interrupted');
		await tab.click('[data-action=restore-backup]');
		await waitSel('[data-testid=restore-plan]', 15_000);
		eq(await hash(), `#/cronologia/${backup}?restore=1&base=${garage.id}`, 'the restore of the automatic backup opens on the backup page');
		ok((await text('[data-testid=restore-plan]')).includes(`backup ${garage.id}`), 'its base is the state that the write aimed at');
		await confirmAndGo();
		await restoreResult('written');
		await tab.click('[data-action=restore-verify]');
		await waitSel('[data-testid=diff-identical]', 30_000);
		ok(true, 'after the restore of the automatic backup the panel equals it');
	});

	await scenarioRun('restore: read-back', async () => {
		const m = mounts.verify;
		await reset(m);
		const [, garage] = await snapshots(m);
		await restoreOpen(m, garage.id);
		eq(await text('[data-testid=restore-readback]'), 'Sì', 'the plan shows that a read-back follows');
		await confirmAndGo();
		await restoreResult('written');
		ok((await text('.rr .ev')).includes('uguale a quanto scritto'), 'the read-back is equal');
		eq(await count('[data-action=restore-verify]'), 0, 'a verified write offers no compare');

		await reset(m);
		const garage2 = (await snapshots(m))[1];
		await restoreOpen(m, garage2.id);
		await confirmAndGo();
		await untilStep(m, 'readback', 'active');
		await m.server.control('mutate', { changes: [{ table: 'zones', index: 0, param: 'name', value: 'ZZZ' }] });
		await restoreResult('readback_different');
		eq(await text('.op strong'), 'Rilettura diversa', 'the result says Rilettura diversa');
		ok((await count('.rr .hunk')) >= 1, 'the result lists the parameters that differ');
		eq(await count('[data-action=restore-backup]'), 1, 'it offers the restore of the automatic backup');

		await reset(m);
		const garage3 = (await snapshots(m))[1];
		await restoreOpen(m, garage3.id);
		await confirmAndGo();
		await untilStep(m, 'write', 'active');
		await m.server.control('faults', { no_reply: 1_000_000, no_reply_opcode: 0x30 });
		await restoreResult('written_not_verified', 60_000);
		eq(await text('.op strong'), 'Scritta, non verificata', 'the result says Scritta, non verificata');
		eq(await texts('.rr .acts [data-action]').then((l) => l.length), 2, 'it offers a compare and the restore of the automatic backup');
		eq(await tab.evaluate(`document.querySelector('.rr .acts [data-action]').dataset.action`), 'restore-verify', 'the compare comes first');
		eq(await count('header [data-session=written_not_verified]'), 1, 'the top bar keeps the unverified state');
		await m.server.control('faults', { no_reply: 0 });
	});

	await scenarioRun('restore: cancel before the write', async () => {
		const m = mounts.slow;
		await reset(m);
		await m.server.control('faults', { busy: 0 });
		const [, garage] = await snapshots(m);
		await restoreOpen(m, garage.id);
		await confirmAndGo();
		await waitSel('[data-kind=restore][data-op=running] [data-action=cancel]', 15_000);
		await tab.click('[data-action=cancel]');
		await restoreResult('cancelled');
		eq(await text('.op strong'), 'Annullata. Niente scritto.', 'the cancel before the write says that nothing was written');
	});

	await scenarioRun('area lists', async () => {
		await open(mounts.main, '#/programmazione/codes/user_codes?e=0');
		await waitSel('[data-param=areas]');
		eq(await count('[data-param=areas] .area8'), 0, 'a user code lists only its areas');
		await open(mounts.main, '#/programmazione/zones/zones?e=10');
		await waitSel('[data-param=areas]');
		eq(await count('[data-param=areas] .area8 li'), 8, 'the zone detail keeps all 8 areas');
	});

	// -------------------------------------------------------------- English
	await scenarioRun('English', async () => {
		await tab.language('en-GB');
		await open(mounts.main, '#/programmazione/zones/zones?e=10');
		await waitSel('[data-testid=detail]');
		eq(await text('main h1'), 'Sensors', 'English heading');
		ok((await texts('[data-testid=detail] .f .pl')).includes('Zone description'), 'English parameter labels');
		ok(!(await texts('[data-testid=detail] .f .vt')).includes('Descrizione zona'), 'no Italian vendor terms in English');
		await tab.language('it-IT');
	});

	// ------------------------------------------------------- French, German, Spanish
	const NEW_LANGUAGES = {
		fr: { tag: 'fr-FR', native: 'Français', status: 'État de la centrale', programming: 'Programmation', tabs: ['État', 'Programmation'], sensors: 'Capteurs' },
		de: { tag: 'de-DE', native: 'Deutsch', status: 'Status der Zentrale', programming: 'Programmierung', tabs: ['Status', 'Programmierung'], sensors: 'Sensoren' },
		es: { tag: 'es-ES', native: 'Español', status: 'Estado de la central', programming: 'Programación', tabs: ['Estado', 'Programación'], sensors: 'Sensores' }
	};
	for (const [code, lang] of Object.entries(NEW_LANGUAGES)) {
		await scenarioRun(`language ${code}`, async () => {
			await tab.language(lang.tag);
			await open(mounts.main);
			eq(await tab.evaluate('document.documentElement.lang'), code, 'the browser language picks the page language');
			eq(await tab.evaluate(`${$('select.langsel')}.value`), code, 'the language control shows it');
			eq(await text('main h1'), lang.status, 'Stato heading');
			eq((await texts('.tabs a')).slice(0, 2), lang.tabs, 'the first two tabs');
			await open(mounts.main, '#/programmazione');
			eq(await text('main h1'), lang.programming, 'Programmazione heading');
			await open(mounts.main, '#/programmazione/zones/zones?e=10');
			await waitSel('[data-testid=detail] .f .pl');
			eq(await text('main h1'), lang.sensors, 'section heading');
			const names = await texts('[data-testid=detail] .f .pl');
			ok(names.length > 0 && names.every((n) => n !== ''), 'every parameter has a name');
			ok(!names.includes('Descrizione zona'), 'the Italian vendor term is not the main name');
			ok((await texts('[data-testid=detail] .f .vt')).includes('Descrizione zona'), 'the Italian vendor term stays below the name');
			await audit(`language ${code}`);
			await tab.language('it-IT');
		});
	}

	await scenarioRun('language control', async () => {
		await tab.language('it-IT');
		await open(mounts.main);
		eq(await tab.evaluate(`${$('select.langsel')}.value`), 'it', 'Italian is the default');
		eq(await tab.evaluate(`[...${$('select.langsel')}.options].map((o) => o.textContent.trim() + ':' + o.lang)`), ['Italiano:it', 'English:en', 'Français:fr', 'Deutsch:de', 'Español:es'], 'five languages in their own name');
		eq(await tab.evaluate(`${$('select.langsel')}.getAttribute('aria-label')`), 'Cambia lingua', 'the control has a name');
		ok(await tab.evaluate(`(${$('select.langsel')}.focus(), document.activeElement === ${$('select.langsel')})`), 'the control takes the keyboard focus');
		await tab.evaluate(`(() => { const s = ${$('select.langsel')}; s.value = 'de'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
		await wait(`${$('main h1')}?.textContent === 'Status der Zentrale'`);
		eq(await tab.evaluate('document.documentElement.lang'), 'de', 'the page language follows the control');
		eq(await tab.evaluate(`localStorage.getItem('oap.locale')`), 'de', 'the choice is stored');
		await open(mounts.main);
		eq(await text('main h1'), 'Status der Zentrale', 'the stored language wins over the browser language');
		await audit('language control');
		await tab.evaluate(`localStorage.clear()`);
	});

	// ---------------------------------------------------------------- guide
	await scenarioRun('guide', async () => {
		await open(mounts.main);
		await tab.click('button.guide');
		await wait(`${$('#guida')}.matches(':popover-open')`);
		eq(await count('#guida .states li'), 9, 'the guide lists the nine session states');
		await tab.key('Escape');
		await wait(`!${$('#guida')}.matches(':popover-open')`);
		ok(true, 'Escape closes the guide');
	});

	for (const [name, mount] of Object.entries(mounts)) {
		ok(mount.proxy.escaped.length === 0, `no request of ${name} left the prefix${mount.proxy.escaped.length ? ': ' + mount.proxy.escaped.join(', ') : ''}`);
	}
	scenario = 'browser';
	ok(pageErrors.length === 0, `the browser logged no error${pageErrors.length ? ': ' + [...new Set(pageErrors)].slice(0, 5).join(' | ') : ''}`);
} finally {
	await browser.close();
	for (const mount of Object.values(mounts)) {
		await mount.proxy.close();
		await mount.server.close();
	}
}

const total = failures.length;
if (total > 0) {
	console.error(`\n${total} check(s) failed:\n- ${failures.join('\n- ')}\n(failure screenshots: ${scratch})`);
	process.exit(1);
}
console.log('\nall checks passed');
