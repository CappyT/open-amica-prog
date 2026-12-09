<script lang="ts">
	import { page } from '$app/state';
	import '../app.css';
	import { app } from '#lib/app.svelte.ts';
	import Guide from '#lib/Guide.svelte';
	import Icon from '#lib/Icon.svelte';
	import { t } from '#lib/i18n.svelte.ts';
	import OperationPanel from '#lib/OperationPanel.svelte';
	import { prefs } from '#lib/prefs.svelte.ts';
	import Timeline from '#lib/Timeline.svelte';
	import TopBar from '#lib/TopBar.svelte';

	let { children } = $props();

	$effect(() => {
		document.documentElement.lang = prefs.locale;
	});

	$effect(() => app.start());
</script>

<svelte:head>
	<title>{t('app.name')}</title>
</svelte:head>

<a class="skip" href="#main-content" onclick={(e) => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}>{t('nav.skip')}</a>
<TopBar />
<Guide />
{#if app.offline}
	<div class="offline" role="alert" data-testid="offline">
		<Icon name="unplug" />
		<span><b>{t('offline.title')}</b> {t('offline.text')}</span>
		<button class="btn sm" onclick={() => app.refresh()}><Icon name="refresh" /> {t('offline.retry')}</button>
	</div>
{/if}
<div class="frame" class:show-tl={page.route.id === '/cronologia'}>
	<Timeline />
	<main id="main-content" tabindex="-1">
		<div class="wrap">
			<OperationPanel />
			{@render children()}
		</div>
	</main>
</div>
