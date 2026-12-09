<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { routeQuery } from '#lib/query.ts';
	import ElementDetail from '#lib/ElementDetail.svelte';
	import Icon from '#lib/Icon.svelte';
	import { t, type Key } from '#lib/i18n.svelte.ts';
	import { programLink } from '#lib/links.ts';
	import { buildMatrix } from '#lib/matrix.ts';
	import { prefs } from '#lib/prefs.svelte.ts';
	import { elementDetail, elementName, hasUnusedRule, isInUse, namesOf, paramOf } from '#lib/schema.ts';
	import SnapshotPicker from '#lib/SnapshotPicker.svelte';
	import type { SnapshotValues } from '#lib/types.ts';
	import ZoneMatrix from '#lib/ZoneMatrix.svelte';
	import type { FormatContext } from '#lib/values.ts';

	const locale = $derived(prefs.locale);
	const sectionKey = $derived(page.params.section ?? '');
	const index = $derived(app.schema);
	const sectionAt = $derived(index ? index.schema.sections.findIndex((s) => s.key === sectionKey) : -1);
	const section = $derived(index && sectionAt >= 0 ? index.schema.sections[sectionAt] : null);
	const tableKey = $derived(page.params.table ?? section?.tables[0]?.key ?? '');
	const table = $derived(section?.tables.find((tb) => tb.key === tableKey) ?? null);

	const chosen = $derived(routeQuery(page.url).get('s'));
	const snapshotId = $derived(chosen && app.snapshots.some((s) => s.id === chosen) ? chosen : (app.latest?.id ?? null));
	const selected = $derived.by(() => {
		const raw = routeQuery(page.url).get('e');
		if (raw === null) return null;
		const n = Number(raw);
		return Number.isInteger(n) && n >= 0 ? n : null;
	});
	const showAll = $derived(routeQuery(page.url).get('all') === '1');

	let values = $state<SnapshotValues | null>(null);
	let revealed = $state(false);
	let query = $state('');
	let error = $state<string | null>(null);

	$effect(() => {
		void app.ensureSchema().catch((e: unknown) => (error = e instanceof Error ? e.message : String(e)));
	});

	// A new snapshot hides the codes again. The values of the old one stay until the new ones arrive.
	$effect(() => {
		void snapshotId;
		revealed = false;
	});
	$effect(() => {
		void tableKey;
		query = '';
	});
	$effect(() => {
		const id = snapshotId;
		const codes = revealed;
		if (!id) {
			values = null;
			return;
		}
		app.values(id, codes).then(
			(v) => id === snapshotId && codes === revealed && (values = v),
			(e: unknown) => (error = e instanceof Error ? e.message : String(e))
		);
	});

	const tv = $derived(values && table ? values.tables[table.key] : undefined);
	const areaNames = $derived((values?.tables.areas?.rows ?? []).map((r) => String(r.name ?? '')));
	const ctx: FormatContext = $derived({
		locale,
		texts: { yes: t('value.yes'), no: t('value.no'), none: t('value.none'), empty: t('value.empty'), more: (n) => t('value.more', { n }) },
		areaNames
	});

	const isZones = $derived(table?.key === 'zones');
	const matrix = $derived(isZones && tv ? buildMatrix(tv.rows) : null);
	const tableName = $derived(table ? namesOf(table, locale).main : '');

	const items = $derived.by(() => {
		if (!tv || !table || isZones) return [];
		const q = query.trim().toLowerCase();
		return tv.rows.flatMap((row, i) => {
			const name = elementName(row);
			if (!(showAll || !hasUnusedRule(table.key) || isInUse(table.key, row) || i === selected)) return [];
			if (q && !(String(i + 1) === q || name.toLowerCase().includes(q) || elementDetail(row).toLowerCase().includes(q))) return [];
			return [{ i, name, detail: elementDetail(row), row }];
		});
	});
	const hidden = $derived(tv && table && !isZones && hasUnusedRule(table.key) ? tv.rows.filter((r) => !isInUse(table.key, r)).length : 0);

	const statusOf = (row: Record<string, unknown>): Key | null => {
		if (row.installed === true) return 'el.installed';
		if (row.installed === false) return 'el.notInstalled';
		if (row.enabled === true) return 'el.enabled';
		if (row.enabled === false) return 'el.disabled';
		return null;
	};

	const link = (e: number | null, all = showAll) => programLink(sectionKey, table?.key, { s: chosen, e, all });
	const backHref = $derived(programLink(sectionKey, table?.key, { s: chosen, all: showAll }));
	const row = $derived(tv && selected !== null ? (tv.rows[selected] ?? null) : null);
	const selectedValid = $derived(row !== null);
	const typeParam = $derived(table ? paramOf(table, 'zone_type') : undefined);
	const sectionN = $derived(sectionAt + 1);
	const usedTotal = $derived(tv && table ? tv.rows.filter((r) => isInUse(table.key, r)).length : 0);
	const sectionTitle = $derived(sectionN > 0 ? t(`sec.${sectionN}.plain` as Key) : '');
	const sectionTerm = $derived(sectionN > 0 ? t(`sec.${sectionN}.term` as Key) : '');
