// A small static server for build/. It mounts the files under a path prefix, as Home Assistant
// ingress does, and records every request that falls outside the prefix.
import { createReadStream, existsSync, statSync } from 'node:fs';
import http from 'node:http';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../build/', import.meta.url));
const TYPES = {
	'.html': 'text/html; charset=utf-8',
	'.js': 'text/javascript; charset=utf-8',
	'.css': 'text/css; charset=utf-8',
	'.woff2': 'font/woff2',
	'.json': 'application/json',
	'.svg': 'image/svg+xml'
};

/** Starts the server on a free port. prefix is '' or '/a/b' without a trailing slash. */
export function serveBuild(prefix) {
	const escaped = [];
	const missing = [];
	const server = http.createServer((req, res) => {
		const url = new URL(req.url, 'http://x');
		if (prefix && !url.pathname.startsWith(prefix + '/') && url.pathname !== prefix) {
			escaped.push(req.method + ' ' + req.url);
			res.writeHead(404, { 'content-type': 'text/plain' });
			res.end('outside the prefix');
			return;
		}
		let rel = decodeURIComponent(url.pathname.slice(prefix.length)) || '/';
		if (rel.endsWith('/')) rel += 'index.html';
		const file = normalize(join(root, rel));
		if (!file.startsWith(root) || !existsSync(file) || !statSync(file).isFile()) {
			missing.push(req.url);
			res.writeHead(404, { 'content-type': 'text/plain' });
			res.end('not found');
			return;
		}
		res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
		createReadStream(file).pipe(res);
	});
	return new Promise((resolve) =>
		server.listen(0, '127.0.0.1', () =>
			resolve({
				origin: `http://127.0.0.1:${server.address().port}`,
				escaped,
				missing,
				close: () => new Promise((done) => server.close(done))
			})
		)
	);
}
