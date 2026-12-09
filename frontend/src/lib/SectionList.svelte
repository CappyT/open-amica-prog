<script lang="ts">
	import { t, type Key } from './i18n.svelte.ts';
	import { SYNTHETIC_SECTIONS } from './synthetic.ts';
</script>

<ul class="panel secs">
	{#each SYNTHETIC_SECTIONS as s (s.n)}
		<li>
			<span class="sn mono">{String(s.n).padStart(2, '0')}</span>
			<span class="snm">{t(`sec.${s.n}.plain` as Key)}<span class="vt">{t(`sec.${s.n}.term` as Key)}</span></span>
			<span class="sc">{t(`sec.${s.n}.count` as Key, s.count)}</span>
			<span class="ss">
				{#if s.changes > 0}<span class="modtag">{s.changes === 1 ? t('mods.one') : t('mods.other', { n: s.changes })}</span>{/if}
			</span>
		</li>
	{/each}
</ul>
