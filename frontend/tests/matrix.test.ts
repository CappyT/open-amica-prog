import { describe, expect, it } from 'vitest';
import { buildMatrix } from '../src/lib/matrix.ts';
import { sectionCounts } from '../src/lib/summary.ts';

const zone = (n: number, name: string, areas: number[], extra: Record<string, unknown> = {}) => ({
	name, zone_type: 0, areas, siren: true, software_zone: n, ...extra
});
const empty = { name: '', zone_type: 0, areas: [] as number[], siren: false, software_zone: 0 };

describe('buildMatrix', () => {
	const rows = [
		zone(1, 'Porta', [1]),
		zone(2, 'Finestra', [1, 3]),
		zone(3, 'IR', [2]),
		zone(4, 'Tamper', [1, 2, 3, 4]),
		empty,
		zone(6, 'Orfana', [])
	];
	const m = buildMatrix(rows);

	it('keeps only the zones in use, with a number from the position', () => {
		expect(m.rows.map((r) => r.number)).toEqual([1, 2, 3, 4, 6]);
		expect(m.used).toBe(5);
		expect(m.unused).toBe(59);
	});
	it('makes a column of each area that holds a zone, and no other', () => {
		expect(m.columns).toEqual([1, 2, 3, 4]);
		expect(m.emptyAreas).toEqual([5, 6, 7, 8]);
	});
	it('totals the zones of each area', () => {
		expect(m.totals).toMatchObject({ 1: 3, 2: 2, 3: 2, 4: 1, 5: 0 });
	});
	it('counts the zones that belong to no area', () => {
		expect(m.withoutArea).toBe(1);
	});
	it('ignores an area number out of range and a zone with no software number', () => {
		const odd = buildMatrix([zone(1, 'A', [9, 0, 2]), { ...empty, areas: [1] }]);
		expect(odd.rows[0]!.areas).toEqual([2]);
		expect(odd.totals[1]).toBe(0);
	});
	it('handles a panel with no zone', () => {
		const none = buildMatrix([]);
		expect(none.columns).toEqual([]);
		expect(none.emptyAreas).toHaveLength(8);
		expect(none.unused).toBe(64);
	});
});

describe('sectionCounts', () => {
	it('counts the zones in use over 64', () => {
		expect(sectionCounts('zones', { zones: { rows: [zone(1, 'A', [1]), empty], inactive: [] } })).toEqual({ a: 1, b: 64 });
	});
	it('counts the installed bus modules', () => {
		const t = (flags: boolean[]) => ({ rows: flags.map((installed) => ({ installed })), inactive: [] });
		expect(sectionCounts('bus_modules', { keypads: t([true, true, false]), sirens: t([true]), inserters: t([false]) })).toEqual({ a: 2, b: 1, c: 0 });
	});
	it('gives a count for a table that is missing', () => {
		expect(sectionCounts('outputs', {})).toEqual({ a: 0, b: 0 });
	});
});
