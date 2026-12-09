import { describe, expect, it } from 'vitest';
import { en } from '../src/lib/i18n/en.ts';
import { it as itDict } from '../src/lib/i18n/it.ts';
import { SESSION, SESSION_STATES } from '../src/lib/session.ts';
import { GUIDE_TERMS, SYNTHETIC_CONNECTION, SYNTHETIC_SECTIONS, SYNTHETIC_SNAPSHOTS } from '../src/lib/synthetic.ts';

const dictionaries = { en: en as Record<string, string>, it: itDict as Record<string, string> };
const params = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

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
	const known = (key: string) => key in en;
	it('cover the 7 session states', () => {
		expect(SESSION_STATES).toHaveLength(7);
		for (const s of SESSION_STATES) {
			expect(known(SESSION[s].label), s).toBe(true);
			expect(known(SESSION[s].text), s).toBe(true);
		}
		expect(new Set(SESSION_STATES.map((s) => SESSION[s].icon)).size).toBe(7);
	});
	it('cover the 12 sections and their count parameters', () => {
		expect(SYNTHETIC_SECTIONS.map((s) => s.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
		for (const s of SYNTHETIC_SECTIONS) {
			for (const part of ['plain', 'term', 'count'])
				expect(known(`sec.${s.n}.${part}`), `sec.${s.n}.${part}`).toBe(true);
			expect(params(en[`sec.${s.n}.count` as keyof typeof en]).sort(), `sec.${s.n}`).toEqual(Object.keys(s.count).sort());
		}
	});
	it('cover the guide: 3 steps and 11 terms', () => {
		expect(GUIDE_TERMS).toHaveLength(11);
		for (const t of GUIDE_TERMS) expect(known(`guide.term.${t}`) && known(`guide.term.${t}.text`), t).toBe(true);
		for (const n of [1, 2, 3]) expect(known(`guide.step${n}.name`) && known(`guide.step${n}.text`)).toBe(true);
	});
	it('cover the connection fields and the snapshots', () => {
		for (const f of SYNTHETIC_CONNECTION) {
			expect(known(f.label) && known(f.term), f.id).toBe(true);
			for (const p of f.help) expect(known(p.title) && known(p.text), f.id).toBe(true);
		}
		for (const s of SYNTHETIC_SNAPSHOTS) if (s.note) expect(known(s.note), s.id).toBe(true);
	});
});
