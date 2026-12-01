import { useApi } from '../useApi';
import { applyServerState } from './applyServerState';
import { useToasts } from './useToasts';
import type { CommandName, CommandPayloads } from '../../types';

export function useCommands() {
	const api = useApi();
	const { showToast } = useToasts();

	async function sendCmd<C extends CommandName>(cmd: C, data?: CommandPayloads[C]) {
		try {
			const res = await api.command(cmd, data);
			if (res?.state) {
				applyServerState(res.state);
			}
			return res;
		} catch (err) {
			console.error(err);
			showToast('Error mandando comando fiera.', 'error');
		}
	}

	return { sendCmd };
}
