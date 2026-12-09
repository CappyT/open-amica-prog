<script lang="ts">
	import { resolve } from '$app/paths';
	import { ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Icon from '#lib/Icon.svelte';
	import { t, type Key } from '#lib/i18n.svelte.ts';

	const steps = ['connection', 'read', 'close'] as const;
	let note = $state('');
	let error = $state<string | null>(null);
	let starting = $state(false);
	const canStart = $derived(app.configured && !app.running && !starting);
	const lastRead = $derived(app.operation?.kind === 'read' && app.operation.state === 'done' ? app.operation : null);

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
			<p>{t('read.lead')}</p>
		</div>
	</div>

	{#if !app.configured && app.status}
		<p class="panel warnbox" role="alert">{t('notconf.text')} <a href={resolve('/')}>{t('read.toStatus')}</a></p>
	{/if}

	<ol class="how readsteps">
		{#each steps as s (s)}
			<li><b>{t(`read.step.${s}.name` as Key)}</b><span>{t(`read.step.${s}.text` as Key)}</span></li>
		{/each}
	</ol>

	<form class="panel readform" onsubmit={start}>
		<label class="fl" for="read-note">{t('read.note')} <span class="vt">{t('read.note.hint')}</span></label>
		<input id="read-note" type="text" maxlength="1000" bind:value={note} autocomplete="off" />
		{#if error}<p class="errline" role="alert">{error}</p>{/if}
		<div class="acts">
			<button class="btn primary" type="submit" data-action="read" disabled={!canStart}><Icon name="download" /> {t('read.start')}</button>
			{#if app.running}<span class="dim">{t('read.running')}</span>{/if}
		</div>
	</form>

	{#if lastRead && lastRead.result && 'duration_s' in lastRead.result}
		<p class="lockhint">{t('read.last', { id: lastRead.result.snapshot.id, s: Math.round(lastRead.result.duration_s) })}</p>
	{/if}
</section>
