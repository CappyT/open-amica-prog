<script lang="ts">
	import Icon from './Icon.svelte';
	import { t } from './i18n.svelte.ts';
	import { SYNTHETIC_PENDING } from './synthetic.ts';
</script>

<div class="tray" role="status">
	<span>
		<Icon name="pending" />
		<span><b>{t('tray.count', { n: SYNTHETIC_PENDING.values })}</b> {t('tray.sections', { s: SYNTHETIC_PENDING.sections })}</span>
	</span>
</div>
