// Saves screenshots of Stato and Programmazione at 1440 px and 390 px, light and dark.
// Usage: node scripts/shots.mjs <output directory>
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { launch } from './browser.mjs';
import { serveBuild } from './serve.mjs';

const out = process.argv[2];
if (!out) {
	console.error('usage: node scripts/shots.mjs <output directory>');
	process.exit(2);
}
mkdirSync(out, { recursive: true });

const server = await serveBuild('');
const browser = await launch();
const tab = browser.page;
try {
	await tab.language('it-IT');
	for (const [width, height] of [[1440, 900], [390, 844]]) {
		await tab.viewport(width, height, width < 500);
		for (const scheme of ['light', 'dark']) {
			await tab.colorScheme(scheme);
			for (const [name, route] of [['stato', '#/'], ['programmazione', '#/programmazione'], ['stato-primo-avvio', '#/first'], ['backup', '#/backup']]) {
				await tab.navigate(server.origin + '/');
				if (route === '#/first') {
					await tab.waitFor(`document.querySelector('main h1')`);
					await tab.evaluate(`document.querySelector('.linkbtn').click()`);
				} else {
					await tab.evaluate(`location.hash = ${JSON.stringify(route)}`);
				}
				await tab.waitFor(`document.querySelector('main h1')`);
				await tab.evaluate(`document.fonts.ready.then(() => true)`);
				await tab.screenshot(join(out, `${name}-${width}-${scheme}.png`), { fullPage: true });
			}
		}
	}
} finally {
	await browser.close();
	await server.close();
}
