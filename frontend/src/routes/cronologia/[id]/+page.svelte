<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { api, ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { routeQuery } from '#lib/query.ts';
	import DiffView from '#lib/DiffView.svelte';
	import Icon from '#lib/Icon.svelte';
	import Restore from '#lib/Restore.svelte';
	import { t, when } from '#lib/i18n.svelte.ts';
	import type { DiffResult, SnapshotValues } from '#lib/types.ts';

	const id = $derived(page.params.id ?? '');
	const vs = $derived(routeQuery(page.url).get('vs') ?? '');
	// "?restore=1&base=<id>" opens the restore of a backup over a known state: the link of a write result.
	const restoreQuery = $derived(routeQuery(page.url).get('restore') === '1');
	const restoreBase = $derived(routeQuery(page.url).get('base') || app.latest?.id || '');
	const snapshot = $derived(app.snapshots.find((s) => s.id === id) ?? null);
	const others = $derived(app.snapshots.filter((s) => s.id !== id));
	const index = $derived(app.schema);

	let noteDraft = $state('');
	let noteError = $state<string | null>(null);
	let noteSaved = $state(false);
	let exporting = $state(false);
	let deleting = $state(false);
	let restoring = $state(false);
	let actionError = $state<string | null>(null);
	let names = $state<SnapshotValues | null>(null);
	let revealed = $state(false);
	let snapshotDiff = $state<DiffResult | null>(null);
	let diffError = $state<string | null>(null);
	let panelDiff = $state<DiffResult | null>(null);

	// A verify result of this snapshot, from the last operation of the backend.
	const verifyOp = $derived(
		app.operation?.kind === 'verify' && app.operation.state === 'done' && app.operation.result && 'read_at' in app.operation.result && app.operation.result.snapshot === id
			? app.operation
			: null
	);
	const verifyDiff = $derived<DiffResult | null>(verifyOp && verifyOp.result && 'read_at' in verifyOp.result ? verifyOp.result : null);

	$effect(() => {
		void app.ensureSchema().catch(() => undefined);
	});

	const savedNote = $derived(snapshot?.note ?? '');
	$effect(() => {
		noteDraft = savedNote;
	});

	// Leaving a snapshot closes its dialogs and its unmasked values.
	$effect(() => {
		void id;
		noteSaved = false;
		exporting = deleting = false;
		restoring = restoreQuery;
		revealed = false;
		panelDiff = null;
	});

	$effect(() => {
		const current = id;
		names = null;
		if (current) app.values(current).then((v) => current === id && (names = v), () => undefined);
	});

	$effect(() => {
		const from = id;
		const to = vs;
		snapshotDiff = null;
		diffError = null;
		if (!from || !to || to === 'panel') return;
		const codes = revealed;
		api.diff(from, to, codes).then(
			(d) => from === id && to === vs && (snapshotDiff = d),
			(e: unknown) => (diffError = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e))
		);
	});

	// With the codes shown, ask the backend for the last operation again, unmasked.
	$effect(() => {
		if (vs !== 'panel' || !revealed || !verifyOp) return;
		api.operation(true).then((r) => {
			const result = r.operation?.result;
			if (result && 'read_at' in result) panelDiff = result;
		});
	});

	async function saveNote(event: SubmitEvent) {
		event.preventDefault();
		noteError = null;
		noteSaved = false;
		try {
			await api.setNote(id, noteDraft.trim());
			await app.refreshSnapshots();
			noteSaved = true;
		} catch (e) {
			noteError = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		}
	}

	async function remove() {
		actionError = null;
		try {
			await api.deleteSnapshot(id);
			app.forget(id);
			await app.refreshSnapshots();
			await goto(resolve('/cronologia'));
		} catch (e) {
			actionError = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		}
	}

	function compareWith(value: string) {
		const base = resolve('/cronologia/[id]', { id });
		void goto(value ? `${base}?vs=${encodeURIComponent(value)}` : base, { replace: true, reset: false });
	}

	async function verify() {
		actionError = null;
		try {
			await app.startVerify(id);
		} catch (e) {
			actionError = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		}
	}

	const vsSnapshot = $derived(app.snapshots.find((s) => s.id === vs) ?? null);
	const shownDiff = $derived(vs === 'panel' ? (revealed && panelDiff ? panelDiff : verifyDiff) : snapshotDiff);
</script>

