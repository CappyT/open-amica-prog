import type { Locale } from './format.ts';
import type { Choice, HelpParts, ParamHelp, Schema, SchemaParam, SchemaSection, SchemaTable, TranslatedNames, Value } from './types.ts';

export interface Named {
	label_it: string;
	plain_it?: string;
	label_en: string;
	names?: TranslatedNames;
}

export interface Names {
	main: string;
	/** The vendor term, shown small below the plain name. Null when there is nothing to add. */
	term: string | null;
}

/**
 * The plain name first and the vendor term second (DIRECTION decision 12). The schema has no
 * plain English name, so English shows the translated vendor term alone. French, German and
 * Spanish show their plain name, or the English name while it is missing, above the Italian
 * vendor term.
 */
export function namesOf(item: Named, locale: Locale): Names {
	if (locale === 'en') return { main: item.label_en, term: null };
	if (locale !== 'it') return { main: item.names?.[locale] || item.label_en, term: item.label_it };
	const plain = item.plain_it?.trim();
	if (!plain || plain === item.label_it) return { main: item.label_it, term: null };
	return { main: plain, term: item.label_it };
}

export interface TableRef {
	section: SchemaSection;
	table: SchemaTable;
	/** Position of the table in the schema, for ordering. */
	order: number;
}

export interface SchemaIndex {
	schema: Schema;
	tables: Map<string, TableRef>;
	sectionOrder: Map<string, number>;
}

export function indexSchema(schema: Schema): SchemaIndex {
	const tables = new Map<string, TableRef>();
	const sectionOrder = new Map<string, number>();
	let order = 0;
	schema.sections.forEach((section, i) => {
		sectionOrder.set(section.key, i);
		for (const table of section.tables) tables.set(table.key, { section, table, order: order++ });
	});
	return { schema, tables, sectionOrder };
}

export function paramOf(table: SchemaTable, key: string): SchemaParam | undefined {
	return table.params.find((p) => p.key === key);
}

const PARTS = ['what', 'practice', 'usual', 'wrong'] as const;
const hasText = (parts: HelpParts | undefined): parts is HelpParts => !!parts && PARTS.some((p) => !!parts[p]);

/** The help in the language of the page, else in English. Null when the parameter has no help. */
export function helpIn(help: ParamHelp | null, locale: Locale): HelpParts | null {
	if (!help) return null;
	return [help[locale], help.en].find(hasText) ?? null;
}

export function choiceName(choice: Choice, locale: Locale): string {
	return namesOf(choice, locale).main;
}

type Row = Record<string, Value>;

const text = (row: Row, key: string): string => (typeof row[key] === 'string' ? (row[key] as string) : '');
const filled = (row: Row, ...keys: string[]): boolean => keys.some((k) => text(row, k) !== '');

const num = (row: Row, key: string): number => (typeof row[key] === 'number' ? (row[key] as number) : 0);

/**
 * Rules for the elements that are not in use (DIRECTION decision 26). A row counts as in use when
 * its name, its code or its serial code is set. A table without a rule is in use, except a device
 * that is not installed.
 */
const IN_USE: Record<string, (row: Row) => boolean> = {
	zones: (r) => Number(r.software_zone) > 0,
	zone_and_groups: (r) => num(r, 'first_zone') > 0 || num(r, 'second_zone') > 0,
	sms_event_messages: (r) => filled(r, 'text'),
	phone_numbers: (r) => filled(r, 'number'),
	central_numbers: (r) => filled(r, 'number'),
	remote_query_numbers: (r) => filled(r, 'number'),
	user_codes: (r) => filled(r, 'description', 'code'),
	outputs: (r) => filled(r, 'description'),
	radio_outputs: (r) => num(r, 'event_1') > 0 || num(r, 'event_2') > 0 || num(r, 'event_3') > 0,
	keys: (r) => filled(r, 'description', 'code'),
	bus_sensors: (r) => filled(r, 'serial_code'),
	radio_sensors: (r) => filled(r, 'serial_code'),
	radio_remotes: (r) => filled(r, 'description', 'serial_code'),
	radio_actuators: (r) => filled(r, 'serial_code'),
	radio_sirens: (r) => filled(r, 'serial_code'),
	radio_repeaters: (r) => filled(r, 'serial_code'),
	time_programs: (r) => filled(r, 'description') || r.enabled === true,
	holidays: (r) => filled(r, 'description'),
	rooms: (r) => r.programmed === true || filled(r, 'description'),
	scenarios: (r) => filled(r, 'name') || r.enabled === true,
	scenario_actions: (r) => num(r, 'type') > 0
};

export function isInUse(tableKey: string, row: Row): boolean {
	return IN_USE[tableKey]?.(row) ?? row.installed !== false;
}

/** The name of an element: its description, or empty when it has none. */
export function elementName(row: Row): string {
	return text(row, 'name') || text(row, 'description');
}

/** A second line for the list: the text or the serial code of the element. */
export function elementDetail(row: Row): string {
	return text(row, 'serial_code') || text(row, 'text');
}
