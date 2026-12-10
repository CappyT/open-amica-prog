import { describeWhen, interpolate } from './format.ts';
import { en, type Key } from './i18n/en.ts';
import { de } from './i18n/de.ts';
import { es } from './i18n/es.ts';
import { fr } from './i18n/fr.ts';
import { it } from './i18n/it.ts';
import { prefs } from './prefs.svelte.ts';

export type { Key };

const dictionaries = { it, en, fr, de, es };

/** Looks up a text in the language of the page. It reads the language, so a template that calls it updates. */
export function t(key: Key, params?: Record<string, string | number>): string {
	return interpolate(dictionaries[prefs.locale][key] ?? en[key], params);
}

/** A UTC instant as "today at 10:42" or "2 Nov 2026, 17:51". With capital true it starts a sentence. */
export function when(iso: string, capital = false, nowIso = new Date().toISOString()): string {
	const w = describeWhen(iso, nowIso, prefs.locale);
	return w.kind === 'today' ? t(capital ? 'when.todayCap' : 'when.today', { time: w.time }) : w.text;
}