{#if !snapshot}
	<section>
		<div class="head"><div><h1>{t('snap.missing.title')}</h1></div></div>
		<div class="empty">
			<p>{app.snapshotsLoaded ? t('snap.missing.text', { id }) : t('snap.loading')}</p>
			<a class="btn" href={resolve('/cronologia')}>{t('nav.history')}</a>
		</div>
	</section>
{:else}
	<section>
		<div class="head">
			<div>
				<a class="btn sm backlink wide-hide" href={resolve('/cronologia')}><Icon name="back" /> {t('nav.history')}</a>
				<h1>{t('snap.title', { when: when(snapshot.created_at) })}</h1>
			</div>
			<div class="acts">
				<button class="btn" data-action="restore" aria-expanded={restoring} onclick={() => ((restoring = !restoring), (exporting = deleting = false))}>{t('restore.open')}</button>
				<a class="btn" href={resolve('/programmazione') + `?s=${snapshot.id}`}>{t('snap.open')}</a>
				<button class="btn" data-action="export" aria-expanded={exporting} onclick={() => ((exporting = !exporting), (deleting = false))}>{t('snap.export')}</button>
				<button class="btn" data-action="delete" aria-expanded={deleting} onclick={() => ((deleting = !deleting), (exporting = false))}>{t('snap.delete')}</button>
			</div>
		</div>

		{#if exporting}
			<div class="warnbox" role="group" aria-label={t('snap.export')} data-testid="export-warning">
				<p><b>{t('snap.export.warn.title')}</b></p>
				<p>{t('snap.export.warn.text')}</p>
				<div class="acts">
					<a class="btn primary" data-action="export-download" href={api.exportUrl(snapshot.id)} download>{t('snap.export.go')}</a>
					<button class="btn" onclick={() => (exporting = false)}>{t('action.cancel')}</button>
				</div>
			</div>
		{/if}
		{#if deleting}
			<div class="warnbox" role="group" aria-label={t('snap.delete')} data-testid="delete-confirm">
				<p><b>{t('snap.delete.title', { id: snapshot.id })}</b></p>
				<p>{t('snap.delete.text')}</p>
				<div class="acts">
					<button class="btn danger" data-action="delete-confirm" onclick={remove}>{t('snap.delete.go')}</button>
					<button class="btn" onclick={() => (deleting = false)}>{t('action.cancel')}</button>
				</div>
			</div>
		{/if}
		{#if actionError}<p class="warnbox" role="alert">{actionError}</p>{/if}
		{#if restoring && restoreBase}
			<Restore
				target={snapshot.id}
				base={restoreBase}
				onstarted={() => {
					restoring = false;
					window.scrollTo({ top: 0 });
				}}
			/>
		{/if}

		<dl class="panel meta">
			<div><dt>{t('snap.meta.at')}</dt><dd>{when(snapshot.created_at)}</dd></div>
			<div><dt>{t('snap.meta.kind')}</dt><dd>{snapshot.kind === 'automatic' ? t('snap.kind.auto') : t('snap.kind.manual')}</dd></div>
			<div><dt>{t('snap.meta.fw')}</dt><dd>{snapshot.firmware} / {snapshot.hardware}</dd></div>
			<div><dt>{t('snap.meta.id')}</dt><dd class="mono">{snapshot.id}</dd></div>
		</dl>

		<form class="readform" onsubmit={saveNote}>
			<label class="fl" for="snap-note">{t('snap.meta.note')}</label>
			<div class="noterow">
				<input id="snap-note" type="text" maxlength="1000" bind:value={noteDraft} autocomplete="off" />
				<button class="btn" type="submit" data-action="note-save" disabled={noteDraft.trim() === snapshot.note}>{t('action.save')}</button>
			</div>
			{#if noteSaved}<p class="okv" role="status"><Icon name="check" /> {t('snap.note.saved')}</p>{/if}
			{#if noteError}<p class="errline" role="alert">{noteError}</p>{/if}
		</form>

		<h2>{t('snap.compare.title')}</h2>
		<div class="readform">
			<label class="fl" for="compare-with">{t('snap.compare.with')}</label>
			<select id="compare-with" value={vs} onchange={(e) => compareWith(e.currentTarget.value)}>
				<option value="">{t('snap.compare.none')}</option>
				<option value="panel">{t('snap.compare.panel')}</option>
				{#each others as s (s.id)}
					<option value={s.id}>{when(s.created_at)} ({s.id}){s.note ? `, ${s.note}` : ''}</option>
				{/each}
			</select>
		</div>

		{#if vs === 'panel' && !verifyDiff}
			<div class="empty" data-testid="verify-needed">
				<p>{t('snap.compare.panelNeeds')}</p>
				<button class="btn primary" data-action="verify" disabled={!app.configured || app.running} onclick={verify}>{t('snap.compare.panelGo')}</button>
			</div>
		{:else if shownDiff && index}
			<DiffView
				diff={shownDiff}
				{index}
				{names}
				minus={t('diff.minus.snapshot')}
				plus={vs === 'panel' ? t('diff.plus.panel') : t('diff.plus.snapshot', { id: vsSnapshot?.id ?? vs })}
				{revealed}
				onreveal={() => (revealed = !revealed)}
			/>
		{:else if diffError}
			<p class="warnbox" role="alert">{diffError}</p>
		{/if}
	</section>
{/if}
