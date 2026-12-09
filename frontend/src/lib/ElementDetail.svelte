<script lang="ts">
	import Field from './Field.svelte';
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import { elementName, namesOf } from './schema.ts';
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
		backHref: string;
		backLabel: string;
	}
	let { table, index, row, inactive, ctx, revealed, onreveal, backHref, backLabel }: Props = $props();

	const tableName = $derived(namesOf(table, ctx.locale).main);
	const name = $derived(elementName(row));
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

<aside class="panel detail" id="detail" aria-label={`${tableName} ${index + 1}`} data-testid="detail" data-index={index}>
	<div class="dhead">
		<a class="btn sm backlink" href={backHref}><Icon name="back" /> {backLabel}</a>
		<h2>
			<span class="dim">{index + 1}</span>
			{name || tableName}
			{#if !name && table.count > 1}<span class="vt">{tableName}</span>{/if}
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
