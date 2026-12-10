import { describe, expect, it } from 'vitest';
import { LOCALES, type Locale } from '../src/lib/format.ts';
import { helpIn, namesOf } from '../src/lib/schema.ts';
import type { ParamHelp } from '../src/lib/types.ts';
import { loadBackendSchema } from './backendSchema.ts';

const item = { label_it: 'Tipo zona', plain_it: 'Comportamento della zona', label_en: 'Zone type', names: { fr: 'Type de zone', de: 'Zonentyp', es: 'Tipo de zona' } };

describe('namesOf', () => {
	it('shows the plain Italian name above the vendor term in Italian', () => {
		expect(namesOf(item, 'it')).toEqual({ main: 'Comportamento della zona', term: 'Tipo zona' });
	});
	it('shows the English name alone in English', () => {
		expect(namesOf(item, 'en')).toEqual({ main: 'Zone type', term: null });
	});
	it('shows the translated name above the Italian vendor term in French, German and Spanish', () => {
		expect(namesOf(item, 'fr')).toEqual({ main: 'Type de zone', term: 'Tipo zona' });
		expect(namesOf(item, 'de')).toEqual({ main: 'Zonentyp', term: 'Tipo zona' });
		expect(namesOf(item, 'es')).toEqual({ main: 'Tipo de zona', term: 'Tipo zona' });
	});
	it('falls back to the English name when a translation is missing', () => {
		const partial = { ...item, names: { fr: 'Type de zone' } };
		expect(namesOf(partial, 'de')).toEqual({ main: 'Zone type', term: 'Tipo zona' });
		expect(namesOf({ label_it: 'A', label_en: 'B' }, 'es')).toEqual({ main: 'B', term: 'A' });
		expect(namesOf({ ...item, names: { fr: '' } }, 'fr').main).toBe('Zone type');
	});
	it('works for every locale on the real schema', () => {
		const schema = loadBackendSchema();
		if (!schema) return;
		for (const locale of LOCALES as readonly Locale[])
			for (const s of schema.sections) {
				expect(namesOf(s, locale).main.trim(), `${locale} ${s.key}`).not.toBe('');
				for (const t of s.tables) expect(namesOf(t, locale).main.trim(), `${locale} ${t.key}`).not.toBe('');
			}
	});
});

describe('helpIn', () => {
	const part = (what: string) => ({ what });
	const help: ParamHelp = { it: part('it'), en: part('en'), fr: part('fr'), de: {}, es: {}, unverified: false, question: null };
	it('returns the help of the page language', () => {
		expect(helpIn(help, 'fr')).toEqual({ what: 'fr' });
		expect(helpIn(help, 'it')).toEqual({ what: 'it' });
	});
	it('falls back to English when the language has no text', () => {
		expect(helpIn(help, 'de')).toEqual({ what: 'en' });
		expect(helpIn(help, 'es')).toEqual({ what: 'en' });
	});
	it('gives null without help', () => {
		expect(helpIn(null, 'fr')).toBeNull();
	});
});
