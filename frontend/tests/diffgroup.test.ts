import { describe, expect, it } from 'vitest';
import { countDanger, groupChanges, hunkDanger } from '../src/lib/diffgroup.ts';
import { indexSchema } from '../src/lib/schema.ts';
import type { Change, Schema, SchemaParam } from '../src/lib/types.ts';

const p = (key: string): SchemaParam => ({
	key, label_it: key, plain_it: key, label_en: key, kind: 'int', choices: [], range: null, unit: null, length: null,
	sensitive: false, advanced: null, conditional: false, help: null
});
const schema: Schema = {
	image_size: 1,
	danger_rules: [],
	sections: [
		{ key: 'zones', label_it: 'Zone', label_en: 'Zones', tables: [
			{ key: 'zones', label_it: 'Zone', plain_it: 'Zone', label_en: 'Zones', count: 4, params: [p('zone_type'), p('siren')] },
			{ key: 'areas', label_it: 'Aree', plain_it: 'Aree', label_en: 'Areas', count: 2, params: [p('name')] }
		] },
		{ key: 'codes', label_it: 'Codici', label_en: 'Codes', tables: [
			{ key: 'user_codes', label_it: 'Codici', plain_it: 'Codici', label_en: 'Codes', count: 2, params: [p('code')] }
		] }
	]
};
const index = indexSchema(schema);
const change = (section: string, table: string, i: number, param: string, danger: string[] = []): Change => ({
	section, table, index: i, param, old: 0, new: 1, sensitive: false, old_applies: true, new_applies: true, danger
});

describe('groupChanges', () => {
	const input = [
		change('codes', 'user_codes', 0, 'code'),
		change('zones', 'areas', 1, 'name'),
		change('zones', 'zones', 3, 'siren', ['zone_siren_off']),
		change('zones', 'zones', 3, 'zone_type', ['zone_type_changed']),
		change('zones', 'zones', 1, 'siren')
	];
	const groups = groupChanges(input, index);

	it('orders sections, tables, elements and parameters as the vendor tool does', () => {
		expect(groups.map((g) => g.section)).toEqual(['zones', 'codes']);
		expect(groups[0]!.hunks.map((h) => `${h.table}:${h.index}`)).toEqual(['zones:1', 'zones:3', 'areas:1']);
		expect(groups[0]!.hunks[1]!.changes.map((c) => c.param)).toEqual(['zone_type', 'siren']);
	});
	it('puts the changes of one element in one hunk', () => {
		expect(groups.flatMap((g) => g.hunks)).toHaveLength(4);
	});
	it('collects the danger rules of a hunk once', () => {
		expect(hunkDanger(groups[0]!.hunks[1]!)).toEqual(['zone_type_changed', 'zone_siren_off']);
		expect(hunkDanger(groups[0]!.hunks[0]!)).toEqual([]);
		expect(countDanger(input)).toBe(2);
	});
	it('does not change the input and keeps an unknown table last', () => {
		const copy = [...input];
		groupChanges(input, index);
		expect(input).toEqual(copy);
		const odd = groupChanges([change('zones', 'zones', 0, 'siren'), change('zones', 'unknown', 0, 'x')], index);
		expect(odd[0]!.hunks.map((h) => h.table)).toEqual(['zones', 'unknown']);
	});
});
