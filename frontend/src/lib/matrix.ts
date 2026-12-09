import type { Value } from './types.ts';

export const AREA_COUNT = 8;
export const ZONE_LIMIT = 64;

type Row = Record<string, Value>;

export interface MatrixRow {
	/** Position in the zones table, from 0. */
	index: number;
	/** The zone number shown: the position plus one. */
	number: number;
	name: string;
	zoneType: number;
	areas: number[];
	siren: boolean;
}

export interface ZoneMatrix {
	rows: MatrixRow[];
	/** The areas that hold at least one zone: the columns, in area order. */
	columns: number[];
	/** Zones in each area, over the zones in use. */
	totals: Record<number, number>;
	/** The areas with no zone: they get a note below the table (decision 17). */
	emptyAreas: number[];
	/** Zones in use that belong to no area. */
	withoutArea: number;
	used: number;
	/** What is left of the 64 software zones of the panel. */
	unused: number;
}

/**
 * Builds the zone by area matrix. A zone is in use when its software zone number is above zero.
 * Only the areas with a zone are columns (decision 17).
 */
export function buildMatrix(rows: readonly Row[]): ZoneMatrix {
	const used: MatrixRow[] = [];
	rows.forEach((row, index) => {
		if (!(Number(row.software_zone) > 0)) return;
		used.push({
			index,
			number: index + 1,
			name: typeof row.name === 'string' ? row.name : '',
			zoneType: Number(row.zone_type),
			areas: Array.isArray(row.areas) ? row.areas.filter((n) => n >= 1 && n <= AREA_COUNT) : [],
			siren: row.siren === true
		});
	});
	const totals: Record<number, number> = {};
	for (let area = 1; area <= AREA_COUNT; area++) totals[area] = 0;
	for (const zone of used) for (const area of zone.areas) totals[area] = (totals[area] ?? 0) + 1;
	const all = Array.from({ length: AREA_COUNT }, (_, i) => i + 1);
	return {
		rows: used,
		columns: all.filter((a) => (totals[a] ?? 0) > 0),
		totals,
		emptyAreas: all.filter((a) => (totals[a] ?? 0) === 0),
		withoutArea: used.filter((z) => z.areas.length === 0).length,
		used: used.length,
		unused: Math.max(0, ZONE_LIMIT - used.length)
	};
}
