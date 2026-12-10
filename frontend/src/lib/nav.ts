import type { SchemaSection, SchemaTable } from './types.ts';

/**
 * A tab of a section (DIRECTION decision 25). Each table with many elements is a tab of its own.
 * The tables with one element form one list, the last tab.
 */
export type SectionTab = { kind: 'table'; table: SchemaTable } | { kind: 'singles'; tables: SchemaTable[] };

/** The link name of the tab with the single tables. No table of the schema has this key. */
export const OTHERS = 'others';

/**
 * The main table of a section, where the section opens. It is the first table with many elements,
 * except where the section is named after another one: "Tastiere e moduli" opens on the keypads.
 */
const MAIN_TABLE: Record<string, string> = { bus_modules: 'keypads' };

export function sectionTabs(section: SchemaSection): SectionTab[] {
	const singles = section.tables.filter((t) => t.count === 1);
	const many = section.tables.filter((t) => t.count !== 1).map((table) => ({ kind: 'table' as const, table }));
	return [...many, ...(singles.length > 0 ? [{ kind: 'singles' as const, tables: singles }] : [])];
}

/** The part of a link that names the tab: the key of its table, or OTHERS. */
export const tabId = (tab: SectionTab): string => (tab.kind === 'table' ? tab.table.key : OTHERS);

/**
 * The open tab. A link names a table with many elements, or OTHERS, or a table with one element
 * (the list of those). Any other link opens the main table of the section.
 */
export function activeTab(section: SchemaSection, tabs: SectionTab[], linkTable: string | undefined): SectionTab | null {
	const singles = tabs.find((tab) => tab.kind === 'singles');
	if (linkTable === OTHERS) return singles ?? tabs[0] ?? null;
	const named = tabs.find((tab) => tab.kind === 'table' && tab.table.key === linkTable);
	if (named) return named;
	if (singles?.tables.some((t) => t.key === linkTable)) return singles;
	const main = MAIN_TABLE[section.key];
	return tabs.find((tab) => tab.kind === 'table' && tab.table.key === (main ?? tab.table.key)) ?? tabs[0] ?? null;
}

/** A section with one table that has one element opens its detail at once: it has no list. */
export function directTable(section: SchemaSection): SchemaTable | null {
	return section.tables.length === 1 && section.tables[0]!.count === 1 ? section.tables[0]! : null;
}
