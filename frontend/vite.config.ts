import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		sveltekit({
			adapter: adapter({ pages: 'build', assets: 'build' }),
			// The route lives in the URL fragment, so the single HTML file loads from any path
			// prefix, such as the Home Assistant ingress path.
			router: { type: 'hash' },
			version: { pollInterval: 0 }
		})
	]
});
