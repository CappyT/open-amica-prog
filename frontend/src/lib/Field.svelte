<script lang="ts">
	import Icon from './Icon.svelte';
	import { t, type Key } from './i18n.svelte.ts';
	import { helpIn, namesOf } from './schema.ts';
	import type { SchemaParam, Value } from './types.ts';
	import { areaLabel, bitsetLabels, formatValue, isAreaList, type FormatContext } from './values.ts';

	interface Props {
		param: SchemaParam;
		value: Value;
		inactive: boolean;
		ctx: FormatContext;
		/** Details with the same name open one at a time. */
		group: string;
		revealed: boolean;
		onreveal: () => void;
		/** The zone detail lists all 8 areas. Other tables list only the areas that are set. */
		allAreas?: boolean;
	}
	let { param, value, inactive, ctx, group, revealed, onreveal, allAreas = false }: Props = $props();

	const names = $derived(namesOf(param, ctx.locale));
	const shown = $derived(formatValue(param, value, ctx));
	const help = $derived(helpIn(param.help, ctx.locale));
	const parts = $derived(
		(['what', 'practice', 'usual', 'wrong'] as const).flatMap((p) => (help?.[p] ? [{ id: p, text: help[p] as string }] : []))
	);
	const areaList = $derived(isAreaList(param) && allAreas);
	const items = $derived(param.kind === 'bitset' ? bitsetLabels(param, value, ctx) : []);
	const textual = $derived(param.kind === 'text' || param.kind === 'digits');
	const hasValue = $derived(value !== '' && value !== null);
	const masked = $derived(param.sensitive && !revealed && hasValue);
	// A code shows no count: its length would show through the mask.
	const count = $derived(
		textual && !param.sensitive && param.length !== null ? t('field.count', { n: typeof value === 'string' ? value.length : 0, max: param.length }) : null
	);
	// On a narrow screen these values take the row below the label. The kind decides, never the value.
	const stack = $derived(!(param.kind === 'bool' || param.kind === 'int') || param.sensitive);
</script>

<div class="f" class:stack class:off={inactive} data-param={param.key} data-kind={param.kind} data-inactive={inactive ? '' : undefined}>
	{#if parts.length > 0 || param.help}
		<details class="help" name={group}>
			<summary>
				<span class="pl">{names.main}</span>
				{#if names.term}<span class="vt">{names.term}</span>{/if}
				<span class="sr">{t('action.explain')}</span>
			</summary>
			<dl class="hb">
				{#each parts as part (part.id)}
					<div><dt>{t(`help.${part.id}` as Key)}</dt><dd>{part.text}</dd></div>
				{/each}
				{#if param.help?.unverified}
					<div><dd><em class="todo">{t('help.unverified')}</em></dd></div>
				{/if}
			</dl>
		</details>
	{:else}
		<div class="help nohelp">
			<div class="plain-label">
				<span class="pl">{names.main}</span>
				{#if names.term}<span class="vt">{names.term}</span>{/if}
			</div>
		</div>
	{/if}
	<div class="fc">
		{#if areaList}
			<ul class="area8" data-value>
				{#each [1, 2, 3, 4, 5, 6, 7, 8] as n (n)}
					{@const on = Array.isArray(value) && value.includes(n)}
					<li class:on>
						<span class="box" class:on aria-hidden="true">{#if on}<Icon name="check" />{/if}</span>
						<span>{areaLabel(n, ctx.areaNames)}</span>
						<b>{on ? t('value.yes') : t('value.no')}</b>
					</li>
				{/each}
			</ul>
		{:else if param.kind === 'bool'}
			<span class="yn" data-value><span class="box" class:on={value === true} aria-hidden="true">{#if value === true}<Icon name="check" />{/if}</span>{shown.main}</span>
		{:else if items.length > 0}
			<ul class="chips" data-value>
				{#each items as item, i (i)}<li>{item}</li>{/each}
			</ul>
		{:else if textual}
			<span class="well" class:dim={shown.empty} class:sized={param.length !== null} style:--len={param.length} data-value>{shown.main}</span>
			{#if count}<span class="cnt">{count}</span>{/if}
		{:else}
			<span class="vv" class:mono={param.kind === 'int'} class:dim={shown.empty} data-value>{shown.main}</span>
		{/if}
		{#if shown.term}<span class="vt">{shown.term}</span>{/if}
		{#if param.sensitive && hasValue}
			<button class="btn sm" aria-pressed={revealed} onclick={onreveal}>{revealed ? t('action.hide') : t('action.show')}</button>
		{/if}
	</div>
	{#if inactive}<p class="hint offnote">{t('field.inactive')}</p>{/if}
	{#if masked}<span class="sr">{t('field.masked')}</span>{/if}
</div>
