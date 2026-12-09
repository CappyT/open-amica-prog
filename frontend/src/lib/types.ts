// Shapes of the backend API. They follow src/open_amica_prog/server/serialize.py.

export type SessionStateId = 'closed' | 'open' | 'busy' | 'refused' | 'unreachable' | 'error';

export interface Failure {
	code: string;
	message: string;
}

export interface BusyInfo {
	attempt: number;
	attempts: number;
	next_retry_at: string | null;
	next_retry_in: number | null;
}

export type StepId = 'connection' | 'read' | 'close';
export type StepState = 'pending' | 'active' | 'done' | 'failed' | 'cancelled';
export type OperationKind = 'read' | 'verify' | 'test';
export type OperationState = 'running' | 'done' | 'failed' | 'cancelled';

export interface SnapshotInfo {
	id: string;
	seq: number;
	created_at: string;
	kind: 'manual' | 'automatic';
	note: string;
	sha256: string;
	firmware: string;
	hardware: string;
	web_version: number;
}

export interface ByteRange {
	address: number;
	length: number;
}

export type Value = string | number | boolean | number[] | null;

export interface Change {
	section: string;
	table: string;
	index: number;
	param: string;
	old: Value;
	new: Value;
	sensitive: boolean;
	old_applies: boolean;
	new_applies: boolean;
	danger: string[];
}

export interface DiffResult {
	identical: boolean;
	changes: Change[];
	unmodelled: ByteRange[];
}

export interface DeviceInfo {
	model: string;
	firmware: string;
	hardware: string;
	web_version: number;
}

export interface Operation {
	id: string;
	kind: OperationKind;
	state: OperationState;
	started_at: string;
	finished_at: string | null;
	step: StepId | null;
	steps: { id: StepId; state: StepState }[];
	blocks: { done: number; total: number };
	busy: BusyInfo | null;
	result:
		| ({ snapshot: SnapshotInfo; duration_s: number } & Partial<DiffResult>)
		| ({ snapshot: string; read_at: string } & DiffResult)
		| { device: DeviceInfo }
		| null;
	error: Failure | null;
}

export interface ReadResult {
	snapshot: SnapshotInfo;
	duration_s: number;
}
export interface VerifyResult extends DiffResult {
	snapshot: string;
	read_at: string;
}

export interface Status {
	configured: boolean;
	session: { state: SessionStateId; busy: BusyInfo | null; error: Failure | null };
	operation: Operation | null;
	write_lock: { locked: boolean; expires_at: string | null; expires_in: number | null };
	last_snapshot: { id: string; created_at: string; kind: 'manual' | 'automatic' } | null;
}

export interface Settings {
	configured: boolean;
	host: string;
	port: number;
	technician_code: string;
	remote_code: string;
}

export interface SnapshotList {
	snapshots: SnapshotInfo[];
	problems: { name: string; reason: string }[];
}

export interface TableValues {
	rows: Record<string, Value>[];
	/** For each element, the keys of the parameters that the panel does not use there. */
	inactive: string[][];
}

export interface SnapshotValues {
	snapshot: SnapshotInfo;
	tables: Record<string, TableValues>;
}

export interface DiffResponse extends DiffResult {
	from: string;
	to: string;
}

export interface HelpParts {
	what?: string;
	practice?: string;
	usual?: string;
	wrong?: string;
}

export interface ParamHelp {
	it: HelpParts;
	en: HelpParts;
	unverified: boolean;
	question: string | null;
}

export interface Choice {
	raw: number;
	label_it: string;
	plain_it: string;
	label_en: string;
}

export type ParamKind = 'int' | 'bool' | 'enum' | 'bitset' | 'text' | 'digits';

export interface SchemaParam {
	key: string;
	label_it: string;
	plain_it: string;
	label_en: string;
	kind: ParamKind;
	choices: Choice[];
	range: { min: number | null; max: number | null } | null;
	unit: string | null;
	sensitive: boolean;
	advanced: string | null;
	conditional: boolean;
	help: ParamHelp | null;
}

export interface SchemaTable {
	key: string;
	label_it: string;
	plain_it: string;
	label_en: string;
	count: number;
	params: SchemaParam[];
}

export interface SchemaSection {
	key: string;
	label_it: string;
	label_en: string;
	tables: SchemaTable[];
}

export interface Schema {
	image_size: number;
	danger_rules: string[];
	sections: SchemaSection[];
}
