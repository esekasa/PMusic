import asyncio
from pathlib import Path

from app.core.database import connect, now
from app.core.config import settings
from app.services.downloader import downloader
from app.services.events import broker, log_activity


class QueueManager:
    def __init__(self):
        self._queue = asyncio.Queue()
        self._workers = []
        self._scheduled = set()

    async def start(self):
        if self._workers:
            return
        self._workers = [asyncio.create_task(self._worker()) for _ in range(settings.concurrency)]
        with connect() as db:
            ids = [r['id'] for r in db.execute("SELECT id FROM items WHERE status='queued' ORDER BY created_at,position")]
        for item_id in ids:
            await self.enqueue(item_id)
        log_activity('info', 'system', f'Mesin antrean aktif dengan {len(self._workers)} worker', f'{len(ids)} item tertunda dipulihkan')

    async def stop(self):
        log_activity('info', 'system', 'Mesin antrean dihentikan')
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

    async def enqueue(self, item_id):
        if item_id not in self._scheduled:
            self._scheduled.add(item_id)
            await self._queue.put(item_id)

    async def _worker(self):
        while True:
            item_id = await self._queue.get()
            try:
                await self._process(item_id)
            finally:
                self._scheduled.discard(item_id)
                self._queue.task_done()

    async def _process(self, item_id):
        with connect() as db:
            row = db.execute('SELECT i.*,b.name batch_name,b.output_directory FROM items i JOIN batches b ON b.id=i.batch_id WHERE i.id=?', (item_id,)).fetchone()
            if not row or row['status'] != 'queued':
                return
            item = dict(row)
            db.execute("UPDATE items SET status='downloading',progress=0,error=NULL,updated_at=? WHERE id=?", (now(), item_id))
            db.execute("UPDATE batches SET status='downloading' WHERE id=?", (item['batch_id'],))
        log_activity('info', 'download', f'Mulai mengunduh: {item["query"]}', batch_id=item['batch_id'], item_id=item_id)
        self._emit(item['batch_id'])
        last = -1

        def progress(value, detail):
            nonlocal last
            rounded = int(value)
            if rounded == last:
                return
            last = rounded
            with connect() as db:
                db.execute('UPDATE items SET progress=?,updated_at=? WHERE id=?', (value, now(), item_id))
            broker.publish(item['batch_id'], {'type': 'progress', 'item_id': item_id, 'progress': value, 'detail': detail})
            if rounded in (25, 50, 75, 99):
                log_activity('info', 'download', f'Progres {rounded}%: {item["query"]}', detail or None, item['batch_id'], item_id)

        try:
            folder = settings.downloads_path / self._safe_name(item['batch_name'])
            if item.get('output_directory'):
                folder = Path(item['output_directory']) / self._safe_name(item['batch_name'])
            source, path = await downloader.download(item['query'], folder, progress)
            with connect() as db:
                db.execute("UPDATE items SET status='completed',progress=100,source=?,output_path=?,updated_at=? WHERE id=?", (source, path, now(), item_id))
            log_activity('success', 'download', f'Unduhan selesai: {item["query"]}', path, item['batch_id'], item_id)
        except Exception as exc:
            error = str(exc)[:1200]
            with connect() as db:
                db.execute("UPDATE items SET status='failed',error=?,updated_at=? WHERE id=?", (error, now(), item_id))
            log_activity('error', 'download', f'Unduhan gagal: {item["query"]}', error, item['batch_id'], item_id)
        self._finish(item['batch_id'])
        self._emit(item['batch_id'])

    def _finish(self, batch_id):
        updated = False
        with connect() as db:
            active = db.execute("SELECT COUNT(*) n FROM items WHERE batch_id=? AND status IN ('queued','downloading')", (batch_id,)).fetchone()['n']
            if not active:
                current_status = db.execute("SELECT status FROM batches WHERE id=?", (batch_id,)).fetchone()
                if current_status and current_status['status'] != 'completed':
                    db.execute("UPDATE batches SET status='completed',completed_at=? WHERE id=?", (now(), batch_id))
                    updated = True
        if updated:
            log_activity('success', 'batch', 'Seluruh proses batch telah selesai', batch_id=batch_id)

    def _emit(self, batch_id):
        broker.publish(batch_id, {'type': 'snapshot_required'})

    @staticmethod
    def _safe_name(value):
        return ''.join(c if c not in '<>:"/\\|?*' else '_' for c in value).strip('. ')[:80] or 'Music'


queue_manager = QueueManager()
