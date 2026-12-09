<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import { countdown } from './format.ts';
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import { prefs } from './prefs.svelte.ts';
	import SessionState from './SessionState.svelte';

	const route = $derived(page.route.id ?? '/');
	const remaining = $derived(app.lockRemaining);
	let lockError = $state(false);

	async function toggleLock() {
		lockError = false;
		try {
			await app.setWriteLock(app.writeLocked);
		} catch {
			lockError = true;
		}
	}
</script>

<header class="top" class:unlocked={!app.writeLocked}>
	<div class="brand">{t('app.name')}</div>
	<nav class="tabs" aria-label={t('nav.label')}>
		<a href={resolve('/')} aria-current={route === '/' ? 'page' : undefined}>{t('nav.status')}</a>
		<a href={resolve('/programmazione')} aria-current={route.startsWith('/programmazione') ? 'page' : undefined}>{t('nav.programming')}</a>
		<a href={resolve('/cronologia')} class="t-phone" aria-current={route.startsWith('/cronologia') ? 'page' : undefined}>{t('nav.history')}</a>
		<span class="inert" aria-disabled="true">{t('nav.events')}</span>
		<span class="inert" aria-disabled="true">{t('nav.test')}</span>
	</nav>
	<div class="state">
		<button class="btn sm guide" popovertarget="guida" aria-label={t('guide.title')}>
			<Icon name="help" /> <span>{t('guide.title')}</span>
		</button>
		<SessionState state={app.session} chip />
		{#if remaining === null}
			<span class="chip" data-lock="locked"><Icon name="lock" /> {t('lock.locked')}</span>
		{:else}
			<span class="chip unl" data-lock="unlocked"><Icon name="unlock" /> {t('lock.unlocked', { time: countdown(remaining) })}</span>
		{/if}
		<button class="btn sm" data-action="lock" onclick={toggleLock} disabled={app.status === null}>
			{app.writeLocked ? t('lock.unlock') : t('lock.lock')}
		</button>
		{#if lockError}<span class="chip bad" role="alert">{t('lock.error')}</span>{/if}
		<button class="btn sm lang" lang={prefs.locale === 'it' ? 'en' : 'it'} aria-label={t('nav.lang')} onclick={() => prefs.setLocale(prefs.locale === 'it' ? 'en' : 'it')}>
			{t('nav.langShort')}
		</button>
	</div>
</header>
