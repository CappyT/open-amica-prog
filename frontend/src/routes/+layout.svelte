<script lang="ts">
	import { page } from '$app/state';
	import '../app.css';
	import { app } from '#lib/app.svelte.ts';
	import Guide from '#lib/Guide.svelte';
	import { t } from '#lib/i18n.svelte.ts';
	import { prefs } from '#lib/prefs.svelte.ts';
	import Timeline from '#lib/Timeline.svelte';
	import TopBar from '#lib/TopBar.svelte';
	import Tray from '#lib/Tray.svelte';

	let { children } = $props();

	$effect(() => {
		document.documentElement.lang = prefs.locale;
	});
</script>

<svelte:head>
	<title>{t('app.name')}</title>
</svelte:head>

<a class="skip" href="#main-content" onclick={(e) => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}>{t('nav.skip')}</a>
<TopBar />
<Guide />
<div class="frame" class:show-tl={page.route.id === '/backup'}>
	<Timeline />
	<main id="main-content" tabindex="-1">
		<div class="wrap">
			{@render children()}
			<p class="compnote">
				{t('footer.synthetic')}
				<button class="linkbtn" onclick={() => (app.firstRun = !app.firstRun)}>{t('footer.first')}</button>
			</p>
		</div>
		{#if !app.firstRun}<Tray />{/if}
	</main>
</div>
