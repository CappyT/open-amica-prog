import type { Key } from './i18n/en.ts';
import type { IconName } from './Icon.svelte';

// The ids are the ones that the backend sends. The last three come from a restore (issue 9).
export const SESSION_STATES = [
	'closed', 'open', 'busy', 'refused', 'unreachable', 'error',
	'write_interrupted', 'written_not_verified', 'readback_different'
] as const;
export type SessionId = (typeof SESSION_STATES)[number];
export type Tone = 'neutral' | 'warn' | 'bad';

export interface SessionInfo {
	icon: IconName;
	tone: Tone;
	label: Key;
	text: Key;
}

export const SESSION: Record<SessionId, SessionInfo> = {
	closed: { icon: 'link', tone: 'neutral', label: 'session.closed.label', text: 'session.closed.text' },
	open: { icon: 'activity', tone: 'warn', label: 'session.open.label', text: 'session.open.text' },
	busy: { icon: 'ban', tone: 'warn', label: 'session.busy.label', text: 'session.busy.text' },
	refused: { icon: 'key-off', tone: 'bad', label: 'session.refused.label', text: 'session.refused.text' },
	unreachable: { icon: 'unplug', tone: 'bad', label: 'session.unreachable.label', text: 'session.unreachable.text' },
	error: { icon: 'octagon', tone: 'bad', label: 'session.error.label', text: 'session.error.text' },
	write_interrupted: { icon: 'warning', tone: 'bad', label: 'session.interrupted.label', text: 'session.interrupted.text' },
	written_not_verified: { icon: 'check', tone: 'warn', label: 'session.unverified.label', text: 'session.unverified.text' },
	readback_different: { icon: 'diff', tone: 'bad', label: 'session.mismatch.label', text: 'session.mismatch.text' }
};
