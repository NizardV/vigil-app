import { get, type Finding } from '#lib/api.ts';

export const load = async ({ fetch }: { fetch: typeof globalThis.fetch }) => ({
	findings: await get<Finding[]>('/findings', fetch)
});
