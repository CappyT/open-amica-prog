<script lang="ts">
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import { SESSION, SESSION_STATES } from './session.ts';
	import SessionState from './SessionState.svelte';
	import { GUIDE_TERMS } from './synthetic.ts';

	const steps = [1, 2, 3] as const;
</script>

<div id="guida" class="gpanel" popover aria-labelledby="guida-title">
	<div class="ghead">
		<h2 id="guida-title">{t('guide.title')}</h2>
		<button class="btn sm" popovertarget="guida" popovertargetaction="hide"><Icon name="close" /> {t('action.close')}</button>
	</div>
	<ol class="how">
		{#each steps as n (n)}
			<li><b>{t(`guide.step${n}.name` as Key)}</b><span>{t(`guide.step${n}.text` as Key)}</span></li>
		{/each}
	</ol>
	<h3>{t('guide.terms.title')}</h3>
	<dl class="gloss">
		{#each GUIDE_TERMS as term (term)}
			<div><dt>{t(`guide.term.${term}` as Key)}</dt><dd>{t(`guide.term.${term}.text` as Key)}</dd></div>
		{/each}
	</dl>
	<h3>{t('guide.states.title')}</h3>
	<ul class="states">
		{#each SESSION_STATES as s (s)}
			<li><SessionState state={s} /><span class="t">{t(SESSION[s].text)}</span></li>
		{/each}
	</ul>
	<h3>{t('guide.labels.title')}</h3>
	<p class="now">{t('guide.labels.text')}</p>
</div>
