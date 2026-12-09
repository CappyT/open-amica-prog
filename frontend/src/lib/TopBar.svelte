<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import { t } from './i18n.svelte.ts';
	import { prefs } from './prefs.svelte.ts';
	import SessionState from './SessionState.svelte';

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
		<button class="btn quiet guide" popovertarget="guida">{t('guide.title')}</button>
		<button class="btn quiet lang" lang={prefs.locale === 'it' ? 'en' : 'it'} aria-label={t('nav.lang')} onclick={() => prefs.setLocale(prefs.locale === 'it' ? 'en' : 'it')}>
			{t('nav.langShort')}
		</button>
	</div>
</header>
