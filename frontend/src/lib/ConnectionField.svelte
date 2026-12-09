<script lang="ts">
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';

	let {
		id, value, secret, shown, ontoggle, name
	}: {
		id: 'ip' | 'port' | 'tech' | 'remote';
		value: string;
		secret: boolean;
		shown: boolean;
		ontoggle: () => void;
		name: string;
	} = $props();

	const parts: Record<string, string[]> = {
		ip: ['what', 'practice', 'wrong'],
		port: ['what', 'usual', 'wrong'],
		tech: ['what', 'usual', 'wrong'],
		remote: ['what', 'usual', 'wrong']
	};
</script>

<div class="f" data-field={id}>
	<details class="help" {name}>
		<summary>
			<span class="pl">{t(`conn.${id}.label` as Key)}</span>
			<span class="vt">{t(`conn.${id}.term` as Key)}</span>
			<span class="hi"><Icon name="info" /><span class="sr">{t('action.explain')}</span></span>
		</summary>
		<dl class="hb">
			{#each parts[id] ?? [] as part (part)}
				<div><dt>{t(`help.${part}` as Key)}</dt><dd>{t(`conn.${id}.${part}` as Key)}</dd></div>
			{/each}
		</dl>
	</details>
	<div class="fc">
		{#if value === ''}
			<span class="cv dim" data-value>{t('conn.unset')}</span>
		{:else}
			<span class="mono cv" data-value>{value}</span>
			{#if secret}
				<button class="btn sm" aria-pressed={shown} onclick={ontoggle}>{shown ? t('action.hide') : t('action.show')}</button>
			{/if}
		{/if}
	</div>
</div>
