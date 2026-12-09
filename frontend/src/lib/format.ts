export const LOCALES = ['it', 'en'] as const;
export type Locale = (typeof LOCALES)[number];

/** The first language of the list that the page has, else Italian, the reference text. */
export function detectLocale(languages: readonly string[]): Locale {
	for (const language of languages) {
		const base = language.slice(0, 2).toLowerCase();
		const match = LOCALES.find((l) => l === base);
		if (match) return match;
	}
	return 'it';
}

/** Replaces {name} in a text with the value of the parameter. */
export function interpolate(text: string, params?: Record<string, string | number>): string {
	if (!params) return text;
	return text.replace(/\{(\w+)\}/g, (whole, name: string) => (name in params ? String(params[name]) : whole));
}

export type When = { kind: 'today'; time: string } | { kind: 'date'; text: string };

/** Splits a UTC instant into "same day as now" with the time, or a short date with the time. */
export function describeWhen(iso: string, nowIso: string, locale: Locale): When {
	const tag = locale === 'en' ? 'en-GB' : 'it-IT';
	const at = new Date(iso);
	const now = new Date(nowIso);
	const time = new Intl.DateTimeFormat(tag, { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'UTC' }).format(at);
	if (at.toISOString().slice(0, 10) === now.toISOString().slice(0, 10)) return { kind: 'today', time };
	const date = new Intl.DateTimeFormat(tag, { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(at);
	return { kind: 'date', text: `${date}, ${time}` };
}
