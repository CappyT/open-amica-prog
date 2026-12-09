<script lang="ts">
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import { areaLabel } from './values.ts';
	import { namesOf } from './schema.ts';
	import type { ZoneMatrix } from './matrix.ts';
	import type { Locale } from './format.ts';
	import type { SchemaParam } from './types.ts';

	interface Props {
		matrix: ZoneMatrix;
		typeParam: SchemaParam | undefined;
		areaNames: readonly string[];
		locale: Locale;
		selected: number | null;
		query: string;
		href: (index: number) => string;
	}
	let { matrix, typeParam, areaNames, locale, selected, query, href }: Props = $props();

	const areaName = (n: number) => areaNames[n - 1]?.trim() || t('area.n', { n });
	const rows = $derived.by(() => {
		const q = query.trim().toLowerCase();
		if (!q) return matrix.rows;
		return matrix.rows.filter((z) => String(z.number) === q || z.name.toLowerCase().includes(q));
	});
	const typeNames = (raw: number) => {
		const choice = typeParam?.choices.find((c) => c.raw === raw);
		return choice ? namesOf(choice, locale) : { main: String(raw), term: null };
	};
	const unusedFrom = $derived(matrix.used + 1);
</script>

{#if matrix.columns.length > 0}
	<ul class="totals" aria-label={t('matrix.totals')}>
		{#each matrix.columns as a (a)}
			<li><span>{areaName(a)}</span><b>{matrix.totals[a]}</b></li>
		{/each}
	</ul>
{/if}
<div class="panel zlist" data-testid="matrix">
	<table class="mx">
		<thead>
			<tr>
				<th scope="col" rowspan="2" class="n">{t('matrix.n')}</th>
				<th scope="col" rowspan="2">{t('matrix.zone')}</th>
				<th scope="col" rowspan="2">{typeParam ? namesOf(typeParam, locale).main : ''}{#if typeParam && namesOf(typeParam, locale).term}<span class="vt">{namesOf(typeParam, locale).term}</span>{/if}</th>
				{#if matrix.columns.length > 0}
					<th scope="colgroup" colspan={matrix.columns.length} class="ah a">{t('matrix.areas')}<span class="vt">{t('matrix.areas.term')}</span></th>
				{/if}
				<th scope="col" rowspan="2" class="sir">{t('matrix.sirens')}</th>
			</tr>
			<tr>
				{#each matrix.columns as a (a)}
					<th scope="col" class="a"><b>{a}</b><span>{areaName(a)}</span></th>
				{/each}
			</tr>
		</thead>
		<tbody>
			{#each rows as zone (zone.index)}
				<tr aria-current={selected === zone.index ? 'true' : undefined} data-zone={zone.index}>
					<td class="n mono">{String(zone.number).padStart(2, '0')}</td>
					<th scope="row"><a href={href(zone.index)}>{zone.name || t('matrix.unnamed', { n: zone.number })}</a></th>
					<td class="ty"><span class="pl">{typeNames(zone.zoneType).main}</span>{#if typeNames(zone.zoneType).term}<span class="vt">{typeNames(zone.zoneType).term}</span>{/if}</td>
					{#each matrix.columns as a (a)}
						{@const on = zone.areas.includes(a)}
						<td class="a" class:on>
							{#if on}<Icon name="check" />{/if}<span class="sr">{areaName(a)}: {on ? t('value.yes') : t('value.no')}</span>
						</td>
					{/each}
					<td class="chips">
						{#each zone.areas as a (a)}<span class="chip2">{areaName(a)}</span>{/each}
						{#if zone.areas.length === 0}<span class="chip2 warnchip">{t('matrix.noarea')}</span>{/if}
					</td>
					<td class="sir"><span class="lab">{t('matrix.sirens')}</span> <span>{zone.siren ? t('value.yes') : t('value.no')}</span></td>
				</tr>
			{/each}
			{#if matrix.unused > 0 && !query.trim()}
				<tr class="unused">
					<td class="n mono">{unusedFrom}-{unusedFrom + matrix.unused - 1}</td>
					<th scope="row" colspan={matrix.columns.length + 3}>{t('matrix.unused', { n: matrix.unused })}</th>
				</tr>
			{/if}
		</tbody>
		<tfoot>
			<tr>
				<td class="n"></td>
				<th scope="row" colspan="2">{t('matrix.footer')}</th>
				{#each matrix.columns as a (a)}<td class="a">{matrix.totals[a]}</td>{/each}
				<td class="sir"></td>
			</tr>
		</tfoot>
	</table>
	{#if matrix.emptyAreas.length > 0}
		<p class="mxnote" data-testid="empty-areas">{t('matrix.emptyAreas', { areas: matrix.emptyAreas.map((a) => areaLabel(a, areaNames)).join(', ') })}</p>
	{/if}
	{#if matrix.withoutArea > 0}
		<p class="mxnote" data-testid="no-area">{t('matrix.withoutArea', { n: matrix.withoutArea })}</p>
	{/if}
</div>
