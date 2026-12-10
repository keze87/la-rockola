export interface Track {
	album?: string | null;
	artist?: string;
	bpm?: number;
	count?: number;
	display_artist: string;
	display_title: string;
	duration_str?: string;
	duration?: number;
	duplicate_count?: number;
	is_duplicate?: boolean;
	mood_score?: number;
	path: string;
	title?: string;
}

export interface ScanStatus {
	is_scanning: boolean;
	is_analyzing_mood?: boolean;
	phase: 'idle' | 'discovering' | 'metadata' | 'mood' | 'reconciling';
	current: number;
	total: number;
	message: string;
}

export type DjMode = 'shuffle' | 'favorites' | 'library';

export interface PlayerState {
	boot_id?: string;
	current_track?: string;
	dj_carpincho_enabled?: boolean;
	dj_mode?: DjMode;
	dj_next_track?: Track | null;
	dj_safe_mode?: boolean;
	duration?: number;
	favorites?: string[];
	has_edge_tts?: boolean;
	has_expired_session?: boolean;
	has_ffmpeg?: boolean;
	has_host_audio?: boolean;
	has_local_player?: boolean;
	has_mpv?: boolean;
	history?: string[];
	is_playing_radio_announcement?: boolean;
	is_scanning?: boolean;
	is_synthesizing_radio?: boolean;
	library?: Track[];
	local_ip?: string;
	mpv_visible?: boolean;
	pause_after_path?: string | null;
	paused?: boolean;
	queue?: string[];
	radio_mode_enabled?: boolean;
	scan_status?: ScanStatus;
	server_muted?: boolean;
	server_url?: string;
	time_pos?: number;
	top_played?: Track[];
	url_metadata?: Record<string, Track>;
	volume?: number;
	weather_location?: string;
	default_sort?: 'time' | 'artist' | 'mood' | 'shuffle';
	music_dir?: string;
	music_dir_configured?: boolean;
	folder_status?:
		'ok' | 'unconfigured' | 'missing' | 'permission_denied' | 'storage_unavailable' | 'unsupported_provider';
	folder_display_name?: string | null;
	folder_error?: string | null;
	audio_error?: string | null;
}

export interface ApiResponse<T = unknown> {
	status: string;
	data?: T;
	state?: PlayerState;
	[key: string]: unknown; // Permite flexibilidad para flags adicionales del servidor si hiciera falta
}

export interface CommandPayloads {
	play: { path: string };
	pause: undefined;
	stop: undefined;
	skip: undefined;
	prev: undefined;
	toggle_queue: { path: string };
	clear_queue: undefined;
	clear_round: undefined;
	restore_expired_session: undefined;
	seek: { amount: number };
	seek_absolute: { amount: number };
	set_volume: { vollevel: number };
	set_mute: { state: boolean };
	toggle_favorite: { path: string };
	add_url: { path: string };
	jump: { type: 'queue' | 'history'; index: number };
	remove_queue_item: { index: number };
	move_queue_item: { index: number; new_index: number };
	remove_history_item: { index: number };
	toggle_dj_carpincho: { state: boolean };
	toggle_dj_safe_mode: { state: boolean };
	set_dj_mode: { mode: DjMode; paths?: string[] };
	sync_dj_library: { paths: string[] };
	toggle_radio_mode: { state?: boolean };
	set_weather_location: { location: string };
	fullscreen: undefined;
	pause_after: { path: string };
	move_history_item: { index: number; new_index: number };
	insert_queue_item: { path: string; index: number };
	move_current_to_queue: { index: number };
	move_current_to_history: { history_index?: number };
	move_queue_to_history: { index: number; history_index?: number };
	play_from_queue: { index: number };
	move_in_playlist: { index: number; new_index: number };
	set_default_sort: { sort: 'time' | 'artist' | 'mood' | 'shuffle' };
}

export interface RewindTrackItem {
	path: string;
	title: string;
	artist: string;
	album: string;
	duration: string;
	play_count: number;
	available: boolean;
	is_favorite: boolean;
}

export interface RewindArtistItem {
	artist: string;
	play_count: number;
	track_count: number;
	top_track_title: string;
	cover_path: string;
}

export interface RewindPeakMonth {
	month: number;
	plays: number;
}

export interface RewindData {
	year: number;
	since_iso: string;
	total_plays: number;
	total_minutes: number;
	unique_tracks: number;
	unique_artists: number;
	peak_month: RewindPeakMonth | null;
	favorites_in_top_count: number;
	top_tracks: RewindTrackItem[];
	top_artists: RewindArtistItem[];
}

export type CommandName = keyof CommandPayloads;
