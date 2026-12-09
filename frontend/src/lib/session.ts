import type { Key } from './i18n/en.ts';
import type { IconName } from './Icon.svelte';

// The backend sends the first six. The last two belong to the write flow (issue 9): the guide
// describes them, the page does not show them yet.
export const SESSION_STATES = ['closed', 'open', 'busy', 'refused', 'unreachable', 'error', 'interrupted', 'mismatch'] as const;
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
	interrupted: { icon: 'warning', tone: 'bad', label: 'session.interrupted.label', text: 'session.interrupted.text' },
	mismatch: { icon: 'diff', tone: 'bad', label: 'session.mismatch.label', text: 'session.mismatch.text' }
};
