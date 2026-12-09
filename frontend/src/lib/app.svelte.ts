import { api, ApiError } from './api.ts';
import { pollDelay } from './operation.ts';
import { indexSchema, type SchemaIndex } from './schema.ts';
import type { SessionId } from './session.ts';
import { readStored, writeStored } from './storage.ts';
import type { Operation, SnapshotInfo, SnapshotList, SnapshotValues, Status } from './types.ts';

const DISMISSED_KEY = 'oap.dismissed';
const ALIGNMENT_KEY = 'oap.alignment';

/** What the last read or comparison found: the panel against one snapshot. */
export interface Alignment {
	opId: string;
	snapshot: string;
	at: string;
	identical: boolean;
	count: number;
}

function readAlignment(): Alignment | null {
	try {
		const raw = readStored(ALIGNMENT_KEY);
		return raw ? (JSON.parse(raw) as Alignment) : null;
	} catch {
		return null;
	}
}

class AppState {
	status = $state<Status | null>(null);
	/** Date.now() when the status arrived: countdowns count from it. */
	statusAt = $state(0);
	/** True while the page cannot reach the backend. */
	offline = $state(false);
	operation = $state<Operation | null>(null);
	snapshots = $state<SnapshotInfo[]>([]);
	problems = $state<SnapshotList['problems']>([]);
	snapshotsLoaded = $state(false);
	schema = $state<SchemaIndex | null>(null);
	schemaError = $state<string | null>(null);
	now = $state(Date.now());
	dismissed = $state<string | null>(readStored(DISMISSED_KEY));
	alignment = $state<Alignment | null>(readAlignment());

	#timer: ReturnType<typeof setTimeout> | undefined;
	#ticker: ReturnType<typeof setInterval> | undefined;
	#running = false;
	#schemaPromise: Promise<SchemaIndex> | null = null;
	#values = new Map<string, Promise<SnapshotValues>>();

	// Derived state. Getters keep the components short.
	get session(): SessionId {
		return this.status?.session.state ?? 'closed';
	}
	get configured(): boolean {
		return this.status?.configured ?? true;
	}
	get busy() {
		return this.status?.session.busy ?? this.operation?.busy ?? null;
	}
	/** Seconds until the write lock closes again, or null while it is locked. */
	get lockRemaining(): number | null {
		const lock = this.status?.write_lock;
		if (!lock || lock.locked || lock.expires_in === null) return null;
		const left = lock.expires_in - (this.now - this.statusAt) / 1000;
		return left > 0 ? left : null;
	}
	get writeLocked(): boolean {
		return this.lockRemaining === null;
	}
	/** Seconds until the next busy attempt. */
	get busyRemaining(): number | null {
		const left = this.busy?.next_retry_in;
		if (left === null || left === undefined) return null;
		return Math.max(0, left - (this.now - this.statusAt) / 1000);
	}
	get running(): boolean {
		return this.operation?.state === 'running';
	}
	get firstRun(): boolean {
		return this.snapshotsLoaded && this.snapshots.length === 0;
	}
	get latest(): SnapshotInfo | null {
		return this.snapshots[0] ?? null;
	}
	/** The alignment of the newest snapshot, when the last read or comparison was about it. */
	get alignedLatest(): Alignment | null {
		const a = this.alignment;
		return a && this.latest && a.snapshot === this.latest.id ? a : null;
	}

