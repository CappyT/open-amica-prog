// A reverse proxy that mounts the backend under a path prefix, as Home Assistant ingress does.
// It strips the prefix and forwards. A request outside the prefix gets 404 and is recorded.
import http from 'node:http';

/** upstream is an origin such as http://127.0.0.1:8099. prefix is '/a/b' with no trailing slash. */
export function startPrefixProxy(upstream, prefix) {
	const target = new URL(upstream);
	const escaped = [];
	const served = [];
	const server = http.createServer((req, res) => {
		const url = new URL(req.url, 'http://x');
		if (!url.pathname.startsWith(prefix + '/')) {
			escaped.push(req.method + ' ' + req.url);
			res.writeHead(404, { 'content-type': 'text/plain' });
			res.end('outside the prefix');
			return;
		}
		const path = url.pathname.slice(prefix.length) + url.search;
		served.push(req.method + ' ' + path);
		const forward = http.request(
			{ host: target.hostname, port: target.port, path, method: req.method, headers: { ...req.headers, host: target.host } },
			(answer) => {
				res.writeHead(answer.statusCode ?? 502, answer.headers);
				answer.pipe(res);
			}
		);
		forward.on('error', (error) => {
			res.writeHead(502, { 'content-type': 'text/plain' });
			res.end(String(error));
		});
		req.pipe(forward);
	});
	return new Promise((resolve) =>
		server.listen(0, '127.0.0.1', () =>
			resolve({
				origin: `http://127.0.0.1:${server.address().port}`,
				escaped,
				served,
				close: () => new Promise((done) => (server.closeAllConnections(), server.close(done)))
			})
		)
	);
}
