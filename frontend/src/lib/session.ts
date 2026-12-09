import type { Key } from './i18n/en.ts';
import type { IconName } from './Icon.svelte';

export const SESSION_STATES = ['closed', 'open', 'busy', 'refused', 'unreachable', 'interrupted', 'mismatch'] as const;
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
	interrupted: { icon: 'warning', tone: 'bad', label: 'session.interrupted.label', text: 'session.interrupted.text' },
	mismatch: { icon: 'diff', tone: 'bad', label: 'session.mismatch.label', text: 'session.mismatch.text' }
};
