import json
import logging
import os

logger = logging.getLogger(__name__)


async def publish(task_id, completed):
    # Redis is optional outside Docker. Events are best effort.
    url = os.getenv("REDIS_URL")
    if not url:
        return
    from redis.asyncio import Redis
    from redis.exceptions import RedisError

    async with Redis.from_url(url, socket_timeout=2) as client:
        try:
            payload = json.dumps({"task_id": task_id, "completed": completed})
            await client.set(f"task:event:{task_id}", payload, ex=60)
            await client.publish("task.status", payload)
        except RedisError:
            logger.exception("Redis event unavailable")