</script>

{#if app.schema && !section}
	<section>
		<div class="head"><div><h1>{t('prog.missing.title')}</h1></div></div>
		<div class="panel empty">
			<p>{t('prog.missing.text')}</p>
			<a class="btn" href={resolve('/programmazione')}><Icon name="back" /> {t('nav.programming')}</a>
		</div>
	</section>
{:else if section && table}
	<section>
		<div class="head">
			<div>
				<a class="btn sm backlink wide-hide" href={resolve('/programmazione') + (chosen ? `?s=${encodeURIComponent(chosen)}` : '')}><Icon name="back" /> {t('nav.programming')}</a>
				<h1>{sectionTitle}</h1>
				<p class="vt lead-term">{sectionTerm}</p>
				{#if isZones && matrix}
					<p>{t('prog.zones.lead', { n: matrix.used, max: 64 })}</p>
				{:else if tv && table.count > 1}
					<p>{hasUnusedRule(table.key) ? t('prog.list.leadUsed', { table: tableName, used: usedTotal, total: tv.rows.length }) : t('prog.list.lead', { table: tableName, total: tv.rows.length })}</p>
				{/if}
			</div>
			<SnapshotPicker value={snapshotId} onchange={(id) => goto(programLink(sectionKey, table.key, { s: id }), { replace: true, reset: false })} />
		</div>

		{#if app.firstRun}
			<div class="panel empty">
				<b>{t('sections.empty.title')}</b>
				<p>{t('sections.empty.text')}</p>
				<a class="btn primary" href={resolve('/leggi')}><Icon name="download" /> {t('tl.empty.action')}</a>
			</div>
		{:else}
			<div class="ztools">
				{#if section.tables.length > 1}
					<select aria-label={t('prog.table')} value={table.key} onchange={(e) => goto(programLink(sectionKey, e.currentTarget.value, { s: chosen }))}>
						{#each section.tables as tb (tb.key)}<option value={tb.key}>{namesOf(tb, locale).main}</option>{/each}
					</select>
				{/if}
				{#if table.count > 1}
					<label class="find">
						<span class="sr">{t('prog.search')}</span><Icon name="search" />
						<input type="search" placeholder={t('prog.search.placeholder')} bind:value={query} />
					</label>
				{/if}
			</div>

			{#if isZones}
				<details class="explain">
					<summary><Icon name="info" /> {t('matrix.explain.title')}</summary>
					<dl>
						{#each ['instant', 'delayed', 'follow', 'always'] as k (k)}
							<div><dt>{t(`matrix.explain.${k}` as Key)}</dt><dd>{t(`matrix.explain.${k}.text` as Key)}</dd></div>
						{/each}
					</dl>
				</details>
			{/if}

			{#if !tv}
				<p class="dim" role="status">{t('snap.loading')}</p>
			{:else}
				<div class="split" class:has-e={selectedValid} data-testid="split">
					<div class="listcol">
						{#if matrix}
							<ZoneMatrix {matrix} {typeParam} {areaNames} {locale} {query} selected={selected} href={(i) => link(i)} />
						{:else}
							{#if items.length === 0}
								<div class="panel empty"><p>{t('prog.list.empty')}</p></div>
							{:else}
								<ul class="panel el" data-testid="elements">
									{#each items as item (item.i)}
										{@const st = statusOf(item.row)}
										<li aria-current={selected === item.i ? 'true' : undefined}>
											<a href={link(item.i)}>
												<span class="en mono">{String(item.i + 1).padStart(2, '0')}</span>
												<span class="ename">{item.name || (table.count === 1 ? tableName : t('diff.element', { table: tableName, n: item.i + 1 }))}</span>
												<span class="edet">{item.detail}{#if st}{item.detail ? ', ' : ''}{t(st)}{/if}</span>
											</a>
										</li>
									{/each}
								</ul>
							{/if}
							{#if hidden > 0}
								<p class="lockhint">
									{showAll ? t('prog.list.shownAll', { n: hidden }) : t('prog.list.hidden', { n: hidden })}
									<a class="linkbtn" href={link(selected, !showAll)}>{showAll ? t('prog.list.hide') : t('prog.list.show')}</a>
								</p>
							{/if}
						{/if}
					</div>
					{#if table && row && selectedValid && selected !== null}
						<ElementDetail
							{table}
							index={selected}
							{row}
							inactive={tv.inactive[selected] ?? []}
							{ctx}
							{revealed}
							onreveal={() => (revealed = !revealed)}
							{backHref}
							backLabel={tableName}
						/>
					{:else}
						<aside class="panel detail placeholder" aria-label={t('prog.detail')}>
							<p>{t('prog.detail.pick')}</p>
						</aside>
					{/if}
				</div>
			{/if}
		{/if}
		{#if error}<p class="panel warnbox" role="alert">{error}</p>{/if}
	</section>
{/if}
