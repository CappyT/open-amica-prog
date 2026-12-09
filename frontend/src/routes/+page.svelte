<script lang="ts">
	import { app } from '#lib/app.svelte.ts';
	import ConnectionField from '#lib/ConnectionField.svelte';
	import Icon from '#lib/Icon.svelte';
	import { t, when, type Key } from '#lib/i18n.svelte.ts';
	import SectionList from '#lib/SectionList.svelte';
	import SessionState from '#lib/SessionState.svelte';
	import { SESSION } from '#lib/session.ts';
	import {
		SYNTHETIC_CLOCK_AHEAD, SYNTHETIC_CONNECTION, SYNTHETIC_LOCK_AT, SYNTHETIC_NOW, SYNTHETIC_SNAPSHOTS
	} from '#lib/synthetic.ts';

	const latest = SYNTHETIC_SNAPSHOTS[0]!;
	const steps = [1, 2, 3] as const;
</script>

<section>
	<div class="head">
		<div>
			<h1>{t('status.title')}</h1>
			{#if app.firstRun}
				<p>{t('status.lead.first')}</p>
			{:else}
				<p>{t('status.lead.used', { when: when(latest.at, SYNTHETIC_NOW) })}</p>
			{/if}
		</div>
		{#if !app.firstRun}<button class="btn"><Icon name="compare" /> {t('status.compare')}</button>{/if}
	</div>

	{#if app.firstRun}
		<section class="panel intro" aria-label={t('intro.label')}>
			<h2>{t('intro.title')}</h2>
			<p>{t('intro.text')}</p>
			<ol class="how">
				{#each steps as n (n)}
					<li><b>{t(`guide.step${n}.name` as Key)}</b><span>{t(`guide.step${n}.text` as Key)}</span></li>
				{/each}
			</ol>
			<div class="acts">
				<button class="btn primary"><Icon name="download" /> {t('tl.empty.action')}</button>
				<button class="btn" popovertarget="guida"><Icon name="help" /> {t('intro.guide')}</button>
			</div>
		</section>
	{/if}

	<ul class="panel facts">
		<li>
			<span class="k">{t('fact.link.k')}</span>
			<span class="v"><SessionState state={app.session} /><span>{t(SESSION[app.session].text)}</span></span>
			<button class="btn sm">{t('fact.link.try')}</button>
		</li>
		<li>
			<span class="k">{t('fact.write.k')}</span>
			<span class="v">
				{#if app.writeLocked}
					<b><Icon name="lock" /> {t('fact.write.locked')}</b><span>{t('fact.write.lockedText')}</span>
				{:else}
					<b class="warnv"><Icon name="unlock" /> {t('fact.write.unlocked')}</b><span>{t('fact.write.unlockedText', { time: SYNTHETIC_LOCK_AT })}</span>
				{/if}
			</span>
			<button class="btn sm" onclick={() => (app.writeLocked = !app.writeLocked)}>{app.writeLocked ? t('lock.unlock') : t('lock.lock')}</button>
		</li>
		<li>
			<span class="k">{t('fact.backup.k')}</span>
			{#if app.firstRun}
				<span class="v"><b>{t('fact.backup.never')}</b><span>{t('fact.backup.neverText')}</span></span>
			{:else}
				<span class="v">
					<b class="okv"><Icon name="check" /> {t('fact.backup.same')}</b>
					<span>{t('fact.backup.text', { when: when(latest.at, SYNTHETIC_NOW), id: latest.id, n: 12 })}</span>
				</span>
			{/if}
			<span></span>
		</li>
		{#if !app.firstRun}
			<li>
				<span class="k">{t('fact.clock.k')}</span>
				<span class="v"><b class="warnv"><Icon name="clock" /> {t('fact.clock.ahead', SYNTHETIC_CLOCK_AHEAD)}</b><span>{t('fact.clock.text')}</span></span>
				<button class="btn sm">{t('fact.clock.sync')}</button>
			</li>
		{/if}
	</ul>

	<div class="cols">
		<div>
			<h2>{t('conn.title')}</h2>
			<div class="panel conn">
				{#each SYNTHETIC_CONNECTION as field (field.id)}<ConnectionField {field} />{/each}
			</div>
		</div>
		<div>
			<h2>{t('sections.title')}</h2>
			{#if app.firstRun}
				<div class="panel empty">
					<b>{t('sections.empty.title')}</b>
					<p>{t('sections.empty.text')}</p>
				</div>
			{:else}
				<SectionList />
			{/if}
		</div>
	</div>
</section>
