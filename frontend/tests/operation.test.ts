import { describe, expect, it } from 'vitest';
import { blockPercent, errorKeys, panelVisible, writeStarted, pollDelay, stepLabel } from '../src/lib/operation.ts';
import type { Operation, Status } from '../src/lib/types.ts';

const op = (over: Partial<Operation>): Operation => ({
	id: 'o1', kind: 'read', state: 'running', started_at: '2026-12-09T10:00:00Z', finished_at: null, step: null,
	steps: [], blocks: { done: 0, total: 0 }, busy: null, result: null, error: null, ...over
});

describe('panelVisible', () => {
	it('shows a running operation of any kind', () => {
		expect(panelVisible(op({ state: 'running', kind: 'test' }), null)).toBe(true);
	});
	it('keeps a failed read until the owner dismisses it', () => {
		expect(panelVisible(op({ state: 'failed' }), null)).toBe(true);
		expect(panelVisible(op({ state: 'failed' }), 'o1')).toBe(false);
		expect(panelVisible(op({ state: 'failed' }), 'other')).toBe(true);
	});
	it('shows a result only where the owner starts an operation', () => {
		expect(panelVisible(op({ state: 'done' }), null, '/leggi')).toBe(true);
		expect(panelVisible(op({ state: 'done' }), null, '/')).toBe(true);
		expect(panelVisible(op({ state: 'done' }), null, '/programmazione')).toBe(false);
		expect(panelVisible(op({ state: 'cancelled' }), null, '/cronologia/[id]')).toBe(false);
		expect(panelVisible(op({ state: 'failed' }), null, '/programmazione')).toBe(true);
	});
	it('keeps a restore result on every page until dismissed', () => {
		const restore = op({ kind: 'restore', state: 'done' });
		expect(panelVisible(restore, null, '/programmazione')).toBe(true);
		expect(panelVisible(restore, restore.id, '/leggi')).toBe(false);
	});
	it('stops the cancel button when the write starts', () => {
		const steps = (write: 'pending' | 'active') => [{ id: 'read' as const, state: 'done' as const }, { id: 'write' as const, state: write }];
		expect(writeStarted(op({ kind: 'restore', steps: steps('pending') }))).toBe(false);
		expect(writeStarted(op({ kind: 'restore', steps: steps('active') }))).toBe(true);
		expect(writeStarted(op({ kind: 'read', steps: steps('active') }))).toBe(false);
	});
	it('leaves a finished connection test to the status screen', () => {
		expect(panelVisible(op({ state: 'done', kind: 'test' }), null)).toBe(false);
		expect(panelVisible(op({ state: 'failed', kind: 'test' }), null)).toBe(false);
	});
	it('shows nothing without an operation', () => {
		expect(panelVisible(null, null)).toBe(false);
	});
});

describe('errorKeys', () => {
	it('uses the text of a known code and the generic text for an unknown one', () => {
		expect(errorKeys({ code: 'busy', message: '' })).toEqual({ what: 'err.busy.what', todo: 'err.busy.do' });
		expect(errorKeys({ code: 'brand_new', message: '' }).what).toBe('err.generic.what');
	});
});

describe('stepLabel and blockPercent', () => {
	it('names the read step by the kind of operation', () => {
		expect(stepLabel('read', 'read')).toBe('op.step.read');
		expect(stepLabel('verify', 'read')).toBe('op.step.readVerify');
		expect(stepLabel('test', 'connection')).toBe('op.step.connection');
	});
	it('computes the percentage of blocks', () => {
		expect(blockPercent(0, 0)).toBe(0);
		expect(blockPercent(46, 92)).toBe(50);
		expect(blockPercent(92, 92)).toBe(100);
	});
});

describe('pollDelay', () => {
	const status = (over: Partial<Status>): Status => ({
		configured: true, session: { state: 'closed', busy: null, error: null }, operation: null,
		last_snapshot: null, ...over
	});
	it('polls fast during an operation and slow when idle', () => {
		expect(pollDelay(status({ operation: op({}) }))).toBeLessThan(1000);
		expect(pollDelay(status({}))).toBe(5000);
		expect(pollDelay(null)).toBe(3000);
	});
});
