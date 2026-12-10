import type { Key } from './i18n/en.ts';
import { elementName } from './schema.ts';
import type { Value } from './types.ts';

type Row = Record<string, Value>;

/** Looks up a text of the page. The page passes its own function; a test passes a stub. */
export type Translate = (key: Key, params: Record<string, number>) => string;

export interface ElementTitle {
	text: string;
	/** True when the element has its own name, false when the title is derived from its position. */
	named: boolean;
}

/** Tables whose element number splits into two numbers: the group and the place inside it. */
const SPLIT: Record<string, { size: number; first: string; second: string }> = {
	radio_outputs: { size: 2, first: 'a', second: 'o' },
	scenario_actions: { size: 16, first: 's', second: 'a' }
};

/** The key of the derived name of a table: "el.name.outputs" says "Output {n}". */
export const derivedKey = (tableKey: string): Key => `el.name.${tableKey}` as Key;

/**
 * The title of an element in a list, a path or a heading. An element with a name shows its number
 * and its name ("1 Ingresso"). An element without one shows a short name from its position
 * ("Output 12", "Actuator 3, output 2"). It never shows the name of the table and a number.
 * A table with one element has no number: its title is the name of the table.
 */
export function elementTitle(table: { key: string; count: number }, tableName: string, index: number, row: Row, tr: Translate): ElementTitle {
	if (table.count === 1) return { text: tableName, named: true };
	const name = elementName(row).trim();
	if (name) return { text: `${index + 1} ${name}`, named: true };
	const split = SPLIT[table.key];
	const params: Record<string, number> = split
		? { [split.first]: Math.floor(index / split.size) + 1, [split.second]: (index % split.size) + 1 }
		: { n: index + 1 };
	return { text: tr(derivedKey(table.key), params), named: false };
}
