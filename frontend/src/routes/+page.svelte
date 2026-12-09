<script lang="ts">
	import { resolve } from '$app/paths';
	import { api, ApiError } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import ConnectionField from '#lib/ConnectionField.svelte';
	import { clockTime, countdown } from '#lib/format.ts';
	import Icon from '#lib/Icon.svelte';
	import { t, when, type Key } from '#lib/i18n.svelte.ts';
	import { errorKeys } from '#lib/operation.ts';
	import { prefs } from '#lib/prefs.svelte.ts';
	import SectionList from '#lib/SectionList.svelte';
	import SessionState from '#lib/SessionState.svelte';
	import { SESSION } from '#lib/session.ts';
	import type { SnapshotValues, Settings } from '#lib/types.ts';

	const steps = [1, 2, 3] as const;
	const latest = $derived(app.latest);
	const aligned = $derived(app.alignedLatest);
	const sessionError = $derived(app.status?.session.error ?? null);
	const remaining = $derived(app.lockRemaining);
	const testOp = $derived(app.operation?.kind === 'test' && app.operation.state !== 'running' ? app.operation : null);
	const sectionCount = $derived(app.schema?.schema.sections.length ?? 12);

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
			<button class="btn" data-action="verify" disabled={!canAct} onclick={() => run(() => app.startVerify(latest.id))}>
				<Icon name="compare" /> {t('status.compare')}
			</button>
		{/if}
	</div>

	{#if actionError}<p class="panel warnbox" role="alert">{actionError}</p>{/if}

	{#if app.status && !app.configured}
		<section class="panel notconf" aria-label={t('notconf.title')} data-testid="not-configured">
			<h2><Icon name="warning" /> {t('notconf.title')}</h2>
			<p>{t('notconf.text')}</p>
			<p class="dim">{t('notconf.note')}</p>
		</section>
	{/if}

	{#if app.firstRun && app.configured}
		<section class="panel intro" aria-label={t('intro.label')}>
			<h2>{t('intro.title')}</h2>
			<p>{t('intro.text')}</p>
			<ol class="how">
				{#each steps as n (n)}
					<li><b>{t(`guide.step${n}.name` as Key)}</b><span>{t(`guide.step${n}.text` as Key)}</span></li>
				{/each}
			</ol>
			<div class="acts">
				<a class="btn primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.empty.action')}</a>
				<button class="btn" popovertarget="guida"><Icon name="help" /> {t('intro.guide')}</button>
			</div>
		</section>
	{/if}

	<ul class="panel facts">
		<li data-fact="link">
			<span class="k">{t('fact.link.k')}</span>
			<span class="v">
				<SessionState state={app.session} />
				<span>{t(SESSION[app.session].text)}</span>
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
		<li data-fact="write">
			<span class="k">{t('fact.write.k')}</span>
			<span class="v">
				{#if remaining === null}
					<b><Icon name="lock" /> {t('fact.write.locked')}</b><span>{t('fact.write.lockedText')}</span>
				{:else}
					<b class="warnv"><Icon name="unlock" /> {t('fact.write.unlocked')}</b>
					<span>{t('fact.write.unlockedText', { time: clockTime(new Date(app.now + remaining * 1000).toISOString(), prefs.locale), left: countdown(remaining) })}</span>
				{/if}
			</span>
			<button class="btn sm" onclick={() => run(() => app.setWriteLock(app.writeLocked))}>{app.writeLocked ? t('lock.unlock') : t('lock.lock')}</button>
		</li>
		<li data-fact="backup">
			<span class="k">{t('fact.backup.k')}</span>
			{#if !latest}
				<span class="v"><b>{t('fact.backup.never')}</b><span>{t('fact.backup.neverText')}</span></span>
			{:else if aligned?.identical}
				<span class="v">
					<b class="okv"><Icon name="check" /> {t('fact.backup.same')}</b>
					<span>{t('fact.backup.text', { when: when(aligned.at), id: aligned.snapshot, n: sectionCount })}</span>
				</span>
			{:else if aligned}
				<span class="v">
					<b class="warnv"><Icon name="diff" /> {t('snap.diff', { n: aligned.count })}</b>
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
				<div class="panel empty">
					<b>{t('sections.empty.title')}</b>
					<p>{t('sections.empty.text')}</p>
				</div>
			{:else if app.schema}
				<SectionList index={app.schema} {values} />
			{/if}
		</div>
	</div>
</section>
