// SYNTHETIC DATA. Every value here is invented for the interface scaffold. None of it describes a
// real installation. The backend API replaces this module.
import type { Key } from './i18n/en.ts';

export const SYNTHETIC_NOW = '2026-12-09T10:48:00Z';
export const SYNTHETIC_UNLOCK_TIME = '9:41';
export const SYNTHETIC_LOCK_AT = '10:54';

export interface SyntheticSnapshot {
	id: string;
	at: string;
	note: Key | null;
	kind: 'manual' | 'auto';
	/** 0 means the snapshot equals the panel. */
	differs: number;
}

export const SYNTHETIC_SNAPSHOTS: SyntheticSnapshot[] = [
	{ id: 'a41f09c', at: '2026-12-09T10:42:00Z', note: 'snap.note.december', kind: 'manual', differs: 0 },
	{ id: '19b03aa', at: '2026-11-02T18:04:00Z', note: null, kind: 'auto', differs: 3 },
	{ id: 'e80c4f6', at: '2026-11-02T17:51:00Z', note: 'snap.note.garage', kind: 'manual', differs: 3 },
	{ id: '03d9a17', at: '2026-06-14T09:20:00Z', note: 'snap.note.first', kind: 'manual', differs: 7 }
];

export const SYNTHETIC_PENDING = { values: 4, sections: 3 };
export const SYNTHETIC_CLOCK_AHEAD = { min: 2, sec: 14 };

export interface SyntheticSection {
	n: number;
	/** Parameters of the count text: {a}, {b}, {c}. */
	count: Record<string, number>;
	changes: number;
}

// The 12 sections in vendor order. The limits come from PRODUCT.md.
export const SYNTHETIC_SECTIONS: SyntheticSection[] = [
	{ n: 1, count: { a: 16, b: 64 }, changes: 2 },
	{ n: 2, count: { a: 9 }, changes: 0 },
	{ n: 3, count: { a: 3, b: 16 }, changes: 0 },
	{ n: 4, count: { a: 8 }, changes: 0 },
	{ n: 5, count: {}, changes: 0 },
	{ n: 6, count: { a: 20 }, changes: 1 },
	{ n: 7, count: { a: 5 }, changes: 1 },
	{ n: 8, count: { a: 4, b: 76 }, changes: 0 },
	{ n: 9, count: { a: 2, b: 1, c: 1 }, changes: 0 },
	{ n: 10, count: { a: 1, b: 8 }, changes: 0 },
	{ n: 11, count: { a: 3, b: 10 }, changes: 0 },
	{ n: 12, count: { a: 4, b: 8 }, changes: 0 }
];

export interface ConnectionField {
	id: 'ip' | 'port' | 'tech' | 'remote';
	value: string;
	secret: boolean;
	label: Key;
	term: Key;
	help: { title: Key; text: Key }[];
}

// The addresses and codes are invented. 192.0.2.0/24 is the documentation range.
export const SYNTHETIC_CONNECTION: ConnectionField[] = [
	{
		id: 'ip', value: '192.0.2.40', secret: false, label: 'conn.ip.label', term: 'conn.ip.term',
		help: [
			{ title: 'help.what', text: 'conn.ip.what' },
			{ title: 'help.practice', text: 'conn.ip.practice' },
			{ title: 'help.wrong', text: 'conn.ip.wrong' }
		]
	},
	{
		id: 'port', value: '5000', secret: false, label: 'conn.port.label', term: 'conn.port.term',
		help: [
			{ title: 'help.what', text: 'conn.port.what' },
			{ title: 'help.usual', text: 'conn.port.usual' },
			{ title: 'help.wrong', text: 'conn.port.wrong' }
		]
	},
	{
		id: 'tech', value: '482913', secret: true, label: 'conn.tech.label', term: 'conn.tech.term',
		help: [
			{ title: 'help.what', text: 'conn.tech.what' },
			{ title: 'help.usual', text: 'conn.tech.usual' },
			{ title: 'help.wrong', text: 'conn.tech.wrong' }
		]
	},
	{
		id: 'remote', value: '735108', secret: true, label: 'conn.remote.label', term: 'conn.remote.term',
		help: [
			{ title: 'help.what', text: 'conn.remote.what' },
			{ title: 'help.usual', text: 'conn.remote.usual' },
			{ title: 'help.wrong', text: 'conn.remote.wrong' }
		]
	}
];

export const GUIDE_TERMS = ['panel', 'zone', 'area', 'arm', 'open', 'scenario', 'backup', 'pending', 'write', 'verify', 'session'] as const;
