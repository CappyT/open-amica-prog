<script lang="ts">
	import { programLink } from './links.ts';
	import { t, type Key } from './i18n.svelte.ts';
	import type { SchemaIndex } from './schema.ts';
	import { sectionCounts } from './summary.ts';
	import type { SnapshotValues } from './types.ts';

	let { index, values, snapshot = null }: { index: SchemaIndex; values: SnapshotValues | null; snapshot?: string | null } = $props();
</script>

<ul class="panel secs" data-testid="sections">
	{#each index.schema.sections as section, i (section.key)}
		{@const n = i + 1}
		{@const counts = values ? sectionCounts(section.key, values.tables) : null}
		<li>
			<span class="sn mono">{String(n).padStart(2, '0')}</span>
			<span class="snm">
				<a href={programLink(section.key, undefined, { s: snapshot })}>{t(`sec.${n}.plain` as Key)}</a>
				<span class="vt">{t(`sec.${n}.term` as Key)}</span>
			</span>
			<span class="sc">
				{#if counts}
					{section.key === 'digital_transmission' && counts.a === 0 ? t('sec.5.none') : t(`sec.${n}.count` as Key, counts)}
				{/if}
			</span>
			<span class="ss"></span>
		</li>
	{/each}
</ul>
