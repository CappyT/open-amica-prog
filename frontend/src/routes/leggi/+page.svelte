<script lang="ts">
	import { resolve } from '$app/paths';
	import { ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { t } from '#lib/i18n.svelte.ts';

	let note = $state('');
	let error = $state<string | null>(null);
	let starting = $state(false);
	const canStart = $derived(app.configured && !app.running && !starting);

	async function start(event: SubmitEvent) {
		event.preventDefault();
		error = null;
		starting = true;
		try {
			await app.startRead(note.trim());
			note = '';
		} catch (e) {
			error = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		} finally {
			starting = false;
		}
	}
</script>

<section>
	<div class="head">
		<div>
			<h1>{t('read.title')}</h1>
		</div>
	</div>

	{#if !app.configured && app.status}
		<p class="warnbox" role="alert">{t('notconf.text')} <a href={resolve('/')}>{t('read.toStatus')}</a></p>
	{/if}

	<form class="readform" onsubmit={start}>
		<label class="fl" for="read-note">{t('read.note')}</label>
		<input id="read-note" type="text" maxlength="1000" bind:value={note} autocomplete="off" />
		{#if error}<p class="errline" role="alert">{error}</p>{/if}
		<div class="acts">
			<button class="btn primary" type="submit" data-action="read" disabled={!canStart}>{t('read.start')}</button>
			{#if app.running}<span class="dim">{t('read.running')}</span>{/if}
		</div>
	</form>
</section>
