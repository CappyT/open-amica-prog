<script lang="ts">
	import { goto } from '$app/navigation';
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';

	interface Tab {
		id: string;
		label: string;
		href: string;
	}
	/**
	 * The tabs are links: each one is a page of the router. They stay on one row that scrolls
	 * sideways. An arrow button and a fade at an edge show that more tabs lie beyond it.
	 * The arrow keys move between the tabs and open them.
	 */
	let { tabs, active, panel }: { tabs: Tab[]; active: string; panel: string } = $props();

	let bar = $state<HTMLElement | null>(null);
	let more = $state({ before: false, after: false });

	function measure() {
		if (!bar) return;
		more = { before: bar.scrollLeft > 1, after: bar.scrollLeft + bar.clientWidth < bar.scrollWidth - 1 };
	}

	function move(event: KeyboardEvent, at: number) {
		const last = tabs.length - 1;
		const to = { ArrowRight: at === last ? 0 : at + 1, ArrowLeft: at === 0 ? last : at - 1, Home: 0, End: last }[event.key];
		if (to === undefined) return;
		event.preventDefault();
		const target = tabs[to]!;
		bar?.querySelector<HTMLElement>(`[data-tab="${target.id}"]`)?.focus();
		void goto(target.href, { reset: false });
	}

	const scroll = (direction: -1 | 1) => bar?.scrollBy({ left: direction * bar.clientWidth * 0.6, behavior: 'smooth' });

	$effect(() => {
		void active;
		const el = bar?.querySelector<HTMLElement>('[aria-selected=true]');
		if (bar && el) bar.scrollTo({ left: el.offsetLeft - (bar.clientWidth - el.offsetWidth) / 2 });
		measure();
	});
	$effect(() => {
		if (!bar) return;
		const observer = new ResizeObserver(measure);
		observer.observe(bar);
		return () => observer.disconnect();
	});
</script>

<div class="tabwrap">
	{#if more.before}
		<button class="tabmore before" type="button" tabindex="-1" aria-hidden="true" onclick={() => scroll(-1)} data-testid="tabs-before"><Icon name="back" /></button>
	{/if}
	<div class="tabbar" role="tablist" aria-label={t('prog.tabs')} bind:this={bar} onscroll={measure} data-testid="tabs">
		{#each tabs as tab, i (tab.id)}
			<a
				role="tab"
				id={`tab-${tab.id}`}
				data-tab={tab.id}
				href={tab.href}
				aria-selected={tab.id === active}
				aria-controls={panel}
				tabindex={tab.id === active ? 0 : -1}
				onkeydown={(e) => move(e, i)}>{tab.label}</a
			>
		{/each}
	</div>
	{#if more.after}
		<button class="tabmore after" type="button" tabindex="-1" aria-hidden="true" onclick={() => scroll(1)} data-testid="tabs-after"><Icon name="chevron" /></button>
	{/if}
</div>
