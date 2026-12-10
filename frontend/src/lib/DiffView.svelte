<script lang="ts">
	import { app } from './app.svelte.ts';
	import { countDanger, groupChanges, hunkDanger } from './diffgroup.ts';
	import { hexAddress } from './format.ts';
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import { prefs } from './prefs.svelte.ts';
	import { elementName, helpIn, namesOf, paramOf, type SchemaIndex } from './schema.ts';
	import type { Change, DiffResult, SnapshotValues } from './types.ts';
	import { formatValue, type FormatContext } from './values.ts';

	interface Props {
		diff: DiffResult;
		index: SchemaIndex;
		/** Values of the snapshot that the minus lines come from: the names of the elements. */
		names: SnapshotValues | null;
		/** What the minus and the plus lines stand for, in the legend. */
		minus: string;
		plus: string;
		revealed: boolean;
		onreveal: () => void;
	}
	let { diff, index, names, minus, plus, revealed, onreveal }: Props = $props();

	const locale = $derived(prefs.locale);
	const groups = $derived(groupChanges(diff.changes, index));
	const dangerous = $derived(countDanger(diff.changes));
	const hasSensitive = $derived(diff.changes.some((c) => c.sensitive));
	const ctx: FormatContext = $derived({
		locale,
		texts: { yes: t('value.yes'), no: t('value.no'), none: t('value.none'), noneArea: t('value.noneArea'), empty: t('value.empty'), more: (n) => t('value.more', { n }) },
		areaNames: (names?.tables.areas?.rows ?? []).map((r) => String(r.name ?? ''))
	});

	function show(change: Change, side: 'old' | 'new') {
		const param = paramOf(index.tables.get(change.table)!.table, change.param);
		const value = side === 'old' ? change.old : change.new;
		if (!param) return { main: String(value), term: null, empty: false };
		return formatValue(param, value, ctx);
	}

	function elementLabel(tableKey: string, i: number): string {
		const ref = index.tables.get(tableKey);
		if (!ref) return `${tableKey} ${i + 1}`;
		const table = namesOf(ref.table, locale).main;
		if (ref.table.count === 1) return table;
		const name = elementName(names?.tables[tableKey]?.rows[i] ?? {});
		return name ? t('diff.element.named', { table, n: i + 1, name }) : t('diff.element', { table, n: i + 1 });
	}

	function practice(change: Change): string | null {
		const param = paramOf(index.tables.get(change.table)!.table, change.param);
		return helpIn(param?.help ?? null, locale)?.practice ?? null;
	}

	const sectionName = (key: string) => {
		const section = index.schema.sections.find((s) => s.key === key);
		return section ? namesOf(section, locale).main : key;
	};
</script>

<div class="diffview" data-testid="diff">
	{#if diff.identical}
		<p class="okbox" data-testid="diff-identical"><b class="okv"><Icon name="check" /> {t('diff.identical')}</b></p>
	{:else}
		<div class="diffsum">
			<p data-testid="diff-summary">
				{t('diff.summary', { n: diff.changes.length, s: groups.length })}
				{#if dangerous > 0}<b class="warnv">{t('diff.dangerCount', { n: dangerous })}</b>{/if}
			</p>
			{#if hasSensitive}
				<button class="btn sm" aria-pressed={revealed} onclick={onreveal}>{revealed ? t('diff.hideCodes') : t('diff.showCodes')}</button>
			{/if}
		</div>
		<p class="legend">
			<span class="ln del"><span class="sg" aria-hidden="true">-</span><span>{minus}</span></span>
			<span class="ln add"><span class="sg" aria-hidden="true">+</span><span>{plus}</span></span>
		</p>
		{#each groups as group (group.section)}
			<h2>{sectionName(group.section)}</h2>
			{#each group.hunks as hunk (hunk.table + ':' + hunk.index)}
				{@const rules = hunkDanger(hunk)}
				<article class="hunk" class:risky={rules.length > 0} data-danger={rules.join(' ')}>
					<h3><b>{elementLabel(hunk.table, hunk.index)}</b></h3>
					{#each hunk.changes as change (change.param)}
						{@const param = paramOf(index.tables.get(change.table)!.table, change.param)}
						{@const pn = param ? namesOf(param, locale) : { main: change.param, term: null }}
						{@const before = show(change, 'old')}
						{@const after = show(change, 'new')}
						{@const why = practice(change)}
						<div class="chg">
						<div class="par"><span class="pl">{pn.main}</span>{#if pn.term}<span class="vt">{pn.term}</span>{/if}</div>
						<div class="lines">
							<div class="ln del"><span class="sg" aria-hidden="true">-</span><span class="sr">{minus}: </span><span><span class="val">{before.main}</span>{#if before.term}<span class="vt">{before.term}</span>{/if}</span></div>
							<div class="ln add"><span class="sg" aria-hidden="true">+</span><span class="sr">{plus}: </span><span><span class="val">{after.main}</span>{#if after.term}<span class="vt">{after.term}</span>{/if}</span></div>
						</div>
						{#if !change.new_applies || !change.old_applies}<p class="hint">{t('diff.inactive')}</p>{/if}
						{#if why}
							<details class="why"><summary>{t('help.practice')}</summary><p>{why}</p></details>
						{/if}
						</div>
					{/each}
					{#each rules as rule (rule)}
						<div class="danger" role="note" data-rule={rule}>
							<p class="dti"><Icon name="warning" /> {t(`danger.${rule}.title` as Key)}</p>
							<dl>
								<div><dt>{t('danger.what')}</dt><dd>{t(`danger.${rule}.what` as Key)}</dd></div>
								<div><dt>{t('danger.do')}</dt><dd>{t(`danger.${rule}.do` as Key)}</dd></div>
							</dl>
						</div>
					{/each}
				</article>
			{/each}
		{/each}
	{/if}

	{#if diff.unmodelled.length > 0}
		<section class="unmod" data-testid="unmodelled">
			<h2>{t('diff.unmodelled.title')}</h2>
			<p>{t('diff.unmodelled.text', { n: diff.unmodelled.length })}</p>
			<ul class="mono">
				{#each diff.unmodelled as range (range.address)}
					<li>{hexAddress(range.address)}, {t('diff.bytes', { n: range.length })}</li>
				{/each}
			</ul>
		</section>
	{/if}
</div>
