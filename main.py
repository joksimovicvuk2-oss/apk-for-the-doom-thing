import os
import re
import glob
import time
import random
import threading
import yt_dlp

from kivy.app import App
from kivy.clock import Clock, mainthread
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.progressbar import ProgressBar

Window.clearcolor = (0.04, 0.04, 0.04, 1)


def _extract_id3_album(filepath)
    try
        with open(filepath, rb) as f
            header = f.read(10)
        if len(header)  10 or header[3] != bID3
            return None
        size = (
            ((header[6] & 0x7F)  21)
             ((header[7] & 0x7F)  14)
             ((header[8] & 0x7F)  7)
             (header[9] & 0x7F)
        )
        with open(filepath, rb) as f
            f.seek(10)
            tag_data = f.read(min(size, 262144))
        idx = tag_data.find(bTALB)
        while idx != -1 and idx + 10  len(tag_data)
            frame_size = int.from_bytes(tag_data[idx + 4  idx + 8], big)
            if 1  frame_size  4096 and idx + 11 + frame_size = len(tag_data)
                enc = tag_data[idx + 10]
                raw = tag_data[idx + 11  idx + 10 + frame_size]
                val = (
                    raw.decode(utf-16, errors=ignore).strip(x00).strip()
                    if enc in (1, 2)
                    else raw.decode(latin-1, errors=ignore).strip(x00).strip()
                )
                if val
                    return val
            idx = tag_data.find(bTALB, idx + 4)
    except Exception
        pass
    return None


def detect_album(filepath)
    id3_album = _extract_id3_album(filepath)
    if id3_album
        return id3_album
    name = os.path.splitext(os.path.basename(filepath))[0]
    if _ in name and name.rsplit(_, 1)[-1].isdigit()
        name = name.rsplit(_, 1)[0]
    if [ in name and ] in name
        inside = name.split([, 1)[1].split(], 1)[0].strip()
        if inside and len(inside) = 45
            return inside
    if  -  in name
        parts = [p.strip() for p in name.split( - ) if p.strip()]
        if len(parts) = 3
            return parts[1][45]
    return Singles & Misc


def _fmt_bytes(num_bytes)
    if not num_bytes or num_bytes = 0
        return 
    units = [B, KB, MB, GB]
    val = float(num_bytes)
    for u in units
        if val  1024.0 or u == units[-1]
            return f{val.1f} {u}
        val = 1024.0
    return f{val.1f} B


def _fmt_time(secs)
    if secs is None or secs  0
        return ----
    secs = int(secs)
    m, s = divmod(secs, 60)
    h, m = divmod(m, 60)
    return f{h}{m02d}{s02d} if h  0 else f{m02d}{s02d}


class AndroidAudioPlayer
    def __init__(self)
        self.sound = None
        self.playing = False
        self.current_path = None

    def stop(self)
        self.playing = False
        if self.sound
            try
                self.sound.unbind(on_stop=self._on_sound_stop)
                self.sound.stop()
                self.sound.unload()
            except Exception
                pass
            self.sound = None

    def _on_sound_stop(self, args)
        self.playing = False

    def play(self, filepath, on_complete=None)
        self.stop()
        snd = SoundLoader.load(filepath)
        if not snd
            raise RuntimeError(fCould not load audio file {os.path.basename(filepath)})
        self.sound = snd
        self.current_path = filepath
        self.playing = True

        def _handle_stop(args)
            was_playing = self.playing
            self.playing = False
            if was_playing and on_complete
                Clock.schedule_once(lambda dt on_complete(), 0.05)

        snd.bind(on_stop=_handle_stop)
        snd.play()


