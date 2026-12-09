<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import Icon from './Icon.svelte';
	import { t, when, type Key } from './i18n.svelte.ts';
	import { SYNTHETIC_NOW, SYNTHETIC_PENDING, SYNTHETIC_SNAPSHOTS } from './synthetic.ts';

	const route = $derived(page.route.id ?? '/');
	const latest = SYNTHETIC_SNAPSHOTS[0]!;
</script>

<aside class="tl" aria-label={t('tl.title')}>
	<div class="tl-in">
		<div class="tlh">
			<h2>{t('tl.title')}</h2>
			{#if !app.firstRun}<button class="btn sm primary"><Icon name="download" /> {t('tl.read')}</button>{/if}
		</div>
		{#if app.firstRun}
			<div class="tl-empty">
				<b>{t('tl.empty.title')}</b>
				<p>{t('tl.empty.text')}</p>
				<button class="btn sm primary"><Icon name="download" /> {t('tl.empty.action')}</button>
			</div>
		{:else}
			<p class="tl-note">{t('tl.note')}</p>
			<ol>
				<li class="pend">
					<span class="inert">
						<span class="tw">{t('tl.pending.title')}</span><span></span>
						<span class="tk">{t('tl.pending.count', { n: SYNTHETIC_PENDING.values, s: SYNTHETIC_PENDING.sections })}</span>
						<span class="tv mod">{t('tl.pending.state')}</span>
					</span>
				</li>
				<li class="now">
					<a href={resolve('/')} class:cur={route === '/'}>
						<span class="tw">{t('tl.now.title')}</span><span></span>
						<span class="tk">{t('tl.now.checked', { when: when(latest.at, SYNTHETIC_NOW) })}</span>
						<span class="tv ok"><Icon name="check" /> {t('tl.now.same', { id: latest.id })}</span>
					</a>
				</li>
				{#each SYNTHETIC_SNAPSHOTS as s (s.id)}
					<li class="snap">
						<a href={resolve('/backup')}>
							<span class="tw">{when(s.at, SYNTHETIC_NOW, true)}</span>
							<span class="mono ti">{s.id}</span>
							<span class="tk">{s.kind === 'auto' ? t('snap.kind.auto') : s.note ? t(s.note as Key) : ''}</span>
							<span class="tv" class:ok={s.differs === 0}>
								{#if s.differs === 0}<Icon name="check" /> {t('snap.same')}{:else}{t('snap.diff', { n: s.differs })}{/if}
							</span>
						</a>
					</li>
				{/each}
			</ol>
		{/if}
	</div>
</aside>
