import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import type { Schema } from '../src/lib/types.ts';

const root = fileURLToPath(new URL('../../', import.meta.url));
const python = root + '.venv/bin/python';

/**
 * The real schema of the backend, from its Python code. It guards against drift: a new danger
 * rule or a new group of advanced parameters must get a text here. Null when the virtualenv is
 * missing, so that the front end tests still run alone.
 */
export function loadBackendSchema(): Schema | null {
	if (!existsSync(python)) return null;
	const out = execFileSync(
		python,
		['-c', 'import json;from open_amica_prog.server.serialize import schema_json as s;print(json.dumps(s()))'],
		{ cwd: root, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 }
	);
	return JSON.parse(out) as Schema;
}
