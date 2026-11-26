import asyncio

from service_worker.settings import ServiceSettings
from service_worker.worker import run

asyncio.run(run(ServiceSettings()))
