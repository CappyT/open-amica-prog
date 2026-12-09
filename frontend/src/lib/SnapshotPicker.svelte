<script lang="ts">
	import { app } from './app.svelte.ts';
	import { t, when } from './i18n.svelte.ts';

	let { value, onchange }: { value: string | null; onchange: (id: string) => void } = $props();
</script>

{#if app.snapshots.length > 0}
	<div class="picker">
		<label for="snapshot-picker">{t('prog.snapshot')}</label>
		<select id="snapshot-picker" {value} onchange={(e) => onchange(e.currentTarget.value)}>
			{#each app.snapshots as s (s.id)}
				<option value={s.id}>{when(s.created_at)} ({s.id}){s.note ? `, ${s.note}` : ''}</option>
			{/each}
		</select>
	</div>
{/if}
