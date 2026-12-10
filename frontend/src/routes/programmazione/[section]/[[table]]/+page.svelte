<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { app } from '#lib/app.svelte.ts';
	import { routeQuery } from '#lib/query.ts';
	import Crumbs from '#lib/Crumbs.svelte';
	import ElementDetail from '#lib/ElementDetail.svelte';
	import { t, type Key } from '#lib/i18n.svelte.ts';
	import { programLink } from '#lib/links.ts';
	import { buildMatrix } from '#lib/matrix.ts';
	import { activeTab, directTable, OTHERS, sectionTabs, tabId } from '#lib/nav.ts';
	import { elementTitle } from '#lib/naming.ts';
	import { prefs } from '#lib/prefs.svelte.ts';
	import { elementDetail, isInUse, namesOf, paramOf } from '#lib/schema.ts';
	import SnapshotPicker from '#lib/SnapshotPicker.svelte';
	import Tabs from '#lib/Tabs.svelte';
	import type { SnapshotValues } from '#lib/types.ts';
	import ZoneMatrix from '#lib/ZoneMatrix.svelte';
	import type { FormatContext } from '#lib/values.ts';

	const locale = $derived(prefs.locale);
	const sectionKey = $derived(page.params.section ?? '');
	const index = $derived(app.schema);
	const sectionAt = $derived(index ? index.schema.sections.findIndex((s) => s.key === sectionKey) : -1);
	const section = $derived(index && sectionAt >= 0 ? index.schema.sections[sectionAt] : null);

	const tabs = $derived(section ? sectionTabs(section) : []);
	const direct = $derived(section ? directTable(section) : null);
	const active = $derived(section ? activeTab(section, tabs, page.params.table) : null);
	/** The table of the open tab, when it is a table with many elements. */
	const listTable = $derived(active?.kind === 'table' ? active.table : null);
	/** The table that holds the open element: the one in the link, or the table of the open tab. */
	const openTable = $derived(direct ?? section?.tables.find((tb) => tb.key === page.params.table) ?? listTable);
	const activeId = $derived(active ? tabId(active) : '');

	const chosen = $derived(routeQuery(page.url).get('s'));
	const snapshotId = $derived(chosen && app.snapshots.some((s) => s.id === chosen) ? chosen : (app.latest?.id ?? null));
	const selected = $derived.by(() => {
		if (direct) return 0;
		const raw = routeQuery(page.url).get('e');
		if (raw === null) return null;
		const n = Number(raw);
		return Number.isInteger(n) && n >= 0 ? n : null;
	});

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
		void activeId;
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

	const areaNames = $derived((values?.tables.areas?.rows ?? []).map((r) => String(r.name ?? '')));
	const ctx: FormatContext = $derived({
		locale,
		texts: { yes: t('value.yes'), no: t('value.no'), none: t('value.none'), noneArea: t('value.noneArea'), empty: t('value.empty'), more: (n) => t('value.more', { n }) },
		areaNames
	});
	const tr = (key: Key, params: Record<string, number>) => t(key, params);

	const isZones = $derived(listTable?.key === 'zones');
	const listValues = $derived(values && listTable ? values.tables[listTable.key] : undefined);
	const matrix = $derived(isZones && listValues ? buildMatrix(listValues.rows) : null);
	const listName = $derived(listTable ? namesOf(listTable, locale).main : '');

	const statusOf = (row: Record<string, unknown>): Key | null => {
		if (row.installed === true) return 'el.installed';
		if (row.installed === false) return 'el.notInstalled';
		if (row.enabled === true) return 'el.enabled';
		if (row.enabled === false) return 'el.disabled';
		return null;
	};

	const link = (tableKey: string, e: number | null = null) => programLink(sectionKey, tableKey, { s: chosen, e });

	interface Item {
		key: string;
		href: string;
		title: string;
		off: boolean;
		detail: string;
	}
	/** The rows of the open tab: the single tables, or the elements of one big table. */
	const items = $derived.by((): Item[] => {
		if (!active) return [];
		if (active.kind === 'singles')
			return active.tables.map((tb) => {
				const names = namesOf(tb, locale);
				return { key: tb.key, href: link(tb.key, 0), title: names.main, off: false, detail: names.term ?? '' };
			});
		if (!listValues || !listTable) return [];
		const q = query.trim().toLowerCase();
		const table = listTable;
		return listValues.rows.flatMap((row, i) => {
			const title = elementTitle(table, listName, i, row, tr).text;
			const extra = elementDetail(row);
			const off = !isInUse(table.key, row);
			const status = row.installed === false ? 'el.notInstalled' : off ? 'el.unused' : statusOf(row);
			if (q && !(String(i + 1) === q || title.toLowerCase().includes(q) || extra.toLowerCase().includes(q))) return [];
			return [{ key: String(i), href: link(table.key, i), title, off, detail: [extra, status ? t(status) : ''].filter(Boolean).join(', ') }];
		});
	});

	const row = $derived.by(() => {
		if (!values || !openTable || selected === null) return null;
		return values.tables[openTable.key]?.rows[selected] ?? null;
	});
	const detail = $derived.by(() => {
		if (!openTable || selected === null || !row) return null;
		const names = namesOf(openTable, locale);
		const title = elementTitle(openTable, names.main, selected, row, tr).text;
		return { table: openTable, index: selected, row, inactive: values?.tables[openTable.key]?.inactive[selected] ?? [], title, term: openTable.count === 1 ? names.term : null };
	});
	const typeParam = $derived(listTable ? paramOf(listTable, 'zone_type') : undefined);
	const usedTotal = $derived(listValues && listTable ? listValues.rows.filter((r) => isInUse(listTable.key, r)).length : 0);
	const sectionN = $derived(sectionAt + 1);
	const sectionTitle = $derived(sectionN > 0 ? t(`sec.${sectionN}.plain` as Key) : '');
	const sectionTerm = $derived(sectionN > 0 ? t(`sec.${sectionN}.term` as Key) : '');

	/** The page that the section link of the path leads to: the list of the table that holds the element. */
	const sectionHref = $derived(link(openTable && openTable.count > 1 ? openTable.key : OTHERS));
	const crumbs = $derived.by(() => {
		const items: { label: string; href?: string }[] = [
			{ label: t('nav.programming'), href: resolve('/programmazione') + (chosen ? `?s=${encodeURIComponent(chosen)}` : '') },
			{ label: sectionTitle, href: sectionHref }
		];
		if (detail && !direct) items.push({ label: detail.title });
		return items;
	});
	const tabItems = $derived(
		tabs.map((tab) => ({
			id: tabId(tab),
			label: tab.kind === 'table' ? namesOf(tab.table, locale).main : t('prog.others'),
			href: link(tabId(tab))
		}))
	);
