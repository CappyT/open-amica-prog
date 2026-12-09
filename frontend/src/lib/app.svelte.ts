import type { SessionId } from './session.ts';

/** State that the page owns until the backend exists. */
class AppState {
	firstRun = $state(false);
	writeLocked = $state(true);
	session = $state<SessionId>('closed');
}

export const app = new AppState();
