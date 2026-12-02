import os

from celery import Celery

celery = Celery(
    "codeguard",
    broker=os.getenv("REDIS_URL", "redis://redis:6379/0"),
    include=["app.jobs"],
)
celery.conf.update(
    accept_content=["json"],
    task_serializer="json",
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 5},
)
