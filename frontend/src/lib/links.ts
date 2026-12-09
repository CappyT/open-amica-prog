import { resolve } from '$app/paths';

/** A link inside the programming browser. The snapshot and the selected element ride in the query. */
export function programLink(section: string, table: string | undefined, query: { s?: string | null; e?: number | null; all?: boolean } = {}): string {
	const base = table
		? resolve('/programmazione/[section]/[[table]]', { section, table })
		: resolve('/programmazione/[section]/[[table]]', { section });
	const params = new URLSearchParams();
	if (query.s) params.set('s', query.s);
	if (query.e !== null && query.e !== undefined) params.set('e', String(query.e));
	if (query.all) params.set('all', '1');
	const text = params.toString();
	return text ? `${base}?${text}` : base;
}
