<script lang="ts">
	import { t } from './i18n.svelte.ts';

	/** The last item is the open page: it has no link. */
	let { items }: { items: { label: string; href?: string }[] } = $props();
</script>

<nav class="crumbs" aria-label={t('nav.path')} data-testid="path">
	<ol>
		{#each items as item, i (i)}
			<li>
				{#if item.href && i < items.length - 1}
					<a href={item.href}>{item.label}</a>
				{:else}
					<span aria-current="page">{item.label}</span>
				{/if}
			</li>
		{/each}
	</ol>
</nav>
