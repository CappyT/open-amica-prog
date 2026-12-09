<script lang="ts">
	import { app } from '#lib/app.svelte.ts';
	import Icon from '#lib/Icon.svelte';
	import { t } from '#lib/i18n.svelte.ts';
</script>

<section>
	<div class="head">
		<div><h1>{t('backup.title')}</h1></div>
	</div>
	{#if app.firstRun}
		<div class="panel empty">
			<b>{t('backup.empty.title')}</b>
			<p>{t('backup.empty.text')}</p>
			<div class="acts">
				<button class="btn primary"><Icon name="download" /> {t('tl.empty.action')}</button>
				<button class="btn"><Icon name="file" /> {t('backup.empty.import')}</button>
			</div>
		</div>
	{:else}
		<div class="panel empty">
			<p>{t('backup.pick')}</p>
			<p>{t('backup.notAvailable')}</p>
		</div>
	{/if}
</section>