</script>

{#if app.schema && !section}
	<section>
		<div class="head"><div><h1>{t('prog.missing.title')}</h1></div></div>
		<div class="empty">
			<p>{t('prog.missing.text')}</p>
			<a class="btn" href={resolve('/programmazione')}>{t('nav.programming')}</a>
		</div>
	</section>
{:else if section}
	<section>
		<Crumbs items={crumbs} />
		<div class="head">
			<div>
				<h1>{sectionTitle}</h1>
				<p class="vt lead-term">{sectionTerm}</p>
				{#if !detail}
					{#if isZones && matrix}
						<p>{t('prog.zones.lead', { n: matrix.used, max: 64 })}</p>
					{:else if listValues && listTable}
						<p>{usedTotal < listValues.rows.length ? t('prog.list.leadUsed', { table: listName, used: usedTotal, total: listValues.rows.length }) : t('prog.list.lead', { table: listName, total: listValues.rows.length })}</p>
					{/if}
				{/if}
			</div>
			<SnapshotPicker value={snapshotId} onchange={(id) => goto(programLink(sectionKey, page.params.table, { s: id }), { replace: true, reset: false })} />
		</div>

		{#if app.firstRun}
			<div class="empty">
				<b>{t('sections.empty.title')}</b>
				<a class="btn primary" href={resolve('/leggi')}>{t('tl.empty.action')}</a>
			</div>
		{:else if !values}
			<p class="dim" role="status">{t('snap.loading')}</p>
		{:else if detail}
			<ElementDetail
				table={detail.table}
				index={detail.index}
				row={detail.row}
				inactive={detail.inactive}
				{ctx}
				{revealed}
				onreveal={() => (revealed = !revealed)}
				title={detail.title}
				term={detail.term}
			/>
		{:else if active}
			{#if tabs.length > 1}
				<Tabs tabs={tabItems} active={activeId} panel="tabpanel" />
			{/if}
			<div id="tabpanel" role={tabs.length > 1 ? 'tabpanel' : undefined} aria-labelledby={tabs.length > 1 ? `tab-${activeId}` : undefined} data-testid="list">
				{#if listTable && listTable.count > 1}
					<div class="ztools">
						<label class="find">
							<span class="sr">{t('prog.search')}</span>
							<input type="search" placeholder={t('prog.search.placeholder')} bind:value={query} />
						</label>
					</div>
				{/if}
				{#if isZones}
					<details class="explain">
						<summary>{t('matrix.explain.title')}</summary>
						<dl>
							{#each ['instant', 'delayed', 'follow', 'always'] as k (k)}
								<div><dt>{t(`matrix.explain.${k}` as Key)}</dt><dd>{t(`matrix.explain.${k}.text` as Key)}</dd></div>
							{/each}
						</dl>
					</details>
				{/if}
				{#if matrix && listTable}
					<ZoneMatrix {matrix} {typeParam} {areaNames} {locale} {query} href={(i) => link(listTable.key, i)} />
				{:else if items.length === 0}
					<p class="empty">{t('prog.list.empty')}</p>
				{:else}
					<ul class="panel el" data-testid="elements">
						{#each items as item (item.key)}
							<li class:off={item.off}>
								<a href={item.href}>
									<span class="ename">{item.title}</span>
									<span class="edet">{item.detail}</span>
								</a>
							</li>
						{/each}
					</ul>
				{/if}
			</div>
		{/if}
		{#if error}<p class="warnbox" role="alert">{error}</p>{/if}
	</section>
{/if}
