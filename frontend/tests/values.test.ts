import { describe, expect, it } from 'vitest';
import { elementName, isInUse, namesOf } from '../src/lib/schema.ts';
import type { SchemaParam } from '../src/lib/types.ts';
import { areaLabel, bitsetLabels, formatValue, unitText, type FormatContext } from '../src/lib/values.ts';

const texts = { yes: 'Si', no: 'No', none: 'Nessuno', noneArea: 'Nessuna', empty: 'Vuoto', more: (n: number) => `altri ${n}` };
const ctx = (locale: 'it' | 'en' = 'it'): FormatContext => ({ locale, texts, areaNames: ['Perimetro', 'Interno', '', 'Garage'] });

function param(over: Partial<SchemaParam>): SchemaParam {
	return {
		key: 'p', label_it: 'Tipo zona', plain_it: 'Come reagisce', label_en: 'Zone type', kind: 'int', choices: [], range: null,
		unit: null, length: null, sensitive: false, advanced: null, conditional: false, help: null, ...over
	};
}
const delayed = { raw: 1, label_it: 'Ritardata', plain_it: 'Allarme dopo il ritardo', label_en: 'Delayed' };

describe('namesOf', () => {
	it('puts the plain name first and the vendor term below, in Italian', () => {
		expect(namesOf(param({}), 'it')).toEqual({ main: 'Come reagisce', term: 'Tipo zona' });
	});
	it('shows no term when the plain name equals the vendor term', () => {
		expect(namesOf({ label_it: 'Zone', plain_it: 'Zone', label_en: 'Zones' }, 'it')).toEqual({ main: 'Zone', term: null });
	});
	it('shows the English name alone in English', () => {
		expect(namesOf(param({}), 'en')).toEqual({ main: 'Zone type', term: null });
	});
});

describe('formatValue', () => {
	it('names an enum value with its plain label and its vendor term', () => {
		expect(formatValue(param({ kind: 'enum', choices: [delayed] }), 1, ctx())).toEqual({ main: 'Allarme dopo il ritardo', term: 'Ritardata', empty: false });
		expect(formatValue(param({ kind: 'enum', choices: [delayed] }), 1, ctx('en'))).toMatchObject({ main: 'Delayed', term: null });
	});
	it('shows the raw number of an unknown choice', () => {
		expect(formatValue(param({ kind: 'enum', choices: [delayed] }), 77, ctx()).main).toBe('77');
	});
	it('adds the unit to a number and translates it', () => {
		expect(formatValue(param({ unit: 'min' }), 3, ctx()).main).toBe('3 min');
		expect(unitText('mesi', 'en')).toBe('months');
		expect(unitText('mesi', 'it')).toBe('mesi');
		expect(formatValue(param({}), 12, ctx()).main).toBe('12');
	});
	it('writes a boolean as a word', () => {
		expect(formatValue(param({ kind: 'bool' }), true, ctx()).main).toBe('Si');
		expect(formatValue(param({ kind: 'bool' }), false, ctx()).main).toBe('No');
	});
	it('lists the areas with their names', () => {
		const areas = param({ key: 'areas', kind: 'bitset' });
		expect(formatValue(areas, [2, 3], ctx()).main).toBe('2 Interno, 3');
		expect(formatValue(areas, [], ctx())).toMatchObject({ main: 'Nessuna', empty: true });
		expect(areaLabel(4, ctx().areaNames)).toBe('4 Garage');
	});
	it('names a bitset from its choices and cuts a long list', () => {
		const events = param({ key: 'events', kind: 'bitset', choices: [{ raw: 1, label_it: 'Evento 1', plain_it: 'Evento 1', label_en: 'Event 1' }] });
		expect(formatValue(events, [1, 9], ctx()).main).toBe('Evento 1, 9');
		const numbers = param({ key: 'zones', kind: 'bitset' });
		const long = formatValue(numbers, Array.from({ length: 15 }, (_, i) => i + 1), ctx()).main;
		expect(long.endsWith('12, altri 3')).toBe(true);
	});
	it('gives every member of a bitset for the chips, with no limit', () => {
		const numbers = param({ key: 'zones', kind: 'bitset' });
		expect(bitsetLabels(numbers, Array.from({ length: 15 }, (_, i) => i + 1), ctx())).toHaveLength(15);
		expect(bitsetLabels(param({ key: 'areas', kind: 'bitset' }), [2, 3], ctx())).toEqual(['2 Interno', '3']);
		expect(bitsetLabels(numbers, null, ctx())).toEqual([]);
	});
	it('shows an empty text dim and keeps a masked code as it is', () => {
		expect(formatValue(param({ kind: 'text' }), '', ctx())).toMatchObject({ main: 'Vuoto', empty: true });
		expect(formatValue(param({ kind: 'digits', sensitive: true }), '******', ctx())).toMatchObject({ main: '******', empty: false });
	});
});

describe('elements in use', () => {
	it('counts a zone as in use when its software zone is above zero', () => {
		expect(isInUse('zones', { software_zone: 3 })).toBe(true);
		expect(isInUse('zones', { software_zone: 0 })).toBe(false);
	});
	it('counts a named element as in use and a device as in use unless it is not installed', () => {
		expect(isInUse('outputs', { description: 'Cancello' })).toBe(true);
		expect(isInUse('outputs', { description: '' })).toBe(false);
		expect(isInUse('sirens', { installed: true })).toBe(true);
		expect(isInUse('sirens', { installed: false })).toBe(false);
		expect(isInUse('areas', { name: '' })).toBe(true);
		expect(isInUse('radio_outputs', { event_1: 0, event_2: 0, event_3: 0 })).toBe(false);
		expect(isInUse('radio_outputs', { event_1: 0, event_2: 4, event_3: 0 })).toBe(true);
		expect(isInUse('scenario_actions', { type: 0 })).toBe(false);
	});
	it('reads the name of an element from its name or description', () => {
		expect(elementName({ name: 'Porta' })).toBe('Porta');
		expect(elementName({ description: 'Cantina' })).toBe('Cantina');
		expect(elementName({ installed: true })).toBe('');
	});
});
