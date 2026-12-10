import type { Locale } from './format.ts';
import { choiceName, namesOf } from './schema.ts';
import type { SchemaParam, Value } from './types.ts';

export interface ValueTexts {
	yes: string;
	no: string;
	/** An empty bitset. */
	none: string;
	/** An empty list of areas. */
	noneArea: string;
	/** An empty text. */
	empty: string;
	/** The tail of a long list: "+3 more". */
	more: (n: number) => string;
}

export interface FormatContext {
	locale: Locale;
	texts: ValueTexts;
	/** Names of the areas, first area first. An empty name stays empty. */
	areaNames: readonly string[];
}

export interface Formatted {
	main: string;
	term: string | null;
	/** True for a text or a list that has no content: shown dim. */
	empty: boolean;
}

/** Units that are words. The schema holds them in Italian. */
const UNITS: Partial<Record<Locale, Record<string, string>>> = {
	en: { mesi: 'months' },
	fr: { mesi: 'mois' },
	de: { mesi: 'Monate' },
	es: { mesi: 'meses' }
};
const LIST_LIMIT = 12;
const AREA_KEY = /(^|_)areas(_\d+)?$/;

export function unitText(unit: string | null, locale: Locale): string {
	if (!unit) return '';
	return UNITS[locale]?.[unit] ?? unit;
}

/** The parameters whose bit numbers are the numbers of the areas. */
export function isAreaList(param: SchemaParam): boolean {
	return param.kind === 'bitset' && param.choices.length === 0 && AREA_KEY.test(param.key);
}

export function areaLabel(n: number, areaNames: readonly string[]): string {
	const name = areaNames[n - 1]?.trim();
	return name ? `${n} ${name}` : String(n);
}

function listOf(items: string[], ctx: FormatContext): string {
	if (items.length <= LIST_LIMIT) return items.join(', ');
	return items.slice(0, LIST_LIMIT).join(', ') + ', ' + ctx.texts.more(items.length - LIST_LIMIT);
}

/** The names of the members of a bitset, in bit order, with no limit. */
export function bitsetLabels(param: SchemaParam, value: Value, ctx: FormatContext): string[] {
	const bits = Array.isArray(value) ? value : [];
	const area = isAreaList(param);
	return bits.map((n) => {
		if (area) return areaLabel(n, ctx.areaNames);
		const choice = param.choices.find((c) => c.raw === n);
		return choice ? choiceName(choice, ctx.locale) : String(n);
	});
}

/** A decoded value as text, with the choice label and the unit (DIRECTION: values carry their name). */
export function formatValue(param: SchemaParam, value: Value, ctx: FormatContext): Formatted {
	const plain = (main: string, term: string | null = null, empty = false): Formatted => ({ main, term, empty });
	switch (param.kind) {
		case 'bool':
			return plain(value === true ? ctx.texts.yes : ctx.texts.no);
		case 'enum': {
			const choice = param.choices.find((c) => c.raw === value);
			if (!choice) return plain(String(value));
			const names = namesOf(choice, ctx.locale);
			return plain(names.main, names.term);
		}
		case 'bitset': {
			const labels = bitsetLabels(param, value, ctx);
			if (labels.length === 0) return plain(isAreaList(param) ? ctx.texts.noneArea : ctx.texts.none, null, true);
			return plain(listOf(labels, ctx));
		}
		case 'text':
		case 'digits': {
			const s = value === null || value === undefined ? '' : String(value);
			return s === '' ? plain(ctx.texts.empty, null, true) : plain(s);
		}
		case 'int': {
			const unit = unitText(param.unit, ctx.locale);
			return plain(unit ? `${value} ${unit}` : String(value));
		}
	}
}
