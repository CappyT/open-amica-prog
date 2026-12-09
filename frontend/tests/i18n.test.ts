import { describe, expect, it } from 'vitest';
import { en } from '../src/lib/i18n/en.ts';
import { it as itDict } from '../src/lib/i18n/it.ts';
import { GUIDE_TERMS } from '../src/lib/guide.ts';
import { ERROR_CODES } from '../src/lib/operation.ts';
import { SESSION, SESSION_STATES } from '../src/lib/session.ts';
import { sectionCounts } from '../src/lib/summary.ts';
import { loadBackendSchema } from './backendSchema.ts';

const dictionaries = { en: en as Record<string, string>, it: itDict as Record<string, string> };
const params = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
const known = (key: string) => key in en;

describe('dictionaries', () => {
	it('have the same keys in it and en', () => {
		expect(Object.keys(itDict).sort()).toEqual(Object.keys(en).sort());
	});
	it('have no empty text', () => {
		for (const [lang, dict] of Object.entries(dictionaries))
			for (const [key, text] of Object.entries(dict)) expect(text.trim(), `${lang} ${key}`).not.toBe('');
	});
	it('use the same parameters in it and en', () => {
		for (const key of Object.keys(en)) expect(params(dictionaries.it[key]!), key).toEqual(params(dictionaries.en[key]!));
	});
	it('hold plain ASCII punctuation only', () => {
		for (const [lang, dict] of Object.entries(dictionaries))
			for (const [key, text] of Object.entries(dict)) expect(text, `${lang} ${key}`).not.toMatch(/[–—‘’“”…→]/);
	});
});

describe('keys used by the data modules', () => {
	it('cover the 8 session states, each with its own icon', () => {
		expect(SESSION_STATES).toHaveLength(8);
		for (const s of SESSION_STATES) {
			expect(known(SESSION[s].label), s).toBe(true);
			expect(known(SESSION[s].text), s).toBe(true);
		}
		expect(new Set(SESSION_STATES.map((s) => SESSION[s].icon)).size).toBe(8);
	});
	it('cover the guide: 3 steps and 11 terms', () => {
		expect(GUIDE_TERMS).toHaveLength(11);
		for (const t of GUIDE_TERMS) expect(known(`guide.term.${t}`) && known(`guide.term.${t}.text`), t).toBe(true);
		for (const n of [1, 2, 3]) expect(known(`guide.step${n}.name`) && known(`guide.step${n}.text`)).toBe(true);
	});
	it('cover each error code of the backend with a text and an action', () => {
		for (const code of [...ERROR_CODES, 'generic']) expect(known(`err.${code}.what`) && known(`err.${code}.do`), code).toBe(true);
	});
});

describe('keys that follow the backend schema', () => {
	const schema = loadBackendSchema();
	it.skipIf(!schema)('have a text for every danger rule id', () => {
		expect(schema!.danger_rules.length).toBeGreaterThan(0);
		for (const id of schema!.danger_rules)
			for (const part of ['title', 'what', 'do']) expect(known(`danger.${id}.${part}`), `${id} ${part}`).toBe(true);
	});
	it.skipIf(!schema)('have a name for each of the 12 sections and a count text with the right parameters', () => {
		const sections = schema!.sections;
		expect(sections).toHaveLength(12);
		sections.forEach((section, i) => {
			const n = i + 1;
			for (const part of ['plain', 'term', 'count']) expect(known(`sec.${n}.${part}`), `sec.${n}.${part}`).toBe(true);
			const counts = Object.keys(sectionCounts(section.key, {})).sort();
			expect(params(en[`sec.${n}.count` as keyof typeof en]), section.key).toEqual(counts);
		});
	});
	it.skipIf(!schema)('have a name for each group of advanced parameters', () => {
		const groups = new Set(schema!.sections.flatMap((s) => s.tables.flatMap((t) => t.params.flatMap((p) => (p.advanced ? [p.advanced] : [])))));
		expect(groups.size).toBeGreaterThan(0);
		for (const group of groups) expect(known(`adv.group.${group}`), group).toBe(true);
	});
	it.skipIf(!schema)('give every parameter a plain name, a vendor term and an English name', () => {
		for (const s of schema!.sections)
			for (const t of s.tables)
				for (const p of t.params) {
					expect(p.label_it.trim(), `${t.key}.${p.key}`).not.toBe('');
					expect(p.label_en.trim(), `${t.key}.${p.key}`).not.toBe('');
				}
	});
});
