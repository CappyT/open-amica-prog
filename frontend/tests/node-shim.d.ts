// The tests use three Node functions. This file declares them, so the project needs no @types/node.
declare module 'node:child_process' {
	export function execFileSync(file: string, args: string[], options: { cwd: string; encoding: 'utf8'; maxBuffer: number }): string;
}
declare module 'node:fs' {
	export function existsSync(path: string): boolean;
}
declare module 'node:url' {
	export function fileURLToPath(url: URL): string;
}
