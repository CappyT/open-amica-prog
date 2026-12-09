<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { routeQuery } from '#lib/query.ts';
	import Icon from '#lib/Icon.svelte';
	import { t } from '#lib/i18n.svelte.ts';
	import SectionList from '#lib/SectionList.svelte';
	import SnapshotPicker from '#lib/SnapshotPicker.svelte';
	import type { SnapshotValues } from '#lib/types.ts';

	const chosen = $derived(routeQuery(page.url).get('s'));
	const snapshotId = $derived(chosen && app.snapshots.some((s) => s.id === chosen) ? chosen : (app.latest?.id ?? null));
	let values = $state<SnapshotValues | null>(null);
	let error = $state<string | null>(null);

	$effect(() => {
		void app.ensureSchema().catch((e: unknown) => (error = e instanceof Error ? e.message : String(e)));
	});

	$effect(() => {
		const id = snapshotId;
		values = null;
		if (id) app.values(id).then((v) => id === snapshotId && (values = v), (e: unknown) => (error = e instanceof Error ? e.message : String(e)));
	});

</script>

<section>
	<div class="head">
		<div>
			<h1>{t('prog.title')}</h1>
			<p>{t('prog.lead')}</p>
		</div>
		<SnapshotPicker value={snapshotId} onchange={(id) => goto(resolve('/programmazione') + `?s=${encodeURIComponent(id)}`, { replace: true, reset: false })} />
	</div>
	{#if app.firstRun}
		<div class="panel empty">
			<b>{t('sections.empty.title')}</b>
			<p>{t('sections.empty.text')}</p>
			<a class="btn primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.empty.action')}</a>
		</div>
	{:else if app.schema}
		<SectionList index={app.schema} {values} snapshot={chosen} />
		<p class="lockhint">{t('prog.readonly')}</p>
	{/if}
	{#if error}<p class="panel warnbox" role="alert">{error}</p>{/if}
</section>
