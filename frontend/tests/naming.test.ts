import { describe, expect, it } from 'vitest';
import { derivedKey, elementTitle, type Translate } from '../src/lib/naming.ts';
import { en } from '../src/lib/i18n/en.ts';
import { sectionTabs, activeTab, directTable, tabId, OTHERS } from '../src/lib/nav.ts';
import { loadBackendSchema } from './backendSchema.ts';
import { interpolate } from '../src/lib/format.ts';
import type { SchemaSection, SchemaTable } from '../src/lib/types.ts';

const tr: Translate = (key, params) => interpolate(en[key], params);
const outputs = { key: 'outputs', count: 76 };

describe('element titles', () => {
	it('shows the number and the name of a named element', () => {
		expect(elementTitle({ key: 'zones', count: 199 }, 'Zones', 0, { name: 'Ingresso' }, tr)).toEqual({ text: '1 Ingresso', named: true });
		expect(elementTitle(outputs, 'Outputs', 11, { description: ' Sirena ' }, tr).text).toBe('12 Sirena');
	});
	it('derives a short name from the position when the name is empty', () => {
		expect(elementTitle(outputs, 'Outputs', 11, { description: '' }, tr)).toEqual({ text: 'Output 12', named: false });
		expect(elementTitle({ key: 'keypads', count: 7 }, 'Keypads', 2, {}, tr).text).toBe('Keypad 3');
	});
	it('splits the position of the actuator outputs into an actuator and an output', () => {
		const table = { key: 'radio_outputs', count: 64 };
		expect(elementTitle(table, 'Events', 0, {}, tr).text).toBe('Actuator 1, output 1');
		expect(elementTitle(table, 'Events', 5, {}, tr).text).toBe('Actuator 3, output 2');
		expect(elementTitle(table, 'Events', 63, {}, tr).text).toBe('Actuator 32, output 2');
	});
	it('splits the scenario actions into a scenario and an action', () => {
		expect(elementTitle({ key: 'scenario_actions', count: 160 }, 'Actions', 17, {}, tr).text).toBe('Scenario 2, action 2');
	});
	it('never shows the name of the table with a number', () => {
		expect(elementTitle(outputs, 'Outputs', 3, {}, tr).text).not.toContain('Outputs');
	});
	it('titles the only element of a table with the name of the table', () => {
		expect(elementTitle({ key: 'master_code', count: 1 }, 'Master code', 0, { code: '******' }, tr)).toEqual({ text: 'Master code', named: true });
	});
});

const table = (key: string, count: number) => ({ key, count }) as SchemaTable;
const section = (key: string, ...tables: SchemaTable[]) => ({ key, tables }) as SchemaSection;
const ids = (tabs: ReturnType<typeof sectionTabs>) => tabs.map(tabId);

describe('section tabs', () => {
	it('makes a tab of each big table and puts the single tables in the last tab', () => {
		const tabs = sectionTabs(section('codes', table('code_options', 1), table('master_code', 1), table('user_codes', 48)));
		expect(ids(tabs)).toEqual(['user_codes', OTHERS]);
		expect(tabs[1]).toMatchObject({ kind: 'singles', tables: [{ key: 'code_options' }, { key: 'master_code' }] });
	});
	it('gives a section with one big table one tab, so the page shows no tabs', () => {
		expect(sectionTabs(section('special_alarms', table('special_alarms', 9)))).toHaveLength(1);
	});
	it('opens on the first big table, not on the single tables', () => {
		const s = section('zones', table('zones', 199), table('zone_delays', 4), table('zone_settings', 1));
		const tabs = sectionTabs(s);
		expect(tabId(activeTab(s, tabs, undefined)!)).toBe('zones');
		expect(tabId(activeTab(s, tabs, 'unknown')!)).toBe('zones');
		expect(tabId(activeTab(s, tabs, 'zone_delays')!)).toBe('zone_delays');
		expect(tabId(activeTab(s, tabs, OTHERS)!)).toBe(OTHERS);
		expect(tabId(activeTab(s, tabs, 'zone_settings')!)).toBe(OTHERS);
	});
	it('opens on the table that the section is named after when it is not the first', () => {
		const s = section('bus_modules', table('bus_sensors', 32), table('keypads', 7), table('load_control', 1));
		expect(tabId(activeTab(s, sectionTabs(s), undefined)!)).toBe('keypads');
	});
	it('opens the detail at once for a section with one table with one element', () => {
		expect(directTable(section('g', table('general_functions', 1)))?.key).toBe('general_functions');
		expect(directTable(section('g', table('a', 1), table('b', 1)))).toBeNull();
		expect(directTable(section('g', table('b', 5)))).toBeNull();
	});
});

describe('with the schema of the backend', () => {
	const schema = loadBackendSchema();
	it.skipIf(!schema)('has a derived name in the dictionary for every table with many elements', () => {
		for (const s of schema!.sections)
			for (const t of s.tables) if (t.count > 1) expect(derivedKey(t.key) in en, t.key).toBe(true);
	});
	it.skipIf(!schema)('shows a list or a detail in every section, never an empty page', () => {
		for (const s of schema!.sections) expect(sectionTabs(s).length > 0 || directTable(s) !== null, s.key).toBe(true);
	});
	it.skipIf(!schema)('opens each section on a table with many elements, and Tastiere e moduli on the keypads', () => {
		const opened = Object.fromEntries(schema!.sections.map((s) => [s.key, tabId(activeTab(s, sectionTabs(s), undefined)!)]));
		expect(opened).toMatchObject({ zones: 'zones', codes: 'user_codes', outputs: 'outputs', bus_modules: 'keypads', communicator: 'phone_numbers' });
		for (const s of schema!.sections) {
			const open = sectionTabs(s).length > 0 ? opened[s.key] : null;
			if (open && directTable(s) === null) expect(s.tables.find((t) => t.key === open)?.count ?? 1, s.key).toBeGreaterThan(1);
		}
	});
});
