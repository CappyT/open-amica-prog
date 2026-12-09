// Starts scripts/dev_server.py: the real backend on a simulated panel with an invented house.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import net from 'node:net';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));

function freePort() {
	return new Promise((resolve, reject) => {
		const probe = net.createServer();
		probe.listen(0, '127.0.0.1', () => {
			const { port } = probe.address();
			probe.close(() => resolve(port));
		});
		probe.on('error', reject);
	});
}

/**
 * Options: unconfigured, empty, verifyAfterWrite, busyInterval (s), busyAttempts, stepDelay (s), latency (s).
 * Returns { api, control(path, body), close }. api is the origin of the API and the page.
 */
export async function startDevServer(options = {}) {
	const python = root + '.venv/bin/python';
	if (!existsSync(python)) throw new Error('no virtualenv: expected ' + python);
	const [port, controlPort] = [await freePort(), await freePort()];
	const args = [
		root + 'scripts/dev_server.py', '--port', String(port), '--control-port', String(controlPort),
		'--busy-interval', String(options.busyInterval ?? 2), '--busy-attempts', String(options.busyAttempts ?? 5),
		'--step-delay', String(options.stepDelay ?? 0.03)
	];
	if (options.unconfigured) args.push('--unconfigured');
	if (options.empty) args.push('--empty');
	if (options.verifyAfterWrite) args.push('--verify-after-write');
	if (options.latency) args.push('--latency', String(options.latency));
	const child = spawn(python, args, { cwd: root, stdio: ['ignore', 'pipe', 'pipe'], detached: true });
	let log = '';
	await new Promise((resolve, reject) => {
		const timer = setTimeout(() => reject(new Error('dev server did not start:\n' + log)), 30_000);
		const onData = (chunk) => {
			log += chunk;
			if (/^READY /m.test(log)) {
				clearTimeout(timer);
				resolve();
			}
		};
		child.stdout.on('data', onData);
		child.stderr.on('data', onData);
		child.on('exit', () => reject(new Error('dev server exited:\n' + log)));
	});
	return {
		api: `http://127.0.0.1:${port}`,
		async control(path, body) {
			const response = await fetch(`http://127.0.0.1:${controlPort}/control/${path}`, {
				method: body === undefined ? 'GET' : 'POST',
				headers: { 'content-type': 'application/json' },
				body: body === undefined ? undefined : JSON.stringify(body)
			});
			return response.json();
		},
		async close() {
			try {
				process.kill(-child.pid, 'SIGTERM');
			} catch {
				return;
			}
			await new Promise((resolve) => {
				const timer = setTimeout(() => {
					try {
						process.kill(-child.pid, 'SIGKILL');
					} catch {
						// gone
					}
					resolve();
				}, 5000);
				child.once('exit', () => {
					clearTimeout(timer);
					resolve();
				});
			});
		}
	};
}
