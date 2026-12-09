import type { SchemaIndex } from './schema.ts';
import type { Change } from './types.ts';

export interface Hunk {
	table: string;
	index: number;
	changes: Change[];
}

export interface DiffGroup {
	section: string;
	hunks: Hunk[];
}

/**
 * Groups changes by section, then by element, in the order of the vendor tool: sections in
 * schema order, tables in schema order, elements by position, parameters in schema order.
 */
export function groupChanges(changes: readonly Change[], index: SchemaIndex): DiffGroup[] {
	const paramOrder = (c: Change): number => {
		const table = index.tables.get(c.table)?.table;
		const at = table ? table.params.findIndex((p) => p.key === c.param) : -1;
		return at < 0 ? Number.MAX_SAFE_INTEGER : at;
	};
	const tableOrder = (key: string): number => index.tables.get(key)?.order ?? Number.MAX_SAFE_INTEGER;
	const sectionOrder = (key: string): number => index.sectionOrder.get(key) ?? Number.MAX_SAFE_INTEGER;

	const sorted = [...changes].sort(
		(a, b) =>
			sectionOrder(a.section) - sectionOrder(b.section) ||
			tableOrder(a.table) - tableOrder(b.table) ||
			a.index - b.index ||
			paramOrder(a) - paramOrder(b)
	);
	const groups: DiffGroup[] = [];
	for (const change of sorted) {
		let group = groups[groups.length - 1];
		if (!group || group.section !== change.section) {
			group = { section: change.section, hunks: [] };
			groups.push(group);
		}
		let hunk = group.hunks[group.hunks.length - 1];
		if (!hunk || hunk.table !== change.table || hunk.index !== change.index) {
			hunk = { table: change.table, index: change.index, changes: [] };
			group.hunks.push(hunk);
		}
		hunk.changes.push(change);
	}
	return groups;
}

/** The distinct danger rule ids of a hunk, in order of first appearance. */
export function hunkDanger(hunk: Hunk): string[] {
	return [...new Set(hunk.changes.flatMap((c) => c.danger))];
}

export function countDanger(changes: readonly Change[]): number {
	return changes.filter((c) => c.danger.length > 0).length;
}
