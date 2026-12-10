<script lang="ts">
	import Field from './Field.svelte';
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import type { SchemaTable, Value } from './types.ts';
	import type { FormatContext } from './values.ts';

	interface Props {
		table: SchemaTable;
		index: number;
		row: Record<string, Value>;
		inactive: string[];
		ctx: FormatContext;
		revealed: boolean;
		onreveal: () => void;
		/** The title of the element, from elementTitle. */
		title: string;
		/** The vendor term of a table with one element. */
		term: string | null;
	}
	let { table, index, row, inactive, ctx, revealed, onreveal, title, term }: Props = $props();

	const common = $derived(table.params.filter((p) => !p.advanced));
	const groups = $derived.by(() => {
		const map = new Map<string, typeof table.params>();
		for (const p of table.params) if (p.advanced) map.set(p.advanced, [...(map.get(p.advanced) ?? []), p]);
		return [...map.entries()];
	});
	const advancedCount = $derived(groups.reduce((n, [, params]) => n + params.length, 0));
	const hiddenInactive = (keys: string[]) => keys.filter((k) => inactive.includes(k)).length;
	const groupName = (raw: string): string => {
		const key = `adv.group.${raw}` as Key;
		const text = t(key);
		return text === key ? raw : text;
	};
	const helpGroup = $derived(`help-${table.key}-${index}`);
</script>

<aside class="panel detail" id="detail" aria-label={title} data-testid="detail" data-index={index}>
	<div class="dhead">
		<h2>
			{title}
			{#if term}<span class="vt">{term}</span>{/if}
		</h2>
	</div>
	<section class="fg">
		{#each common as param (param.key)}
			<Field {param} value={row[param.key] ?? null} inactive={inactive.includes(param.key)} {ctx} group={helpGroup} {revealed} {onreveal} allAreas={table.key === 'zones'} />
		{/each}
	</section>
	{#if advancedCount > 0}
		<details class="adv" data-testid="advanced">
			<summary>
				<Icon name="chevron" />
				<b>{t('adv.title')}</b>
				<span>{t('adv.count', { n: advancedCount })}</span>
			</summary>
			{#each groups as [raw, params] (raw)}
				<section class="fg">
					<h3>{groupName(raw)}</h3>
					{#each params as param (param.key)}
						<Field {param} value={row[param.key] ?? null} inactive={inactive.includes(param.key)} {ctx} group={helpGroup} {revealed} {onreveal} allAreas={table.key === 'zones'} />
					{/each}
					{#if hiddenInactive(params.map((p) => p.key)) === params.length}<p class="hint pad">{t('adv.allInactive')}</p>{/if}
				</section>
			{/each}
		</details>
	{/if}
</aside>
