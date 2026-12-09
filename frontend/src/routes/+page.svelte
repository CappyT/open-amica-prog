<script lang="ts">
	import { resolve } from '$app/paths';
	import { api, ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import ConnectionField from '#lib/ConnectionField.svelte';
	import Icon from '#lib/Icon.svelte';
	import { t, when } from '#lib/i18n.svelte.ts';
	import { errorKeys } from '#lib/operation.ts';
	import SectionList from '#lib/SectionList.svelte';
	import SessionState from '#lib/SessionState.svelte';
	import { SESSION } from '#lib/session.ts';
	import type { SnapshotValues, Settings } from '#lib/types.ts';

	const latest = $derived(app.latest);
	const aligned = $derived(app.alignedLatest);
	const sessionError = $derived(app.status?.session.error ?? null);
	const testOp = $derived(app.operation?.kind === 'test' && app.operation.state !== 'running' ? app.operation : null);

	let settings = $state<Settings | null>(null);
	let settingsError = $state<string | null>(null);
	let shown = $state(false);
	let values = $state<SnapshotValues | null>(null);
	let actionError = $state<string | null>(null);

	async function loadSettings(codes: boolean) {
		try {
			settings = await api.settings(codes);
			settingsError = null;
		} catch (error) {
			settingsError = error instanceof Error ? error.message : String(error);
		}
	}

	$effect(() => {
		void loadSettings(false);
		void app.ensureSchema().catch(() => undefined);
	});

	$effect(() => {
		const id = latest?.id;
		values = null;
		if (id) app.values(id).then((v) => id === app.latest?.id && (values = v), () => undefined);
	});

	async function toggleCodes() {
		shown = !shown;
		await loadSettings(shown);
	}

	async function run(action: () => Promise<unknown>) {
		actionError = null;
		try {
			await action();
		} catch (error) {
			actionError = error instanceof ApiError ? `${error.code}: ${error.message}` : String(error);
		}
	}

	const canAct = $derived(app.configured && !app.running);
	const fields = $derived(
		settings
			? ([
					['ip', settings.host, false],
					['port', String(settings.port), false],
					['tech', settings.technician_code, true],
					['remote', settings.remote_code, true]
				] as const)
			: []
	);
</script>

<section>
	<div class="head">
		<div>
			<h1>{t('status.title')}</h1>
			{#if latest}
				<p>{t('status.lead.used', { when: when(latest.created_at), fw: latest.firmware, hw: latest.hardware })}</p>
			{:else if app.snapshotsLoaded}
				<p>{t('status.lead.first')}</p>
			{/if}
		</div>
		{#if latest}
			<button class="btn primary" data-action="verify" disabled={!canAct} onclick={() => run(() => app.startVerify(latest.id))}>{t('status.compare')}</button>
		{:else if app.firstRun && app.configured}
			<a class="btn primary" data-testid="first-read" href={resolve('/leggi')}>{t('tl.empty.action')}</a>
		{/if}
	</div>

	{#if actionError}<p class="warnbox" role="alert">{actionError}</p>{/if}

	{#if app.status && !app.configured}
		<section class="notconf" aria-label={t('notconf.title')} data-testid="not-configured">
			<h2>{t('notconf.title')}</h2>
			<p>{t('notconf.text')}</p>
		</section>
	{/if}

	<ul class="panel facts">
		<li data-fact="link">
			<span class="k">{t('fact.link.k')}</span>
			<span class="v">
				<SessionState state={app.session} />
				{#if app.session !== 'closed'}<span>{t(SESSION[app.session].text)}</span>{/if}
				{#if sessionError}
					{@const keys = errorKeys(sessionError)}
					<span class="errline" data-testid="session-error">{t(keys.what)} <span class="mono">{sessionError.code}</span> {sessionError.message}</span>
				{/if}
				{#if testOp}
					<span class="testout" data-testid="test-result" role="status">
						{#if testOp.state === 'done' && testOp.result && 'device' in testOp.result}
							<b class="okv"><Icon name="check" /> {t('test.ok')}</b>
							{t('test.device', { model: testOp.result.device.model, fw: testOp.result.device.firmware, hw: testOp.result.device.hardware })}
						{:else if testOp.state === 'cancelled'}
							{t('test.cancelled')}
						{:else if testOp.error}
							<b class="badv"><Icon name="octagon" /> {t('test.failed')}</b>
							{t(errorKeys(testOp.error).what)} <span class="mono">{testOp.error.code}</span>
						{/if}
					</span>
				{/if}
			</span>
			<button class="btn sm" data-action="test" disabled={!canAct} onclick={() => run(() => app.startTest())}>{t('fact.link.try')}</button>
		</li>
		<li data-fact="backup">
			<span class="k">{t('fact.backup.k')}</span>
			{#if !latest}
				<span class="v"><b>{t('fact.backup.never')}</b></span>
			{:else if aligned?.identical}
				<span class="v">
					<b class="okv"><Icon name="check" /> {t('fact.backup.same')}</b>
					<span>{t('fact.backup.text', { when: when(aligned.at), id: aligned.snapshot })}</span>
				</span>
			{:else if aligned}
				<span class="v">
					<b class="warnv">{t('snap.diff', { n: aligned.count })}</b>
					<span>
						{t('fact.backup.differs', { when: when(aligned.at), id: aligned.snapshot })}
						<a href={resolve('/cronologia/[id]', { id: aligned.snapshot }) + '?vs=panel'}>{t('op.done.see')}</a>
					</span>
				</span>
			{:else}
				<span class="v"><b>{t('fact.backup.unchecked')}</b><span>{t('fact.backup.uncheckedText', { id: latest.id, when: when(latest.created_at) })}</span></span>
			{/if}
			<span></span>
		</li>
	</ul>

	<div class="cols">
		<div>
			<h2>{t('conn.title')}</h2>
			<div class="panel conn" data-testid="connection">
				{#each fields as [id, value, secret] (id)}
					<ConnectionField {id} {value} {secret} {shown} name="connection-help" ontoggle={toggleCodes} />
				{/each}
				{#if settingsError}<p class="errline" role="alert">{settingsError}</p>{/if}
			</div>
			<p class="lockhint">{t('conn.readonly')}</p>
		</div>
		<div>
			<h2>{t('sections.title')}</h2>
			{#if !latest}
				<div class="empty">
					<b>{t('sections.empty.title')}</b>
				</div>
			{:else if app.schema}
				<SectionList index={app.schema} {values} />
			{/if}
		</div>
	</div>
</section>
