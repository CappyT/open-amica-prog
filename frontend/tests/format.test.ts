import { describe, expect, it } from 'vitest';
import { countdown, describeWhen, detectLocale, hexAddress, interpolate } from '../src/lib/format.ts';

describe('interpolate', () => {
	it('replaces known names and keeps unknown ones', () => {
		expect(interpolate('{a} of {b} {c}', { a: 1, b: 'x' })).toBe('1 of x {c}');
		expect(interpolate('plain')).toBe('plain');
	});
});

describe('detectLocale', () => {
	it('picks the first supported language and falls back to Italian', () => {
		expect(detectLocale(['pt-BR', 'en-US', 'it'])).toBe('en');
		expect(detectLocale(['de-DE', 'en-US', 'it'])).toBe('de');
		expect(detectLocale(['fr-CA'])).toBe('fr');
		expect(detectLocale(['es-MX'])).toBe('es');
		expect(detectLocale(['it-IT'])).toBe('it');
		expect(detectLocale(['pt', 'ja'])).toBe('it');
		expect(detectLocale([])).toBe('it');
	});
});

describe('describeWhen', () => {
	const now = '2026-12-09T10:48:00Z';
	it('says today with the time', () => {
		expect(describeWhen('2026-12-09T10:42:00Z', now, 'it', 'UTC')).toEqual({ kind: 'today', time: '10:42' });
	});
	it('gives a date and the time for another day', () => {
		const w = describeWhen('2026-11-02T17:51:00Z', now, 'en', 'UTC');
		expect(w.kind).toBe('date');
		expect(w).toMatchObject({ text: expect.stringMatching(/2 Nov 2026.*17:51/) });
	});
});

describe('describeWhen in each language', () => {
	it('formats the date with the rules of the language', () => {
		const now = '2026-12-09T10:48:00Z';
		const text = (locale: 'fr' | 'de' | 'es') => (describeWhen('2026-11-02T17:51:00Z', now, locale, 'UTC') as { text: string }).text;
		expect(text('fr')).toMatch(/2 nov\.? 2026.*17:51/);
		expect(text('de')).toMatch(/2\. Nov\.? 2026.*17:51/);
		expect(text('es')).toMatch(/2 nov\.? 2026.*17:51/);
	});
});

describe('describeWhen in a time zone', () => {
	it('compares days in the given zone, not in UTC', () => {
		// 23:30 UTC on 8 Dec is 00:30 on 9 Dec in Rome: the same day as 10:00 on 9 Dec.
		expect(describeWhen('2026-12-08T23:30:00Z', '2026-12-09T09:00:00Z', 'it', 'Europe/Rome')).toEqual({ kind: 'today', time: '00:30' });
		expect(describeWhen('2026-12-08T23:30:00Z', '2026-12-09T09:00:00Z', 'it', 'UTC').kind).toBe('date');
	});
});

describe('countdown and hexAddress', () => {
	it('writes seconds as m:ss and never below zero', () => {
		expect(countdown(599.2)).toBe('10:00');
		expect(countdown(65)).toBe('1:05');
		expect(countdown(-3)).toBe('0:00');
	});
	it('writes an address as hex with four digits', () => {
		expect(hexAddress(162)).toBe('0x00A2');
		expect(hexAddress(21710)).toBe('0x54CE');
	});
});
