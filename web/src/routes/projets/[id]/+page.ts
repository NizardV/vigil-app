import { error } from '@sveltejs/kit';
import { get, type ProjectDetail } from '#lib/api.ts';

export const load = async ({ fetch, params }: { fetch: typeof globalThis.fetch; params: { id: string } }) => {
	if (!/^\d+$/.test(params.id)) error(404);
	try {
		return await get<ProjectDetail>(`/projects/${params.id}`, fetch);
	} catch (cause) {
		if (cause instanceof Error && cause.message.endsWith(' 404')) error(404);
		throw cause;
	}
};
