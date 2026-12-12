"""HA birth message: the bridge re-announces availability + discovery.

A Home Assistant restart does not drop the bridge's broker connection, so
_on_connect never fires. The bridge must react to HA's birth message instead.
"""
from types import SimpleNamespace

from src.config import AppConfig, DeviceConfig, load_config
from src.mqtt_client import MqttClient

STATUS_TOPIC = "homeassistant/status"


class _Rec:
    def __init__(self) -> None:
        self.pub: dict[str, str] = {}
        self.subscribed: list[str] = []

    def publish(self, topic: str, payload: str, retain: bool = False) -> None:
        self.pub[topic] = payload

    def subscribe(self, topic: str) -> None:
        self.subscribed.append(topic)


def _mqtt() -> MqttClient:
    cfg = AppConfig()
    cfg.devices = [DeviceConfig(name="Buero", friendly_name="Buero", device_id="051EA803")]
    mc = MqttClient(cfg, object())
    mc._client = _Rec()
    return mc


def _msg(topic: str, payload: str) -> SimpleNamespace:
    return SimpleNamespace(topic=topic, payload=payload.encode("utf-8"))


def test_default_status_topic(tmp_path) -> None:
    assert AppConfig().mqtt.ha_status_topic == STATUS_TOPIC
    assert load_config(str(tmp_path / "missing.yaml")).mqtt.ha_status_topic == STATUS_TOPIC


def test_online_reannounces_availability_and_discovery() -> None:
    mc = _mqtt()
    mc._on_message(mc._client, None, _msg(STATUS_TOPIC, "online"))
    assert mc._client.pub["maico/bridge/status"] == "online"
    assert "homeassistant/binary_sensor/maico_bridge/config" in mc._client.pub
    assert "homeassistant/fan/maico_buero/config" in mc._client.pub


def test_online_is_case_insensitive() -> None:
    mc = _mqtt()
    mc._on_message(mc._client, None, _msg(STATUS_TOPIC, "Online"))
    assert mc._client.pub["maico/bridge/status"] == "online"


def test_offline_does_not_reannounce() -> None:
    mc = _mqtt()
    mc._on_message(mc._client, None, _msg(STATUS_TOPIC, "offline"))
    assert mc._client.pub == {}


def test_subscribes_to_status_topic_on_connect() -> None:
    mc = _mqtt()
    mc.bridge = SimpleNamespace(record_mqtt_event=lambda connected: None)
    mc._on_connect(mc._client, None, None, 0)
    assert STATUS_TOPIC in mc._client.subscribed
