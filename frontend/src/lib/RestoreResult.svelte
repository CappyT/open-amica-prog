<script lang="ts">
	import { resolve } from '$app/paths';
	import { goto } from '$app/navigation';
	import { app } from './app.svelte.ts';
	import DiffView from './DiffView.svelte';
	import { hexAddress } from './format.ts';
	import { t, type Key } from './i18n.svelte.ts';
	import { errorKeys } from './operation.ts';
	import type { SchemaIndex } from './schema.ts';
	import type { SnapshotValues, WriteResult } from './types.ts';

	let { result }: { result: WriteResult } = $props();

	let index = $state<SchemaIndex | null>(null);
	let names = $state<SnapshotValues | null>(null);
	let revealed = $state(false);

	const outcome = $derived(result.state);
	const nothingWritten = $derived(['busy', 'refused', 'unreachable', 'cancelled', 'error'].includes(outcome));
	const written = $derived(result.segments.filter((s) => s.status !== 'not_written'));
	const bytes = $derived(written.reduce((sum, s) => sum + s.acked_bytes, 0));
	const needsBackup = $derived(['written_not_verified', 'readback_different', 'write_interrupted'].includes(outcome));
	const failure = $derived(nothingWritten && outcome !== 'cancelled' ? errorKeys({ code: result.reason, message: result.message }) : null);

	$effect(() => {
		if (outcome !== 'readback_different') return;
		void app.ensureSchema().then((i) => (index = i), () => undefined);
		const target = result.target;
		void app.values(target).then((v) => target === result.target && (names = v), () => undefined);
	});

	const link = (id: string) => resolve('/cronologia/[id]', { id });

	async function compare() {
		const target = result.target;
		await app.startVerify(target);
		await goto(`${link(target)}?vs=panel`);
	}
	const restoreBackup = () => (result.backup ? `${link(result.backup)}?restore=1&base=${encodeURIComponent(result.target)}` : '');
</script>

<div class="rr" data-testid="restore-result" data-state={outcome}>
	{#if outcome === 'written_not_verified'}
		<p class="errline">{t('restore.line.unverified')}</p>
	{:else if outcome === 'readback_different'}
		<p class="errline">{t('restore.line.different', { id: result.target })}</p>
	{:else if outcome === 'write_interrupted'}
		<p class="errline">{t('restore.line.interrupted')}</p>
	{:else if failure}
		<p>{t(failure.what)}</p>
		<p class="do">{t('op.todo')} {t(failure.todo)}</p>
		<p class="code"><span class="mono">{result.reason}</span> {result.message}</p>
	{/if}

	<dl class="ev">
		{#if !nothingWritten}
			<dt>{t('restore.ev.segments')}</dt>
			<dd>{t('restore.ev.segments.value', { n: result.segments.filter((s) => s.status === 'written').length, bytes })}</dd>
			<dt>{t('restore.ev.end')}</dt>
			<dd data-end={result.end}>{t(`restore.end.${result.end}` as Key)}</dd>
			<dt>{t('restore.ev.readback')}</dt>
			<dd>{t(`restore.readback.${outcome === 'written' && result.verified ? 'same' : outcome === 'written' ? 'off' : 'failed'}` as Key)}</dd>
		{/if}
		{#if result.backup}
			<dt>{t('restore.ev.backup')}</dt>
			<dd><a href={link(result.backup)} data-testid="restore-backup"><span class="mono">{result.backup}</span></a></dd>
		{/if}
	</dl>

	{#if outcome === 'write_interrupted'}
		<ul class="segs" data-testid="restore-segments">
			{#each result.segments as s (s.key)}
				<li data-status={s.status}>
					<span class="mono">{s.key}</span>
					<b>{t(`restore.seg.${s.status}` as Key)}</b>
					<span>{t('restore.seg.bytes', { done: s.acked_bytes, total: s.length })}</span>
					{#if s.in_doubt}<span class="warnv">{t('restore.seg.doubt', { where: hexAddress(s.in_doubt.address), n: s.in_doubt.length })}</span>{/if}
				</li>
			{/each}
		</ul>
	{/if}

	{#if outcome === 'readback_different' && result.readback && index}
		<DiffView
			diff={result.readback}
			{index}
			{names}
			minus={t('restore.readback.minus')}
			plus={t('restore.readback.plus')}
			{revealed}
			onreveal={() => (revealed = !revealed)}
		/>
	{/if}

	{#if result.cancel_too_late}<p class="hint">{t('restore.line.tooLate')}</p>{/if}

	{#if (outcome === 'written' && !result.verified) || needsBackup}
		<div class="acts">
			{#if outcome !== 'readback_different'}
				<button class="btn primary" data-action="restore-verify" disabled={app.running} onclick={compare}>{t('status.compare')}</button>
			{/if}
			{#if needsBackup && result.backup}
				<a class="btn" data-action="restore-backup" href={restoreBackup()}>{t('restore.act.backup')}</a>
			{/if}
		</div>
	{/if}
</div>
