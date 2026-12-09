<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { api, ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Icon from '#lib/Icon.svelte';
	import { t } from '#lib/i18n.svelte.ts';

	let files = $state<FileList | null>(null);
	let note = $state('');
	let error = $state<string | null>(null);
	let busy = $state(false);

	async function importFile(event: SubmitEvent) {
		event.preventDefault();
		const file = files?.[0];
		if (!file) return;
		error = null;
		busy = true;
		try {
			const snapshot = await api.importSnapshot(file, note.trim());
			await app.refreshSnapshots();
			note = '';
			files = null;
			await goto(resolve('/cronologia/[id]', { id: snapshot.id }));
		} catch (e) {
			error = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		} finally {
			busy = false;
		}
	}
</script>

<section>
	<div class="head">
		<div>
			<h1>{t('history.title')}</h1>
			<p>{t('history.lead')}</p>
		</div>
		<a class="btn primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.empty.action')}</a>
	</div>

	{#if app.firstRun}
		<div class="panel empty">
			<b>{t('backup.empty.title')}</b>
			<p>{t('backup.empty.text')}</p>
		</div>
	{:else if app.snapshotsLoaded}
		<p class="panel empty plainp">{t('history.pick')}</p>
	{/if}

	{#if app.problems.length > 0}
		<section class="panel warnbox" data-testid="problems">
			<b>{t('history.problems')}</b>
			<ul>
				{#each app.problems as p (p.name)}<li><span class="mono">{p.name}</span> {p.reason}</li>{/each}
			</ul>
		</section>
	{/if}

	<h2>{t('import.title')}</h2>
	<form class="panel readform" onsubmit={importFile}>
		<p class="dim">{t('import.text')}</p>
		<label class="fl" for="import-file">{t('import.file')}</label>
		<input id="import-file" type="file" accept=".oapimg" bind:files />
		<label class="fl" for="import-note">{t('read.note')}</label>
		<input id="import-note" type="text" maxlength="1000" bind:value={note} autocomplete="off" />
		{#if error}<p class="errline" role="alert">{error}</p>{/if}
		<div class="acts">
			<button class="btn" type="submit" data-action="import" disabled={busy || !files?.length}><Icon name="upload" /> {t('import.action')}</button>
		</div>
	</form>
</section>
