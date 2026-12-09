<script lang="ts">
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import { SESSION, type SessionId } from './session.ts';

	let { state, chip = false }: { state: SessionId; chip?: boolean } = $props();
	const info = $derived(SESSION[state]);
</script>

<b class={chip ? 'chip' : 'sessword'} class:warn={info.tone === 'warn'} class:bad={info.tone === 'bad'} data-session={state}>
	<Icon name={info.icon} />
	{t(info.label)}
</b>
