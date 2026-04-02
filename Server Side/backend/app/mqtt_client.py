"""MQTT client — subscribes to sensor topics and persists readings to per-device tables."""

import asyncio
import json
import logging
from datetime import datetime

import paho.mqtt.client as mqtt
from sqlalchemy import select

from app.config import settings
from app.database import async_session, engine
from app.models import Home
from app.device_tables import get_readings_table, ensure_device_table

logger = logging.getLogger("mqtt_client")

_client: mqtt.Client | None = None
_loop: asyncio.AbstractEventLoop | None = None


def _on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        topic = f"{settings.MQTT_TOPIC_PREFIX}/+/data"
        client.subscribe(topic, qos=1)
        logger.info("MQTT connected — subscribed to %s", topic)
    else:
        logger.error("MQTT connection failed, rc=%s", rc)


def _on_message(client, userdata, msg):
    """Handle incoming sensor data.

    Expected topic : sensors/homes/<device_id>/data
    Expected payload (JSON):
        {
            "device_id": "00000000db5b17e8",
            "timestamp": "2026-03-06 19:29:21",
            "pm1": 0, "pm25": 1, "pm10": 1,
            "co2": 1172, "temperature": 23.5, "humidity": 36.0
        }
    """
    try:
        payload = json.loads(msg.payload.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        logger.warning("Invalid MQTT payload on %s", msg.topic)
        return

    device_id = payload.get("device_id")
    if not device_id:
        logger.warning("Missing device_id in MQTT payload")
        return

    if _loop:
        asyncio.run_coroutine_threadsafe(_persist_reading(payload), _loop)


async def _persist_reading(payload: dict):
    """Look up home by device_id and insert into per-device readings table."""
    device_id = payload["device_id"]
    async with async_session() as session:
        result = await session.execute(
            select(Home).where(Home.device_id == device_id)
        )
        home = result.scalar_one_or_none()

        if home is None:
            # Auto-register unknown devices and create their readings table
            home = Home(
                device_id=device_id,
                home_name=f"Auto-{device_id[-8:]}",
            )
            session.add(home)
            await session.flush()
            await ensure_device_table(engine, device_id)
            logger.info("Auto-registered new device %s as home_id=%s", device_id, home.id)

        ts_raw = payload.get("timestamp", "")
        try:
            recorded_at = datetime.strptime(ts_raw, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            recorded_at = datetime.utcnow()

        tbl = get_readings_table(device_id)
        await session.execute(
            tbl.insert().values(
                recorded_at=recorded_at,
                pm1=payload.get("pm1"),
                pm25=payload.get("pm25"),
                pm10=payload.get("pm10"),
                co2=payload.get("co2"),
                temperature=payload.get("temperature"),
                humidity=payload.get("humidity"),
                created_at=datetime.utcnow(),
            )
        )
        await session.commit()
        logger.debug("Saved reading for device %s at %s", device_id, recorded_at)

        # Update last_seen_at
        home.last_seen_at = datetime.utcnow()
        await session.commit()


def start_mqtt():
    """Create and connect the MQTT client (called once at app startup)."""
    global _client, _loop
    _loop = asyncio.get_event_loop()
    # Support both paho-mqtt 1.x and 2.x
    if hasattr(mqtt, 'CallbackAPIVersion'):
        # paho-mqtt 2.x
        _client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="iaa-backend-subscriber",
        )
    else:
        # paho-mqtt 1.x
        _client = mqtt.Client(
            client_id="iaa-backend-subscriber",
        )
    _client.on_connect = _on_connect
    _client.on_message = _on_message

    logger.info("Connecting to MQTT broker %s:%s …", settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT)
    _client.connect_async(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, keepalive=60)
    _client.loop_start()


def stop_mqtt():
    global _client
    if _client:
        _client.loop_stop()
        _client.disconnect()
        _client = None
