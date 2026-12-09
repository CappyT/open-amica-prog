<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from './app.svelte.ts';
	import Icon from './Icon.svelte';
	import { t, when } from './i18n.svelte.ts';

	const route = $derived(page.route.id ?? '/');
	const current = $derived(page.params.id);
	const aligned = $derived(app.alignedLatest);
</script>

<aside class="tl" aria-label={t('tl.title')}>
	<div class="tl-in">
		<div class="tlh">
			<h2>{t('tl.title')}</h2>
			{#if !app.firstRun}<a class="btn sm primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.read')}</a>{/if}
		</div>
		{#if app.firstRun}
			<div class="tl-empty">
				<b>{t('tl.empty.title')}</b>
				<p>{t('tl.empty.text')}</p>
				<a class="btn sm primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.empty.action')}</a>
			</div>
		{:else if app.snapshotsLoaded}
			<p class="tl-note">{t('tl.note')}</p>
			<ol>
				<li class="pend">
					<span class="inert">
						<span class="tw">{t('tl.pending.title')}</span><span></span>
						<span class="tv">{t('tl.pending.none')}</span>
					</span>
				</li>
				<li class="now">
					<a href={resolve('/')} class:cur={route === '/'}>
						<span class="tw">{t('tl.now.title')}</span><span></span>
						{#if aligned}
							<span class="tk">{t('tl.now.checked', { when: when(aligned.at) })}</span>
							{#if aligned.identical}
								<span class="tv ok"><Icon name="check" /> {t('tl.now.same', { id: aligned.snapshot })}</span>
							{:else}
								<span class="tv mod">{t('snap.diff', { n: aligned.count })}</span>
							{/if}
						{:else}
							<span class="tk">{t('tl.now.unchecked')}</span>
						{/if}
					</a>
				</li>
				{#each app.snapshots as s (s.id)}
					<li class="snap">
						<a href={resolve('/cronologia/[id]', { id: s.id })} class:cur={current === s.id} aria-current={current === s.id ? 'page' : undefined}>
							<span class="tw">{when(s.created_at, true)}</span>
							<span class="mono ti">{s.id}</span>
							<span class="tk">{s.note || (s.kind === 'automatic' ? t('snap.kind.auto') : t('snap.kind.manual'))}</span>
							{#if aligned?.snapshot === s.id}
								<span class="tv" class:ok={aligned.identical}>
									{#if aligned.identical}<Icon name="check" /> {t('snap.same')}{:else}{t('snap.diff', { n: aligned.count })}{/if}
								</span>
							{:else if s.note && s.kind === 'automatic'}
								<span class="tv">{t('snap.kind.auto')}</span>
							{/if}
						</a>
					</li>
				{/each}
			</ol>
		{/if}
	</div>
</aside>
