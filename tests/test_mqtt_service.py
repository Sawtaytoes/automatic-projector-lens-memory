import json
import threading
import time
from types import SimpleNamespace

from lens_memory.config import Config
from lens_memory.events import PlaybackEvent
from lens_memory.mqtt_service import MqttService
from lens_memory.resolver import Resolution

# No broker: the service never connects, and a recording client replaces paho's
# publish, so nothing reaches a real MQTT topic.
CONFIG = Config(
    mqtt_host="localhost",
    mqtt_port=1883,
    mqtt_username=None,
    mqtt_password=None,
    topic_prefix="lens-memory-test",
    discovery_prefix="homeassistant",
    plex_url=None,
    plex_token=None,
    plex_verify_tls=True,
    aspect_ratios_json_path=None,
    aspect_ratio_calculation="relativeMedianAspectRadio",
    bluray_com_fallback=False,
)

RESOLUTIONS = {
    "Older": Resolution(aspect_ratio="2.39", mode="mode_2", source="test", title="Older"),
    "Newer": Resolution(aspect_ratio="1.85", mode="mode_3", source="test", title="Newer"),
}


class FakeResolver:
    def resolve(self, event):
        return RESOLUTIONS[event.title]


class RecordingClient:
    def __init__(self):
        self.published = []
        self.on_publish_hook = None

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append((topic, payload))
        hook, self.on_publish_hook = self.on_publish_hook, None
        if hook:
            hook()

    def modes(self):
        return [payload for topic, payload in self.published if topic == CONFIG.mode_topic]


def wait_for(condition, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def test_older_result_never_publishes_after_a_newer_one():
    service = MqttService(CONFIG, FakeResolver())
    client = RecordingClient()
    service._client = client

    newer_message = SimpleNamespace(
        payload=json.dumps({"state": "playing", "title": "Newer"}).encode("utf-8")
    )

    def newer_event_arrives_mid_publish():
        # The newer event lands while the older result is half published. It
        # must wait for the older publish to finish, not overtake it.
        threading.Thread(
            target=service._on_message, args=(None, None, newer_message), daemon=True
        ).start()
        wait_for(lambda: "mode_3" in client.modes(), timeout=0.5)

    client.on_publish_hook = newer_event_arrives_mid_publish
    with service._lock:
        service._generation += 1
        older_generation = service._generation
    service._handle_event(PlaybackEvent(state="playing", title="Older"), older_generation)

    assert wait_for(lambda: len(client.modes()) == 2, timeout=5)
    assert client.modes() == ["mode_2", "mode_3"]


def test_stale_result_is_discarded():
    service = MqttService(CONFIG, FakeResolver())
    client = RecordingClient()
    service._client = client

    service._generation = 2
    service._handle_event(PlaybackEvent(state="playing", title="Older"), 1)

    assert client.published == []
