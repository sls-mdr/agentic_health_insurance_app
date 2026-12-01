import asyncio

from outbox_worker.settings import OutboxSettings
from outbox_worker.worker import run

asyncio.run(run(OutboxSettings()))
