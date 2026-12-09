<script lang="ts">
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import type { ConnectionField } from './synthetic.ts';

	let { field }: { field: ConnectionField } = $props();
	let shown = $state(false);
	const value = $derived(field.secret && !shown ? '*'.repeat(field.value.length) : field.value);
</script>

<div class="f">
	<details class="help" name="connection-help">
		<summary>
			<span class="pl">{t(field.label)}</span>
			<span class="vt">{t(field.term)}</span>
			<span class="hi"><Icon name="info" /><span class="sr">{t('action.explain')}</span></span>
		</summary>
		<dl class="hb">
			{#each field.help as part (part.title)}
				<div><dt>{t(part.title)}</dt><dd>{t(part.text)}</dd></div>
			{/each}
		</dl>
	</details>
	<div class="fc">
		<span class="mono cv">{value}</span>
		{#if field.secret}
			<button class="btn sm" aria-pressed={shown} onclick={() => (shown = !shown)}>{shown ? t('action.hide') : t('action.show')}</button>
		{/if}
	</div>
</div>
