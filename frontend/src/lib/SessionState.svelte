<script lang="ts">
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import { SESSION, type SessionId } from './session.ts';

	let { state, chip = false }: { state: SessionId; chip?: boolean } = $props();
	const info = $derived(SESSION[state]);
</script>

{#if chip}
	<span class="chip" class:warn={info.tone === 'warn'} class:bad={info.tone === 'bad'} data-session={state}>
		<Icon name={info.icon} />
		<span>{t(info.label)}</span>
	</span>
{:else}
	<b class="sessword" class:warn={info.tone === 'warn'} class:bad={info.tone === 'bad'} data-session={state}>
		<Icon name={info.icon} />
		{t(info.label)}
	</b>
{/if}
