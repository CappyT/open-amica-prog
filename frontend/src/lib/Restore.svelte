<script lang="ts">
	import { api, ApiError } from './api.ts';
	import { app } from './app.svelte.ts';
	import { countDanger } from './diffgroup.ts';
	import DiffView from './DiffView.svelte';
	import { hexAddress } from './format.ts';
	import { t, when } from './i18n.svelte.ts';
	import { prefs } from './prefs.svelte.ts';
	import { namesOf } from './schema.ts';
	import type { Plan, SnapshotValues } from './types.ts';

	interface Props {
		/** The snapshot to restore. */
		target: string;
		/** The state that the panel holds: the newest snapshot, unless the page says another. */
		base: string;
		onstarted: () => void;
	}
	let { target, base, onstarted }: Props = $props();

	let plan = $state<Plan | null>(null);
	let error = $state<string | null>(null);
	let names = $state<SnapshotValues | null>(null);
	let verifyAfter = $state<boolean | null>(null);
	let revealed = $state(false);
	let confirmed = $state(false);
	let starting = $state(false);

	const index = $derived(app.schema);
	const dangerous = $derived(plan ? countDanger(plan.changes) : 0);
	const compared = $derived(app.alignment && app.alignment.snapshot === base && app.alignment.identical ? app.alignment : null);
	const baseInfo = $derived(app.snapshots.find((s) => s.id === base) ?? null);

	$effect(() => {
		void app.ensureSchema().catch(() => undefined);
		api.settings().then((s) => (verifyAfter = s.verify_after_write), () => (verifyAfter = null));
	});

	$effect(() => {
		const b = base;
		names = null;
		app.values(b).then((v) => b === base && (names = v), () => undefined);
	});

	$effect(() => {
		const [b, tg, codes] = [base, target, revealed];
		plan = null;
		error = null;
		confirmed = false;
		api.plan(b, tg, codes).then(
			(p) => b === base && tg === target && (plan = p),
			(e: unknown) => (error = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e))
		);
	});

	const sectionList = (keys: string[]) =>
		keys
			.map((key) => {
				const section = app.schema?.schema.sections.find((s) => s.key === key);
				return section ? namesOf(section, prefs.locale).main : key;
			})
			.join(', ');

	async function start() {
		error = null;
		starting = true;
		try {
			await app.startRestore(base, target);
			onstarted();
		} catch (e) {
			error = e instanceof ApiError ? `${e.code}: ${e.message}` : String(e);
		} finally {
			starting = false;
		}
	}
</script>

<section class="restore" data-testid="restore" aria-labelledby="restore-title">
	<h2 id="restore-title">{t('restore.open')}</h2>
	{#if error}
		<p class="warnbox" role="alert">{error}</p>
	{:else if !plan || !index}
		<p class="dim">{t('restore.loading')}</p>
	{:else if plan.nothing_to_write}
		<p data-testid="restore-nothing"><b>{t('restore.empty')}</b></p>
	{:else}
		<dl class="ev plan" data-testid="restore-plan">
			<dt>{t('restore.from')}</dt>
			<dd>
				{#if compared}
					{t('restore.from.same', { id: base, when: when(compared.at) })}
				{:else}
					{t('restore.from.unchecked', { id: base })}
				{/if}
			</dd>
			<dt>{t('restore.to')}</dt>
			<dd>{t('restore.to.value', { id: target })}</dd>
			<dt>{t('restore.writes')}</dt>
			<dd data-testid="restore-writes">{t('restore.writes.value', { sections: sectionList(plan.sections), blocks: plan.blocks, bytes: plan.bytes })}</dd>
			{#if plan.not_written.length > 0}
				<dt>{t('restore.notWritten')}</dt>
				<dd class="mono" data-testid="restore-not-written">{plan.not_written.map((r) => `${hexAddress(r.address)} (${t('diff.bytes', { n: r.length })})`).join(', ')}</dd>
			{/if}
			{#if verifyAfter !== null}
				<dt>{t('restore.readback')}</dt>
				<dd data-testid="restore-readback" data-on={verifyAfter}>{verifyAfter ? t('value.yes') : t('value.no')}</dd>
			{/if}
		</dl>

		<DiffView
			diff={plan}
			{index}
			{names}
			minus={t('restore.minus')}
			plus={t('restore.plus')}
			{revealed}
			onreveal={() => (revealed = !revealed)}
		/>

		<div class="gate">
			<label class="chk">
				<input class="sr" type="checkbox" data-testid="restore-confirm" bind:checked={confirmed} />
				<span class="box" aria-hidden="true"></span>
				<span>{dangerous > 0 ? t('restore.confirm.danger', { n: plan.changes.length, d: dangerous }) : t('restore.confirm', { n: plan.changes.length })}</span>
			</label>
			<button class="btn primary" data-action="restore-go" disabled={!confirmed || starting || app.running || !app.configured} onclick={start}>{t('restore.go')}</button>
		</div>
	{/if}
</section>
