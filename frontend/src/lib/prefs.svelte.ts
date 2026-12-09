import { detectLocale, LOCALES, type Locale } from './format.ts';
import { readStored, writeStored } from './storage.ts';

const LOCALE_KEY = 'oap.locale';

function initialLocale(): Locale {
	const stored = readStored(LOCALE_KEY);
	const match = LOCALES.find((l) => l === stored);
	if (match) return match;
	return detectLocale(typeof navigator === 'undefined' ? [] : navigator.languages);
}

class Prefs {
	locale = $state<Locale>(initialLocale());

	setLocale(locale: Locale) {
		this.locale = locale;
		writeStored(LOCALE_KEY, locale);
	}
}

export const prefs = new Prefs();
