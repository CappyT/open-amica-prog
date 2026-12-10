<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import { LOCALE_NAMES, LOCALES, type Locale } from './format.ts';
	import { t } from './i18n.svelte.ts';
	import { prefs } from './prefs.svelte.ts';
	import Icon from './Icon.svelte';
	import SessionState from './SessionState.svelte';

	const asLocale = (value: string): Locale => LOCALES.find((l) => l === value) ?? 'it';
	const route = $derived(page.route.id ?? '/');
</script>

<header class="top">
	<div class="brand">{t('app.name')}</div>
	<nav class="tabs" aria-label={t('nav.label')}>
		<a href={resolve('/')} aria-current={route === '/' ? 'page' : undefined}>{t('nav.status')}</a>
		<a href={resolve('/programmazione')} aria-current={route.startsWith('/programmazione') ? 'page' : undefined}>{t('nav.programming')}</a>
		<a href={resolve('/cronologia')} class="t-phone" aria-current={route.startsWith('/cronologia') ? 'page' : undefined}>{t('nav.history')}</a>
		<span class="inert" aria-disabled="true">{t('nav.events')}</span>
		<span class="inert" aria-disabled="true">{t('nav.test')}</span>
	</nav>
	<div class="state">
		{#if app.session !== 'closed'}<SessionState state={app.session} chip />{/if}
		<button class="btn quiet guide" popovertarget="guida" aria-label={t('guide.title')}><Icon name="help" /><span>{t('guide.title')}</span></button>
		<select class="langsel" aria-label={t('nav.lang')} value={prefs.locale} onchange={(e) => prefs.setLocale(asLocale(e.currentTarget.value))}>
			{#each LOCALES as code (code)}<option value={code} lang={code}>{LOCALE_NAMES[code]}</option>{/each}
		</select>
	</div>
</header>
