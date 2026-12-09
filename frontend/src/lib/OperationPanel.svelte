<script lang="ts">
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import { countdown } from './format.ts';
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import { blockPercent, errorKeys, panelVisible, stepLabel } from './operation.ts';
	import type { Operation } from './types.ts';

	const op = $derived(app.operation);
	const visible = $derived(panelVisible(op, app.dismissed));
	const busy = $derived(op?.state === 'running' && op.busy !== null);
	const remaining = $derived(app.busyRemaining);
	let cancelError = $state<string | null>(null);

	function title(o: Operation, isBusy: boolean): Key {
		if (o.state === 'running') return `op.title.${isBusy ? 'busy' : 'running'}.${o.kind}` as Key;
		return `op.title.${o.state}.${o.kind}` as Key;
	}

	async function cancel() {
		cancelError = null;
		try {
			await app.cancel();
		} catch (error) {
			cancelError = error instanceof Error ? error.message : String(error);
		}
	}
</script>

{#if op && visible}
	{@const failed = op.state === 'failed'}
	<div class="op" class:bad={failed} data-op={op.state} data-kind={op.kind} role={failed ? 'alert' : 'status'}>
		<div class="op-head">
			<strong>
				<Icon name={failed ? 'octagon' : busy ? 'ban' : op.state === 'done' ? 'check' : op.state === 'cancelled' ? 'close' : 'activity'} />
				{t(title(op, busy))}
			</strong>
			{#if op.state === 'running'}
				<button class="btn sm" data-action="cancel" onclick={cancel}>{t('action.cancel')}</button>
			{:else}
				<button class="btn sm" data-action="dismiss" onclick={() => app.dismiss(op)}>{t(failed ? 'action.understood' : 'action.close')}</button>
			{/if}
		</div>

		{#if busy && op.busy}
			<p>
				{#if remaining !== null}
					{t('op.busy.next', { s: countdown(remaining), n: op.busy.attempt, total: op.busy.attempts })}
				{:else}
					{t('op.busy.trying', { n: op.busy.attempt, total: op.busy.attempts })}
				{/if}
			</p>
			<p class="do">{t('op.busy.do', { total: op.busy.attempts })}</p>
		{/if}

		{#if failed && op.error}
			{@const keys = errorKeys(op.error)}
			<p>{t(keys.what)}</p>
			<p class="do">{t('op.todo')} {t(keys.todo)}</p>
			<p class="code"><span class="mono">{op.error.code}</span> {op.error.message}</p>
		{:else if op.state === 'cancelled'}
			<p>{t('op.cancelled.text')}</p>
		{:else if op.state === 'done' && op.result}
			{#if 'duration_s' in op.result}
				<p>
					{t('op.done.read', { id: op.result.snapshot.id })}
					<a href={resolve('/cronologia/[id]', { id: op.result.snapshot.id })}>{t('op.done.open')}</a>
				</p>
			{:else if 'read_at' in op.result}
				{#if op.result.identical}
					<p>{t('op.done.same', { id: op.result.snapshot })}</p>
				{:else}
					<p>
						{t('op.done.differs', { n: op.result.changes?.length ?? 0, id: op.result.snapshot })}
						<a href={resolve('/cronologia/[id]', { id: op.result.snapshot }) + '?vs=panel'}>{t('op.done.see')}</a>
					</p>
				{/if}
			{/if}
		{/if}
		{#if cancelError}<p class="code" role="alert">{cancelError}</p>{/if}

		<ol class="track" aria-label={t('op.steps')}>
			{#each op.steps as step (step.id)}
				<li class={step.state === 'active' ? 'now' : step.state} data-step={step.id} data-state={step.state}>
					{t(stepLabel(op.kind, step.id))}
					{#if step.state !== 'pending'}<span class="st">{t(`op.state.${step.state}` as Key)}</span>{/if}
				</li>
			{/each}
		</ol>
		{#if op.blocks.total > 0 && op.steps.some((s) => s.id === 'read' && s.state !== 'pending')}
			{@const pct = blockPercent(op.blocks.done, op.blocks.total)}
			<div class="prog">
				<progress max={op.blocks.total} value={op.blocks.done} aria-label={t('op.blocks.label')}></progress>
				<span>{t('op.blocks', { done: op.blocks.done, total: op.blocks.total, pct })}</span>
			</div>
		{/if}
	</div>
{/if}
