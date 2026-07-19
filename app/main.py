import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from fastapi import FastAPI, WebSocket, Query, BackgroundTasks, HTTPException, File, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.services.events import broker, LOG_CHANNEL, log_activity, new_id
from app.services.downloader import downloader

app = FastAPI(title=settings.app_name)
app.mount('/static', StaticFiles(directory=settings.static_path), name='static')

@app.get('/')
def home(): 
    return FileResponse(settings.static_path / 'index.html')

@app.get('/favicon.ico', include_in_schema=False)
def favicon():
    return Response(status_code=204)

@app.get('/api/logs')
def activity_logs():
    return []

@app.post('/api/logs/clear')
def clear_logs():
    return {'ok': True}

@app.post('/api/parse-excel')
async def parse_excel_route(file: UploadFile = File(...)):
    from app.services.excel import parse_excel
    try:
        queries = parse_excel(await file.read(), file.filename or '')
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"queries": queries}

@app.get('/api/download')
async def download_track(query: str, item_id: str):
    async def sse_generator():
        file_id = new_id()
        temp_dir = Path(tempfile.gettempdir()) / "pmusic"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        loop = asyncio.get_running_loop()
        event_queue = asyncio.Queue()
        
        def on_progress(progress_val, detail_text):
            loop.call_soon_threadsafe(
                event_queue.put_nowait,
                {"type": "progress", "progress": progress_val, "detail": detail_text}
            )
            
        async def run_download():
            try:
                # Log dimulainya unduhan
                log_activity('info', 'download', f'Mulai mengunduh: {query}', item_id=item_id)
                
                source, file_path = await downloader.download(query, temp_dir, on_progress)
                
                # Setelah sukses, pindahkan file ke nama file_id.mp3
                final_path = temp_dir / f"{file_id}.mp3"
                shutil.move(file_path, final_path)
                
                filename = Path(file_path).name
                
                log_activity('success', 'download', f'Unduhan selesai: {query}', filename, item_id=item_id)
                
                loop.call_soon_threadsafe(
                    event_queue.put_nowait,
                    {
                        "type": "success",
                        "file_id": file_id,
                        "source": source,
                        "filename": filename
                    }
                )
            except Exception as e:
                error_msg = str(e)
                log_activity('error', 'download', f'Unduhan gagal: {query}', error_msg, item_id=item_id)
                loop.call_soon_threadsafe(
                    event_queue.put_nowait,
                    {"type": "error", "error": error_msg}
                )
        
        # Jalankan task unduhan di background
        download_task = asyncio.create_task(run_download())
        
        try:
            while True:
                event = await event_queue.get()
                yield f"data: {json.dumps(event)}\n\n"
                if event["type"] in ("success", "error"):
                    break
        except asyncio.CancelledError:
            download_task.cancel()
            raise
            
    return StreamingResponse(sse_generator(), media_type="text/event-stream")

@app.get('/api/files/{file_id}/download')
def download_file(file_id: str, filename: str, background_tasks: BackgroundTasks):
    temp_dir = Path(tempfile.gettempdir()) / "pmusic"
    file_path = temp_dir / f"{file_id}.mp3"
    
    if not file_path.is_file():
        raise HTTPException(404, "File tidak ditemukan atau telah kadaluarsa")
        
    async def cleanup_after_delay():
        await asyncio.sleep(120)
        try:
            if file_path.is_file():
                file_path.unlink()
        except:
            pass
            
    background_tasks.add_task(cleanup_after_delay)
    return FileResponse(file_path, filename=filename, media_type="audio/mpeg")

@app.websocket('/ws/logs')
async def log_updates(ws: WebSocket):
    await ws.accept()
    queue = broker.subscribe(LOG_CHANNEL)
    try:
        broker.bind_current_loop()
        while True:
            await ws.send_json(await queue.get())
    except asyncio.CancelledError:
        # Uvicorn membatalkan koneksi aktif saat server dihentikan.
        pass
    except Exception:
        pass
    finally:
        broker.unsubscribe(LOG_CHANNEL, queue)
