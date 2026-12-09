import { describe, expect, it } from 'vitest';
import { describeWhen, detectLocale, interpolate } from '../src/lib/format.ts';

describe('interpolate', () => {
	it('replaces known names and keeps unknown ones', () => {
		expect(interpolate('{a} of {b} {c}', { a: 1, b: 'x' })).toBe('1 of x {c}');
		expect(interpolate('plain')).toBe('plain');
	});
});

describe('detectLocale', () => {
	it('picks the first supported language and falls back to Italian', () => {
		expect(detectLocale(['de-DE', 'en-US', 'it'])).toBe('en');
		expect(detectLocale(['it-IT'])).toBe('it');
		expect(detectLocale(['fr'])).toBe('it');
		expect(detectLocale([])).toBe('it');
	});
});

describe('describeWhen', () => {
	const now = '2026-12-09T10:48:00Z';
	it('says today with the time', () => {
		expect(describeWhen('2026-12-09T10:42:00Z', now, 'it')).toEqual({ kind: 'today', time: '10:42' });
	});
	it('gives a date and the time for another day', () => {
		const w = describeWhen('2026-11-02T17:51:00Z', now, 'en');
		expect(w.kind).toBe('date');
		expect(w).toMatchObject({ text: expect.stringMatching(/2 Nov 2026.*17:51/) });
	});
});