	/** Starts the polling loop. It returns the function that stops it. */
	start(): () => void {
		if (this.#running) return () => this.stop();
		this.#running = true;
		this.#ticker = setInterval(() => (this.now = Date.now()), 1000);
		const onVisible = () => document.visibilityState === 'visible' && void this.refresh();
		document.addEventListener('visibilitychange', onVisible);
		void this.refresh();
		void this.refreshSnapshots();
		return () => {
			document.removeEventListener('visibilitychange', onVisible);
			this.stop();
		};
	}

	stop(): void {
		this.#running = false;
		clearTimeout(this.#timer);
		clearInterval(this.#ticker);
	}

	/** Reads the status now and plans the next read. */
	async refresh(): Promise<void> {
		clearTimeout(this.#timer);
		try {
			const status = await api.status();
			this.offline = false;
			await this.#apply(status);
		} catch (error) {
			if (!(error instanceof ApiError)) throw error;
			this.offline = true;
		} finally {
			if (this.#running) this.#timer = setTimeout(() => void this.refresh(), pollDelay(this.status));
		}
	}

	async #apply(status: Status): Promise<void> {
		this.status = status;
		this.statusAt = Date.now();
		this.now = this.statusAt;
		if (status.operation) {
			this.operation = status.operation;
			return;
		}
		// The status carries a running operation only. An operation can start and end between two
		// polls (a refused code ends in a tenth of a second), so ask for the last one every time.
		const { operation } = await api.operation();
		this.operation = operation;
		if (operation) await this.#finished(operation);
		if (status.last_snapshot && status.last_snapshot.id !== this.snapshots[0]?.id) await this.refreshSnapshots();
	}

	async #finished(op: Operation): Promise<void> {
		if (op.state !== 'done' || !op.finished_at || this.alignment?.opId === op.id) return;
		if (op.kind === 'read' && op.result && 'duration_s' in op.result) {
			this.#setAlignment({ opId: op.id, snapshot: op.result.snapshot.id, at: op.finished_at, identical: true, count: 0 });
			await this.refreshSnapshots();
		} else if (op.kind === 'verify' && op.result && 'read_at' in op.result) {
			const r = op.result;
			this.#setAlignment({ opId: op.id, snapshot: r.snapshot, at: r.read_at, identical: r.identical ?? false, count: r.changes?.length ?? 0 });
		}
	}

	#setAlignment(alignment: Alignment): void {
		this.alignment = alignment;
		writeStored(ALIGNMENT_KEY, JSON.stringify(alignment));
	}

	async refreshSnapshots(): Promise<void> {
		try {
			const list = await api.snapshots();
			this.snapshots = list.snapshots;
			this.problems = list.problems;
			this.snapshotsLoaded = true;
		} catch (error) {
			if (!(error instanceof ApiError)) throw error;
		}
	}

	dismiss(op: Operation): void {
		this.dismissed = op.id;
		writeStored(DISMISSED_KEY, op.id);
	}

	/** Runs an API call that starts an operation, then polls at once. */
	async #begin(start: () => Promise<{ operation: Operation }>): Promise<Operation> {
		const { operation } = await start();
		this.operation = operation;
		await this.refresh();
		return operation;
	}

	startRead(note: string): Promise<Operation> {
		return this.#begin(() => api.startRead(note));
	}

	startTest(): Promise<Operation> {
		return this.#begin(() => api.startTest());
	}

	startVerify(snapshot: string): Promise<Operation> {
		return this.#begin(() => api.startVerify(snapshot));
	}

	async cancel(): Promise<void> {
		await api.cancel();
		await this.refresh();
	}

	async setWriteLock(unlocked: boolean): Promise<void> {
		const lock = await api.setWriteLock(unlocked);
		if (this.status) this.status = { ...this.status, write_lock: lock };
		this.statusAt = Date.now();
		this.now = this.statusAt;
	}

	/** The schema never changes while the app runs: load it once. */
	ensureSchema(): Promise<SchemaIndex> {
		this.#schemaPromise ??= api.schema().then(
			(schema) => (this.schema = indexSchema(schema)),
			(error: unknown) => {
				this.#schemaPromise = null;
				this.schemaError = error instanceof Error ? error.message : String(error);
				throw error;
			}
		);
		return this.#schemaPromise;
	}

	/** Values of a snapshot. A snapshot never changes, so each answer is kept. */
	values(id: string, codes = false): Promise<SnapshotValues> {
		const key = `${id}|${codes}`;
		let cached = this.#values.get(key);
		if (!cached) {
			cached = api.values(id, codes);
			cached.catch(() => this.#values.delete(key));
			this.#values.set(key, cached);
		}
		return cached;
	}

	forget(id: string): void {
		for (const key of [...this.#values.keys()]) if (key.startsWith(id + '|')) this.#values.delete(key);
	}
}

export const app = new AppState();
