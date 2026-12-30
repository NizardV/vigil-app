import { get, type Finding } from '#lib/api.ts';

export const load = async ({ fetch, url }: { fetch: typeof globalThis.fetch; url: URL }) => {
	const ignored = url.searchParams.has('ignorees');
	return { ignored, findings: await get<Finding[]>(`/findings${ignored ? '?ignored=true' : ''}`, fetch) };
};
