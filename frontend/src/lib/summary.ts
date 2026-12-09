import { buildMatrix, ZONE_LIMIT } from './matrix.ts';
import { isInUse } from './schema.ts';
import type { TableValues } from './types.ts';

type Tables = Record<string, TableValues | undefined>;

function usedOf(tables: Tables, key: string): number {
	return (tables[key]?.rows ?? []).filter((row) => isInUse(key, row)).length;
}

const sizeOf = (tables: Tables, key: string): number => tables[key]?.rows.length ?? 0;

/**
 * The numbers of the count text of a section, from the decoded tables of a snapshot. The keys
 * a, b and c are the parameters of the text "sec.N.count" in the dictionaries.
 */
export function sectionCounts(section: string, tables: Tables): Record<string, number> {
	switch (section) {
		case 'zones':
			return { a: buildMatrix(tables.zones?.rows ?? []).used, b: ZONE_LIMIT };
		case 'special_alarms':
			return { a: sizeOf(tables, 'special_alarms') };
		case 'communicator':
			return { a: usedOf(tables, 'phone_numbers'), b: sizeOf(tables, 'phone_numbers') };
		case 'sms_messages':
			return { a: (tables.sms_event_messages?.rows ?? []).filter((r) => r.text !== '').length };
		case 'digital_transmission':
			return { a: usedOf(tables, 'central_numbers') };
		case 'general_functions':
			return { a: Object.keys(tables.general_functions?.rows[0] ?? {}).length };
		case 'codes':
			return { a: usedOf(tables, 'user_codes') };
		case 'outputs':
			return { a: usedOf(tables, 'outputs'), b: sizeOf(tables, 'outputs') };
		case 'bus_modules': {
			const installed = (key: string) => (tables[key]?.rows ?? []).filter((r) => r.installed === true).length;
			return { a: installed('keypads'), b: installed('sirens'), c: installed('inserters') };
		}
		case 'time_programs':
			return { a: usedOf(tables, 'time_programs'), b: sizeOf(tables, 'time_programs') };
		case 'scenarios':
			return { a: usedOf(tables, 'scenarios'), b: sizeOf(tables, 'scenarios') };
		case 'rooms':
			return { a: usedOf(tables, 'rooms'), b: sizeOf(tables, 'rooms') };
		default:
			return {};
	}
}
