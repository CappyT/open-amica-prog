export const LOCALES = ['it', 'en', 'fr', 'de', 'es'] as const;
export type Locale = (typeof LOCALES)[number];

/** The languages that have a plain name from the translators. Italian and English come with the schema. */
export const TRANSLATED = ['fr', 'de', 'es'] as const;
export type Translated = (typeof TRANSLATED)[number];

/** Each language in its own language, for the language menu. */
export const LOCALE_NAMES: Record<Locale, string> = {
	it: 'Italiano',
	en: 'English',
	fr: 'Français',
	de: 'Deutsch',
	es: 'Español'
};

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

const TAGS: Record<Locale, string> = { it: 'it-IT', en: 'en-GB', fr: 'fr-FR', de: 'de-DE', es: 'es-ES' };
const tag = (locale: Locale) => TAGS[locale];

/** The calendar day of an instant in a time zone, as yyyy-mm-dd. A zone of undefined is the local one. */
function dayOf(at: Date, timeZone?: string): string {
	return new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit', timeZone }).format(at);
}

/** The clock time of an instant, as hh:mm. */
export function clockTime(iso: string, locale: Locale, timeZone?: string): string {
	return new Intl.DateTimeFormat(tag(locale), { hour: '2-digit', minute: '2-digit', hour12: false, timeZone }).format(new Date(iso));
}

/**
 * Splits an instant into "same day as now" with the time, or a short date with the time.
 * The zone is the one of the browser unless a test gives one.
 */
export function describeWhen(iso: string, nowIso: string, locale: Locale, timeZone?: string): When {
	const at = new Date(iso);
	const time = clockTime(iso, locale, timeZone);
	if (dayOf(at, timeZone) === dayOf(new Date(nowIso), timeZone)) return { kind: 'today', time };
	const date = new Intl.DateTimeFormat(tag(locale), { day: 'numeric', month: 'short', year: 'numeric', timeZone }).format(at);
	return { kind: 'date', text: `${date}, ${time}` };
}

/** Seconds as m:ss, for a countdown. A value below zero counts as zero. */
export function countdown(seconds: number): string {
	const total = Math.max(0, Math.ceil(seconds));
	return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
}

/** An address of the image as 0x0000 with at least four hex digits. */
export function hexAddress(address: number): string {
	return '0x' + address.toString(16).toUpperCase().padStart(4, '0');
}
