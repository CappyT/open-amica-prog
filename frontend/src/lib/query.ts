/**
 * The query of the route. The router keeps the route in the URL fragment, so the query sits
 * inside the fragment ("#/cronologia/ab12?vs=panel") and url.searchParams does not see it.
 */
export function routeQuery(url: { hash: string }): URLSearchParams {
	const fragment = url.hash.replace(/^#/, '');
	const at = fragment.indexOf('?');
	return new URLSearchParams(at < 0 ? '' : fragment.slice(at + 1));
}
