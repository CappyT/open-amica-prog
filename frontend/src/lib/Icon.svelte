<script lang="ts" module>
	// 24 x 24 outline icons, from the comp.
	const paths = {
		link: ['M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1', 'M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1'],
		lock: ['M5 11h14v10H5z', 'M8 11V7a4 4 0 0 1 8 0v4'],
		unlock: ['M5 11h14v10H5z', 'M8 11V7a4 4 0 0 1 7.6-1.7'],
		clock: ['M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z', 'M12 8v4l3 2'],
		download: ['M12 4v11', 'M7 11l5 5 5-5', 'M5 20h14'],
		compare: ['M4 8h13', 'M14 5l3 3-3 3', 'M20 16H7', 'M10 13l-3 3 3 3'],
		help: ['M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17z', 'M9.6 9.6a2.5 2.5 0 1 1 3.6 2.2c-.8.5-1.2 1-1.2 1.8', 'M12 16.9v.1'],
		info: ['M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17z', 'M12 11v5.5', 'M12 7.7v.1'],
		chevron: ['M9 6l6 6-6 6'],
		check: ['M5 12.5l4.5 4.5L19 7.5'],
		close: ['M6 6l12 12', 'M18 6L6 18'],
		ban: ['M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z', 'M6.5 6.5l11 11'],
		'key-off': ['M14 7a4 4 0 1 0-3.5 5.9', 'M10.5 13 4 19.5V21h3v-2h2v-2h2', 'M4 4l16 16'],
		unplug: ['M9 4v4', 'M15 4v4', 'M7 8h10v3a5 5 0 0 1-5 5 5 5 0 0 1-5-5z', 'M12 16v4', 'M4 4l16 16'],
		warning: ['M12 4l9 16H3z', 'M12 10v5', 'M12 17.6v.1'],
		diff: ['M5 9h14', 'M5 15h14', 'M9 4l-2 16', 'M17 4l-2 16'],
		activity: ['M3 12h4l3-7 4 14 3-7h4'],
		file: ['M7 3h7l4 4v14H7z', 'M14 3v4h4'],
		pending: ['M12 20V9', 'M7 13l5-5 5 5', 'M5 4h14'],
		octagon: ['M8 3h8l5 5v8l-5 5H8l-5-5V8z', 'M9.5 9.5l5 5', 'M14.5 9.5l-5 5'],
		trash: ['M5 7h14', 'M10 7V4h4v3', 'M7 7l1 13h8l1-13', 'M10 11v6', 'M14 11v6'],
		pencil: ['M4 20l1-4L16 5l3 3L8 19z', 'M14 7l3 3'],
		upload: ['M12 16V5', 'M7 9l5-5 5 5', 'M5 20h14'],
		back: ['M15 6l-6 6 6 6'],
		search: ['M11 5a6 6 0 1 0 0 12 6 6 0 0 0 0-12z', 'M16 16l4 4'],
		refresh: ['M20 11a8 8 0 0 0-14-4', 'M5 3v4h4', 'M4 13a8 8 0 0 0 14 4', 'M19 21v-4h-4']
	} as const;
	export type IconName = keyof typeof paths;
</script>

<script lang="ts">
	let { name }: { name: IconName } = $props();
</script>

<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">
	{#each paths[name] as d (d)}<path {d} />{/each}
</svg>
