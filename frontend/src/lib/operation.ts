import type { Key } from './i18n/en.ts';
import type { Failure, Operation, OperationKind, Status, StepId } from './types.ts';

/** The error codes that the backend sends. Each has a text and an action in the dictionaries. */
export const ERROR_CODES = [
	'busy', 'remote_code_refused', 'technician_code_refused', 'timeout', 'connection_failed',
	'unsupported_version', 'read_error', 'protocol_error', 'storage_error', 'internal',
	'invalid_config', 'cancelled', 'not_configured', 'operation_running', 'network'
] as const;

export function errorKeys(failure: Failure): { what: Key; todo: Key } {
	const code = (ERROR_CODES as readonly string[]).includes(failure.code) ? failure.code : 'generic';
	return { what: `err.${code}.what` as Key, todo: `err.${code}.do` as Key };
}

export function stepLabel(kind: OperationKind, step: StepId): Key {
	if (step === 'read') return kind === 'verify' ? 'op.step.readVerify' : 'op.step.read';
	return step === 'connection' ? 'op.step.connection' : 'op.step.close';
}

/** Whether the page shows the operation in the panel: always while it runs, until dismissed after. */
export function panelVisible(op: Operation | null, dismissed: string | null): boolean {
	if (!op) return false;
	if (op.state === 'running') return true;
	// A finished connection test shows its result in the status screen.
	return op.kind !== 'test' && op.id !== dismissed;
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
