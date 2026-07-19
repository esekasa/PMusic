import asyncio
import os
import re
import shutil
from pathlib import Path
from typing import Callable

import yt_dlp

from app.core.config import settings

ProgressCallback = Callable[[float, str], None]


class DownloadError(RuntimeError):
    pass


class MusicDownloader:
    SEARCH_RESULTS = 1

    @staticmethod
    def ffmpeg_path() -> str | None:
        found = shutil.which('ffmpeg')
        if found:
            return found
        local_app_data = Path(os.environ.get('LOCALAPPDATA', ''))
        candidates = [
            local_app_data / 'Microsoft' / 'WinGet' / 'Links' / 'ffmpeg.exe',
            Path('C:/ffmpeg/bin/ffmpeg.exe'),
            Path('C:/Program Files/ffmpeg/bin/ffmpeg.exe'),
        ]
        direct_match = next((path for path in candidates if path.is_file()), None)
        if direct_match:
            return str(direct_match)
        winget_packages = local_app_data / 'Microsoft' / 'WinGet' / 'Packages'
        if winget_packages.is_dir():
            match = next(winget_packages.glob('Gyan.FFmpeg_*/*/bin/ffmpeg.exe'), None)
            if match and match.is_file():
                return str(match)
        return None

    async def download(self, query: str, batch_dir: Path, on_progress: ProgressCallback) -> tuple[str, str]:
        batch_dir.mkdir(parents=True, exist_ok=True)
        if not self.ffmpeg_path():
            raise DownloadError('FFmpeg tidak ditemukan. Restart aplikasi setelah instalasi FFmpeg.')
        
        is_url = query.lower().startswith(('http://', 'https://'))
        from app.services.events import log_activity

        if is_url:
            tactics = [
                {"type": "yt-dlp", "target": query, "label": "Direct URL", "extractor_args": None},
                {"type": "yt-dlp", "target": query, "label": "Direct URL (Android Client)", "extractor_args": {"youtube": {"client": ["android"]}}},
                {"type": "yt-dlp", "target": query, "label": "Direct URL (iOS Client)", "extractor_args": {"youtube": {"client": ["ios"]}}},
                {"type": "cobalt", "target": query, "label": "Alternative Downloader Server (Cobalt)", "extractor_args": None},
            ]
        else:
            tactics = [
                {"type": "yt-dlp", "target": f"ytsearch1:{query} audio", "label": "YouTube Music Search", "extractor_args": None},
                {"type": "yt-dlp", "target": f"ytsearch1:{query}", "label": "YouTube Search", "extractor_args": None},
                {"type": "yt-dlp", "target": f"ytsearch1:{query} official", "label": "YouTube Search (Official)", "extractor_args": {"youtube": {"client": ["android"]}}},
                {"type": "yt-dlp", "target": f"scsearch1:{query}", "label": "SoundCloud Search", "extractor_args": None},
                {"type": "cobalt", "target": query, "label": "Alternative Downloader Server (Cobalt)", "extractor_args": None},
            ]

        last_error = None
        for i, tactic in enumerate(tactics):
            try:
                if i > 0:
                    log_activity('warning', 'download', f'Mengalihkan taktik unduhan ke: {tactic["label"]}', f'Query: {query}')
                
                if tactic["type"] == "yt-dlp":
                    output = await asyncio.to_thread(self._download_sync, tactic["target"], batch_dir, on_progress, tactic["extractor_args"])
                elif tactic["type"] == "cobalt":
                    video_url = tactic["target"]
                    if not is_url:
                        video_url = await asyncio.to_thread(self._extract_youtube_url, tactic["target"])
                    output = await asyncio.to_thread(self._download_via_cobalt, video_url, batch_dir, on_progress)
                
                return tactic["label"], output
            except Exception as exc:
                last_error = exc
                cleaned_msg = self._clean_error(exc)
                log_activity('error', 'download', f'Taktik {tactic["label"]} gagal', cleaned_msg)
                continue
                
        raise DownloadError(self._clean_error(last_error)) if last_error else DownloadError('Semua taktik unduhan gagal.')

    def _download_sync(self, target: str, batch_dir: Path, on_progress: ProgressCallback, extractor_args: dict | None = None) -> str:
        def hook(data: dict) -> None:
            if data.get('status') == 'downloading':
                total = data.get('total_bytes') or data.get('total_bytes_estimate')
                downloaded = data.get('downloaded_bytes', 0)
                if total:
                    on_progress(min(98.0, downloaded * 98 / total), data.get('_speed_str', '').strip())
            elif data.get('status') == 'finished':
                on_progress(99.0, 'Mengonversi audio')

        ffmpeg = Path(self.ffmpeg_path() or '')
        options = {
            'format': 'bestaudio/best',
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'outtmpl': str(batch_dir / '%(title).180B [%(id)s].%(ext)s'),
            'windowsfilenames': True,
            'progress_hooks': [hook],
            'ffmpeg_location': str(ffmpeg.parent),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': settings.audio_format,
                'preferredquality': settings.audio_quality,
            }],
            'retries': 5,
            'fragment_retries': 5,
            'extractor_retries': 3,
            'socket_timeout': 30,
            'skip_unavailable_fragments': True,
        }
        if extractor_args:
            options['extractor_args'] = extractor_args
            
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(target, download=True)
            if info and 'entries' in info:
                info = next((entry for entry in info['entries'] if entry), None)
            if not info:
                raise DownloadError('Tidak ditemukan hasil audio yang dapat diunduh')
            raw = Path(ydl.prepare_filename(info))
            result = raw.with_suffix('.' + settings.audio_format)
            if not result.is_file() or result.stat().st_size == 0:
                raise DownloadError('Konversi selesai tetapi berkas audio tidak ditemukan')
            return str(result.resolve())

    def _extract_youtube_url(self, query: str) -> str:
        options = {
            'format': 'bestaudio/best',
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
        }
        target = f"ytsearch1:{query}"
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(target, download=False)
            if info and 'entries' in info:
                entry = next((e for e in info['entries'] if e), None)
                if entry and 'webpage_url' in entry:
                    return entry['webpage_url']
            if info and 'webpage_url' in info:
                return info['webpage_url']
        raise DownloadError("Gagal mengekstrak URL YouTube untuk taktik alternatif")

    def _download_via_cobalt(self, video_url: str, batch_dir: Path, on_progress: ProgressCallback) -> str:
        import httpx
        import uuid
        
        api_endpoints = [
            "https://api.cobalt.tools/api/json",
            "https://co.wuk.sh/api/json",
            "https://cobalt.shabak.net/api/json"
        ]
        
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }
        
        payload = {
            "url": video_url,
            "isAudioOnly": True,
            "aFormat": settings.audio_format,
            "audioBitrate": settings.audio_quality
        }
        
        last_api_error = None
        for api_url in api_endpoints:
            try:
                on_progress(90.0, f"Menghubungi server {Path(api_url).host}...")
                with httpx.Client(timeout=45.0) as client:
                    r = client.post(api_url, json=payload, headers=headers)
                    if r.status_code != 200:
                        raise DownloadError(f"Server merespon dengan status {r.status_code}")
                    
                    data = r.json()
                    if data.get("status") == "error":
                        raise DownloadError(data.get("error"))
                        
                    download_url = data.get("url")
                    if not download_url:
                        raise DownloadError("Server tidak mengembalikan link unduhan")
                        
                    on_progress(94.0, "Mengunduh file audio dari server...")
                    
                    with client.stream("GET", download_url) as response:
                        if response.status_code != 200:
                            raise DownloadError(f"Gagal download file stream, status: {response.status_code}")
                        
                        cd_header = response.headers.get("Content-Disposition")
                        clean_name = None
                        if cd_header:
                            match = re.search(r'filename="?([^"]+)"?', cd_header)
                            if match:
                                clean_name = match.group(1)
                                
                        if not clean_name:
                            clean_name = f"music_{uuid.uuid4().hex[:6]}.{settings.audio_format}"
                        else:
                            p = Path(clean_name)
                            if p.suffix.lower() != f".{settings.audio_format}":
                                clean_name = p.with_suffix(f".{settings.audio_format}").name
                                
                        clean_name = re.sub(r'[\\/*?:"<>|]', "", clean_name)
                        if len(clean_name) > 180:
                            ext = Path(clean_name).suffix
                            clean_name = clean_name[:170] + ext
                            
                        target_file = batch_dir / clean_name
                        with open(target_file, "wb") as f:
                            for chunk in response.iter_bytes(chunk_size=16384):
                                f.write(chunk)
                                
                        if not target_file.is_file() or target_file.stat().st_size == 0:
                            raise DownloadError("File hasil unduhan kosong")
                            
                        return str(target_file.resolve())
            except Exception as e:
                last_api_error = e
                from app.services.events import log_activity
                log_activity('warning', 'download', f"Gagal menghubungi server {Path(api_url).host}", str(e))
                continue
                
        raise DownloadError(f"Semua server alternatif gagal: {last_api_error}")

    @staticmethod
    def _clean_error(exc: Exception) -> str:
        message = re.sub(r'\x1b\[[0-9;]*m', '', str(exc)).replace('ERROR:', '').strip()
        return (message[:900] or exc.__class__.__name__)


downloader = MusicDownloader()
