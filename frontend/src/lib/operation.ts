import type { Key } from './i18n/en.ts';
import type { Failure, Operation, OperationKind, Status, StepId } from './types.ts';

/** The error codes that the backend sends. Each has a text and an action in the dictionaries. */
export const ERROR_CODES = [
	'busy', 'remote_code_refused', 'technician_code_refused', 'timeout', 'connection_failed',
	'unsupported_version', 'read_error', 'protocol_error', 'storage_error', 'internal',
	'invalid_config', 'cancelled', 'not_configured', 'operation_running', 'network',
	'nothing_to_write', 'snapshot_unreadable'
] as const;

export function errorKeys(failure: Failure): { what: Key; todo: Key } {
	const code = (ERROR_CODES as readonly string[]).includes(failure.code) ? failure.code : 'generic';
	return { what: `err.${code}.what` as Key, todo: `err.${code}.do` as Key };
}

export function stepLabel(kind: OperationKind, step: StepId): Key {
	if (step === 'read') return kind === 'verify' ? 'op.step.readVerify' : kind === 'restore' ? 'op.step.backup' : 'op.step.read';
	return `op.step.${step}` as Key;
}

/** The routes where a finished read or comparison shows its result: where the owner starts one. */
const RESULT_ROUTES = ['/', '/leggi'];

/**
 * Whether the page shows the operation in the panel: always while it runs. A failure stays on every
 * page until dismissed. A result shows only where the owner starts the operation.
 */
export function panelVisible(op: Operation | null, dismissed: string | null, route = '/'): boolean {
	if (!op) return false;
	if (op.state === 'running') return true;
	// A finished connection test shows its result in the status screen.
	if (op.kind === 'test' || op.id === dismissed) return false;
	// A restore ends with a result that the owner must read, on whatever page he is.
	return op.state === 'failed' || op.kind === 'restore' || RESULT_ROUTES.includes(route);
}

/** Cancel stops a restore until its write starts. After that the write runs to the end. */
export function writeStarted(op: Operation): boolean {
	return op.kind === 'restore' && op.steps.some((s) => s.id === 'write' && s.state !== 'pending');
}

/** The percentage of read blocks that are done, 0 to 100. */
export function blockPercent(done: number, total: number): number {
	return total > 0 ? Math.round((done / total) * 100) : 0;
}

/** Fast while an operation runs, so the page shows its progress. Slow when nothing happens. */
export function pollDelay(status: Status | null): number {
	if (!status) return 3000;
	if (status.operation) return 700;
	if (status.session.state === 'busy') return 1500;
	return 5000;
}