class DoomAudioApp(App)
    def build(self)
        self.title = Doom & Audio Player
        self.download_folder = os.path.join(self.user_data_dir, audio_library)
        os.makedirs(self.download_folder, exist_ok=True)

        self.player = AndroidAudioPlayer()
        self.last_file = None
        self.all_songs = []
        self.song_albums = {}
        self.visible_paths = []
        self.selected_paths = set()
        self.playlist_queue = []
        self.playlist_index = -1
        self.loop_song = False
        self.loop_playlist = False
        self.group_by_album = True

        root = BoxLayout(orientation=vertical, padding=dp(12), spacing=dp(8))

        # Header
        header = Label(
            text=Doom & Audio Downloader,
            font_size=20sp,
            bold=True,
            color=(0.94, 0.27, 0.27, 1),
            size_hint_y=None,
            height=dp(36),
        )
        root.add_widget(header)

        # Tab Buttons
        tab_bar = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        self.dl_tab_btn = Button(
            text=Download & Play,
            bold=True,
            background_normal=,
            background_color=(0.86, 0.15, 0.15, 1),
        )
        self.dl_tab_btn.bind(on_release=lambda _ self.show_tab(dl))

        self.lib_tab_btn = Button(
            text=Library,
            bold=True,
            background_normal=,
            background_color=(0.15, 0.15, 0.15, 1),
        )
        self.lib_tab_btn.bind(on_release=lambda _ self.show_tab(lib))

        tab_bar.add_widget(self.dl_tab_btn)
        tab_bar.add_widget(self.lib_tab_btn)
        root.add_widget(tab_bar)

        # Content area
        self.content_area = BoxLayout(orientation=vertical)
        root.add_widget(self.content_area)

        self.dl_view = self._build_download_view()
        self.lib_view = self._build_library_view()

        self.refresh_library()
        self.show_tab(dl)
        return root

    def show_tab(self, tab_name)
        self.content_area.clear_widgets()
        if tab_name == dl
            self.content_area.add_widget(self.dl_view)
            self.dl_tab_btn.background_color = (0.86, 0.15, 0.15, 1)
            self.lib_tab_btn.background_color = (0.15, 0.15, 0.15, 1)
        else
            self.refresh_library()
            self.content_area.add_widget(self.lib_view)
            self.lib_tab_btn.background_color = (0.86, 0.15, 0.15, 1)
            self.dl_tab_btn.background_color = (0.15, 0.15, 0.15, 1)

    def _build_download_view(self)
        box = BoxLayout(orientation=vertical, spacing=dp(10), padding=(0, dp(6)))

        # Search row
        search_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        self.query_input = TextInput(
            text=Doom E1M1,
            hint_text=Song name or YouTube URL...,
            multiline=False,
            font_size=15sp,
            background_color=(0.12, 0.12, 0.12, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
        )
        self.query_input.bind(on_text_validate=lambda _ self.start_download())

        self.dl_btn = Button(
            text=Download,
            bold=True,
            size_hint_x=0.36,
            background_normal=,
            background_color=(0.86, 0.15, 0.15, 1),
        )
        self.dl_btn.bind(on_release=lambda _ self.start_download())

        search_row.add_widget(self.query_input)
        search_row.add_widget(self.dl_btn)
        box.add_widget(search_row)

        # Progress section
        prog_row = BoxLayout(size_hint_y=None, height=dp(24))
        self.stage_lbl = Label(
            text=Idle,
            bold=True,
            color=(0.92, 0.7, 0.03, 1),
            halign=left,
            valign=middle,
        )
        self.stage_lbl.bind(size=self.stage_lbl.setter(text_size))

        self.pct_lbl = Label(
            text=0.0%,
            bold=True,
            color=(0.22, 0.74, 0.97, 1),
            halign=right,
            valign=middle,
            size_hint_x=0.3,
        )
        self.pct_lbl.bind(size=self.pct_lbl.setter(text_size))

        prog_row.add_widget(self.stage_lbl)
        prog_row.add_widget(self.pct_lbl)
        box.add_widget(prog_row)

        self.progress_bar = ProgressBar(max=100, value=0, size_hint_y=None, height=dp(16))
        box.add_widget(self.progress_bar)

        self.detail_lbl = Label(
            text=Waiting for a download...,
            font_size=12sp,
            color=(0.65, 0.68, 0.72, 1),
            halign=left,
            valign=middle,
            size_hint_y=None,
            height=dp(24),
        )
        self.detail_lbl.bind(size=self.detail_lbl.setter(text_size))
        box.add_widget(self.detail_lbl)

        # Status box
        self.status_lbl = Label(
            text=Ready. Search for a track or open Library to browse downloaded audio.,
            font_size=14sp,
            color=(0.85, 0.85, 0.85, 1),
            halign=left,
            valign=top,
        )
        self.status_lbl.bind(size=self.status_lbl.setter(text_size))
        box.add_widget(self.status_lbl)

        # Playback controls (2 rows for mobile width)
        ctrl_row1 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        replay_btn = Button(
            text=Replay Last,
            bold=True,
            background_normal=,
            background_color=(0.11, 0.31, 0.85, 1),
        )
        replay_btn.bind(on_release=lambda _ self.replay_audio())

        shuffle_btn = Button(
            text=Shuffle Play,
            bold=True,
            background_normal=,
            background_color=(0.49, 0.23, 0.93, 1),
        )
        shuffle_btn.bind(on_release=lambda _ self.shuffle_play())

        stop_btn = Button(
            text=Stop,
            bold=True,
            background_normal=,
            background_color=(0.73, 0.11, 0.11, 1),
        )
        stop_btn.bind(on_release=lambda _ self.stop_audio())

        ctrl_row1.add_widget(replay_btn)
        ctrl_row1.add_widget(shuffle_btn)
        ctrl_row1.add_widget(stop_btn)
        box.add_widget(ctrl_row1)

        ctrl_row2 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.loop_song_btn = Button(
            text=Loop Song OFF,
            bold=True,
            background_normal=,
            background_color=(0.16, 0.16, 0.18, 1),
        )
        self.loop_song_btn.bind(on_release=lambda _ self.toggle_loop_song())

        self.loop_pl_btn = Button(
            text=Loop Playlist OFF,
            bold=True,
            background_normal=,
            background_color=(0.16, 0.16, 0.18, 1),
        )
        self.loop_pl_btn.bind(on_release=lambda _ self.toggle_loop_playlist())

        ctrl_row2.add_widget(self.loop_song_btn)
        ctrl_row2.add_widget(self.loop_pl_btn)
        box.add_widget(ctrl_row2)

        return box

    def _build_library_view(self)
        box = BoxLayout(orientation=vertical, spacing=dp(8), padding=(0, dp(4)))

        # Filter row
        filter_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.search_input = TextInput(
            hint_text=Filter songs...,
            multiline=False,
            font_size=14sp,
            background_color=(0.12, 0.12, 0.12, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
        )
        self.search_input.bind(text=lambda _ self.filter_library())

        self.album_spinner = Spinner(
            text=All Albums,
            values=[All Albums],
            size_hint_x=0.45,
            background_normal=,
            background_color=(0.18, 0.18, 0.2, 1),
        )
        self.album_spinner.bind(text=lambda _ self.filter_library())

        filter_row.add_widget(self.search_input)
        filter_row.add_widget(self.album_spinner)
        box.add_widget(filter_row)

        # Secondary filter toolbar
        tool_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        self.group_btn = Button(
            text=Grouped ON,
            bold=True,
            font_size=13sp,
            background_normal=,
            background_color=(0.26, 0.22, 0.79, 1),
        )
        self.group_btn.bind(on_release=lambda _ self.toggle_group_mode())

        clear_btn = Button(
            text=Clear,
            bold=True,
            font_size=13sp,
            background_normal=,
            background_color=(0.2, 0.25, 0.33, 1),
        )
        clear_btn.bind(on_release=lambda _ self.clear_filters())

        refresh_btn = Button(
            text=Refresh,
            bold=True,
            font_size=13sp,
            background_normal=,
            background_color=(0.06, 0.46, 0.43, 1),
        )
        refresh_btn.bind(on_release=lambda _ self.refresh_library())

        tool_row.add_widget(self.group_btn)
        tool_row.add_widget(clear_btn)
        tool_row.add_widget(refresh_btn)
        box.add_widget(tool_row)

        # Scrollable track list
        scroll = ScrollView()
        self.song_list_layout = BoxLayout(
            orientation=vertical, size_hint_y=None, spacing=dp(4)
        )
        self.song_list_layout.bind(minimum_height=self.song_list_layout.setter(height))
        scroll.add_widget(self.song_list_layout)
        box.add_widget(scroll)

        self.lib_count_lbl = Label(
            text=0 tracks,
            font_size=12sp,
            color=(0.65, 0.68, 0.72, 1),
            size_hint_y=None,
            height=dp(22),
        )
        box.add_widget(self.lib_count_lbl)

        # Library action buttons
        act_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        play_sel_btn = Button(
            text=Play Selected,
            bold=True,
            background_normal=,
            background_color=(0.09, 0.64, 0.29, 1),
        )
        play_sel_btn.bind(on_release=lambda _ self.play_selected_song())

        shuf_lib_btn = Button(
            text=Shuffle,
            bold=True,
            background_normal=,
            background_color=(0.49, 0.23, 0.93, 1),
        )
        shuf_lib_btn.bind(on_release=lambda _ self.shuffle_play())

        del_sel_btn = Button(
            text=Delete,
            bold=True,
            background_normal=,
            background_color=(0.6, 0.11, 0.11, 1),
        )
        del_sel_btn.bind(on_release=lambda _ self.delete_selected_song())

        act_row.add_widget(play_sel_btn)
        act_row.add_widget(shuf_lib_btn)
        act_row.add_widget(del_sel_btn)
        box.add_widget(act_row)

        return box

    @mainthread
    def _set_progress_ui(self, pct, stage, detail, color=(0.92, 0.7, 0.03, 1))
        clamped = max(0.0, min(100.0, float(pct)))
        self.progress_bar.value = clamped
        self.pct_lbl.text = f{clamped.1f}%
        self.stage_lbl.text = stage
        self.stage_lbl.color = color
        self.detail_lbl.text = detail

    def _show_popup(self, title, message)
        content = BoxLayout(orientation=vertical, padding=dp(12), spacing=dp(10))
        lbl = Label(text=message, halign=center, valign=middle)
        lbl.bind(size=lbl.setter(text_size))
        btn = Button(
            text=OK,
            size_hint_y=None,
            height=dp(40),
            background_normal=,
            background_color=(0.86, 0.15, 0.15, 1),
        )
        content.add_widget(lbl)
        content.add_widget(btn)
        popup = Popup(title=title, content=content, size_hint=(0.85, 0.4))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def clear_filters(self)
        self.search_input.text = 
        self.album_spinner.text = All Albums
        self.filter_library()

    def toggle_group_mode(self)
        self.group_by_album = not self.group_by_album
        self.group_btn.text = Grouped ON if self.group_by_album else Grouped OFF
        self.group_btn.background_color = (
            (0.26, 0.22, 0.79, 1) if self.group_by_album else (0.16, 0.16, 0.18, 1)
        )
        self.filter_library()

    def _sync_loop_buttons(self)
        self.loop_song_btn.text = (
            Loop Song ON if self.loop_song else Loop Song OFF
        )
        self.loop_song_btn.background_color = (
            (0.02, 0.59, 0.41, 1) if self.loop_song else (0.16, 0.16, 0.18, 1)
        )
        self.loop_pl_btn.text = (
            Loop Playlist ON if self.loop_playlist else Loop Playlist OFF
        )
        self.loop_pl_btn.background_color = (
            (0.85, 0.47, 0.02, 1) if self.loop_playlist else (0.16, 0.16, 0.18, 1)
        )

    def toggle_loop_song(self)
        self.loop_song = not self.loop_song
        if self.loop_song
            self.loop_playlist = False
        self._sync_loop_buttons()

    def toggle_loop_playlist(self)
        self.loop_playlist = not self.loop_playlist
        if self.loop_playlist
            self.loop_song = False
            sel = [p for p in self.visible_paths if p in self.selected_paths]
            self.playlist_queue = (
                sel
                if len(sel)  1
                else (list(self.visible_paths) if self.visible_paths else list(self.all_songs))
            )
            if self.playlist_queue
                self.playlist_index = (
                    self.playlist_queue.index(self.last_file)
                    if self.last_file in self.playlist_queue
                    else -1
                )
                if not self.player.playing
                    self._play_next_in_playlist()
        self._sync_loop_buttons()

    def _on_track_finished(self)
        if self.loop_song and self.last_file and os.path.exists(self.last_file)
            self._play_path(
                self.last_file,
                fLooping Songn{os.path.basename(self.last_file)},
                (0.06, 0.73, 0.51, 1),
            )
        elif self.loop_playlist
            self._play_next_in_playlist()

    def _play_next_in_playlist(self)
        if not self.playlist_queue
            self.playlist_queue = (
                list(self.visible_paths) if self.visible_paths else list(self.all_songs)
            )
        if not self.playlist_queue
            return
        self.playlist_index = (self.playlist_index + 1) % len(self.playlist_queue)
        nxt = self.playlist_queue[self.playlist_index]
        if os.path.exists(nxt)
            self._play_path(
                nxt,
                fPlaylist ({self.playlist_index + 1}{len(self.playlist_queue)})n{os.path.basename(nxt)},
                (0.96, 0.62, 0.04, 1),
            )

    def _play_path(self, path, status_text, color=(0.13, 0.77, 0.37, 1))
        self.last_file = path
        self.player.play(path, on_complete=self._on_track_finished)
        self.status_lbl.text = status_text
        self.status_lbl.color = color

    def refresh_library(self)
        exts = (.m4a, .mp3, .webm, .ogg, .wav)
        files = []
        for ext in exts
            files.extend(glob.glob(os.path.join(self.download_folder, ext)))
        files.sort(key=os.path.getmtime, reverse=True)
        self.all_songs = files
        self.selected_paths.intersection_update(files)
        self.song_albums = {f detect_album(f) for f in files}
        albums_sorted = sorted(set(self.song_albums.values()), key=lambda s s.lower())
        combo_values = [All Albums] + albums_sorted
        self.album_spinner.values = combo_values
        if self.album_spinner.text not in combo_values
            self.album_spinner.text = All Albums
        self.filter_library()

    def filter_library(self)
        query = self.search_input.text.strip().lower()
        chosen_album = self.album_spinner.text
        self.song_list_layout.clear_widgets()
        self.visible_paths = []

        matched = [
            f
            for f in self.all_songs
            if (chosen_album == All Albums or self.song_albums.get(f, Singles & Misc) == chosen_album)
            and (
                not query
                or query in os.path.basename(f).lower()
                or query in self.song_albums.get(f, Singles & Misc).lower()
            )
        ]

        ordered = []
        if self.group_by_album and chosen_album == All Albums
            by_alb, order = {}, []
            for f in matched
                alb = self.song_albums.get(f, Singles & Misc)
                if alb not in by_alb
                    by_alb[alb] = []
                    order.append(alb)
                by_alb[alb].append(f)
            order.sort(key=lambda s (s == Singles & Misc, s.lower()))
            for alb in order
                ordered.extend(by_alb[alb])
        else
            ordered = matched

        for f in ordered
            alb = self.song_albums.get(f, Singles & Misc)
            self.visible_paths.append(f)
            is_sel = f in self.selected_paths
            row_btn = Button(
                text=f[{alb}]  {os.path.basename(f)},
                size_hint_y=None,
                height=dp(44),
                font_size=13sp,
                halign=left,
                valign=middle,
                padding=(dp(10), 0),
                background_normal=,
                background_color=(0.86, 0.15, 0.15, 1) if is_sel else (0.11, 0.11, 0.11, 1),
            )
            row_btn.bind(size=row_btn.setter(text_size))
            row_btn.bind(on_release=lambda btn, p=f self._toggle_select_song(p, btn))
            self.song_list_layout.add_widget(row_btn)

        total, shown = len(self.all_songs), len(self.visible_paths)
        if query or chosen_album != All Albums
            self.lib_count_lbl.text = fShowing {shown} of {total} tracks ({chosen_album})
        else
            self.lib_count_lbl.text = (
                f{total} tracks across {len(set(self.song_albums.values()))} albumsgroups
            )

    def _toggle_select_song(self, path, btn)
        if path in self.selected_paths
            self.selected_paths.remove(path)
            btn.background_color = (0.11, 0.11, 0.11, 1)
        else
            self.selected_paths.add(path)
            btn.background_color = (0.86, 0.15, 0.15, 1)

    def play_selected_song(self)
        sel = [p for p in self.visible_paths if p in self.selected_paths]
        if not sel
            self._show_popup(Library, Tap one or more tracks in the list first.)
            return
        first_path = sel[0]
        if not os.path.exists(first_path)
            self._show_popup(Error, File no longer exists on disk.)
            self.refresh_library()
            return
        try
            if len(sel)  1
                self.playlist_queue = [p for p in sel if os.path.exists(p)]
                self.playlist_index = 0
                self.loop_playlist = True
                self._sync_loop_buttons()
                msg = fPlaying {len(sel)} selected tracksn{os.path.basename(first_path)}
            else
                self.playlist_queue = (
                    list(self.visible_paths) if self.visible_paths else list(self.all_songs)
                )
                self.playlist_index = (
                    self.playlist_queue.index(first_path)
                    if first_path in self.playlist_queue
                    else 0
                )
                msg = fPlayingn{os.path.basename(first_path)}
            self._play_path(first_path, msg)
            self.show_tab(dl)
        except Exception as e
            self._show_popup(Playback Error, str(e))

    def delete_selected_song(self)
        sel = [p for p in self.visible_paths if p in self.selected_paths]
        if not sel
            self._show_popup(Library, Tap one or more tracks in the list first.)
            return
        for p in sel
            if self.last_file == p
                self.player.stop()
                self.last_file = None
            if os.path.exists(p)
                try
                    os.remove(p)
                except Exception
                    pass
            if p in self.playlist_queue
                self.playlist_queue.remove(p)
        self.selected_paths.clear()
        self.refresh_library()
        self.status_lbl.text = fDeleted {len(sel)} track(s).
        self.status_lbl.color = (0.97, 0.44, 0.44, 1)

    def start_download(self)
        query = self.query_input.text.strip()
        if not query
            return
        self.dl_btn.disabled = True
        self._set_progress_ui(0.0, Downloading, Fetching audio stream info...)
        self.status_lbl.text = fDownloading '{query}'...
        self.status_lbl.color = (0.92, 0.7, 0.03, 1)

        def dl_progress_hook(d)
            status = d.get(status)
            if status == downloading
                downloaded = d.get(downloaded_bytes) or 0
                total = d.get(total_bytes) or d.get(total_bytes_estimate) or 0
                speed, eta = d.get(speed), d.get(eta)
                if total  0
                    raw_pct = (downloaded  total)  100.0
                else
                    pct_str = (
                        re.sub(rx1b[[0-9;]m, , str(d.get(_percent_str, 0%)))
                        .replace(%, )
                        .strip()
                    )
                    try
                        raw_pct = float(pct_str)
                    except Exception
                        raw_pct = 0.0
                detail = (
                    f{raw_pct.1f}% ({_fmt_bytes(downloaded)}  {_fmt_bytes(total)})  
                    f{(_fmt_bytes(speed) + 's') if speed else 's'}  
                    fETA {_fmt_time(eta) if eta is not None else '----'}
                )
                self._set_progress_ui(raw_pct, Downloading Audio, detail)
            elif status == finished
                self._set_progress_ui(
                    100.0, Finalizing, Download complete. Preparing playback..., (0.22, 0.74, 0.97, 1)
                )

        def bg_worker()
            try
                unique_id = int(time.time())
                target_url = query if query.startswith(http) else fytsearch1{query}
                ydl_opts = {
                    # Prefer native m4amp3bestaudio so Android plays it without FFmpeg
                    format bestaudio[ext=m4a]bestaudio[ext=mp3]bestaudio,
                    socket_timeout 15,
                    outtmpl os.path.join(
                        self.download_folder, f%(title)s_{unique_id}.%(ext)s
                    ),
                    progress_hooks [dl_progress_hook],
                    quiet True,
                    no_warnings True,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl
                    info = ydl.extract_info(target_url, download=True)
                    video_info = info[entries][0] if entries in info else info
                    title = video_info.get(title, Unknown)

                matches = glob.glob(
                    os.path.join(self.download_folder, f_{unique_id}.)
                )
                if not matches
                    raise RuntimeError(Download finished, but output audio file was not found.)
                downloaded_file = max(matches, key=os.path.getctime)

                @mainthread
                def finish_ok()
                    fsize = _fmt_bytes(os.path.getsize(downloaded_file))
                    self._set_progress_ui(
                        100.0,
                        Done,
                        fCompleted ({fsize}) - {os.path.basename(downloaded_file)},
                        (0.13, 0.77, 0.37, 1),
                    )
                    try
                        self._play_path(
                            downloaded_file,
                            fSuccess!nnTitle {title}nSize {fsize}nPlaying inside app!,
                            (0.23, 0.51, 0.96, 1),
                        )
                    except Exception as pe
                        self.last_file = downloaded_file
                        self.status_lbl.text = fDownloaded, but playback failed {pe}
                        self.status_lbl.color = (0.96, 0.62, 0.04, 1)
                    self.dl_btn.disabled = False
                    self.refresh_library()

                finish_ok()
            except Exception as e
                err_msg = str(e)

                @mainthread
                def finish_err()
                    self._set_progress_ui(0.0, Error, err_msg[100], (1, 0.33, 0.33, 1))
                    self.status_lbl.text = fError {err_msg}
                    self.status_lbl.color = (1, 0.33, 0.33, 1)
                    self.dl_btn.disabled = False

                finish_err()

        threading.Thread(target=bg_worker, daemon=True).start()

    def replay_audio(self)
        if self.last_file and os.path.exists(self.last_file)
            try
                self._play_path(
                    self.last_file,
                    fReplayingn{os.path.basename(self.last_file)},
                    (0.23, 0.51, 0.96, 1),
                )
            except Exception as e
                self._show_popup(Playback Error, str(e))

    def shuffle_play(self)
        pool = self.visible_paths if self.visible_paths else self.all_songs
        if not pool
            self._show_popup(Shuffle, No downloaded audio files found in your library yet!)
            return
        chosen = random.choice(pool)
        try
            self.playlist_queue = list(pool)
            random.shuffle(self.playlist_queue)
            self.playlist_index = self.playlist_queue.index(chosen)
            self._play_path(
                chosen,
                fShuffle Playingn{os.path.basename(chosen)},
                (0.66, 0.33, 0.97, 1),
            )
            self.show_tab(dl)
        except Exception as e
            self._show_popup(Playback Error, str(e))

    def stop_audio(self)
        self.loop_song = False
        self.loop_playlist = False
        self._sync_loop_buttons()
        self.player.stop()
        self.status_lbl.text = Playback stopped.
        self.status_lbl.color = (0.61, 0.64, 0.69, 1)


if __name__ == __main__
    DoomAudioApp().run()