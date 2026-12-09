<script lang="ts">
	import { app } from '#lib/app.svelte.ts';
	import { t } from '#lib/i18n.svelte.ts';
	import SectionList from '#lib/SectionList.svelte';
</script>

<section>
	<div class="head">
		<div>
			<h1>{t('prog.title')}</h1>
			<p>{t('prog.lead')}</p>
		</div>
	</div>
	{#if app.firstRun}
		<div class="panel empty">
			<b>{t('sections.empty.title')}</b>
			<p>{t('sections.empty.text')}</p>
		</div>
	{:else}
		<SectionList />
		<p class="lockhint">{t('sections.note')}</p>
	{/if}
</section>
