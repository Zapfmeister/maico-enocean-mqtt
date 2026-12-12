# Architecture

Entry page for the MAICO EnOcean MQTT bridge. For setup, configuration and the Home Assistant entities see the [README](../README.md). The wire protocol (MSC telegram types) is documented in the docstring of [`src/maico_protocol.py`](../src/maico_protocol.py).

The bridge connects MAICO PP 45 RC ventilation units to Home Assistant. It reads and writes EnOcean telegrams through a USB 300 DE transceiver and exposes the devices over MQTT with Home Assistant MQTT Discovery. A small web UI runs in the same process.

## Components

```mermaid
graph LR
    Units["MAICO PP 45 RC units / RLS remote"] <-->|EnOcean radio| Stick["USB 300 DE"]
    Stick <-->|ESP3 serial| Serial["enocean_serial.py"]
    Serial --> Main["main.py<br/>MaicoMqttBridge"]
    Main <--> Proto["maico_protocol.py<br/>MSC encode / decode"]
    Main <--> Devices["devices.py<br/>DeviceTable, DeviceStatus"]
    Main <--> Timers["timers.py<br/>sleep / boost timers"]
    Main --> Events["events.py<br/>event log"]
    Main <--> Teach["teach_in.py<br/>pairing"]
    Main <--> Mqtt["mqtt_client.py<br/>discovery, state, availability, commands"]
    Mqtt <-->|MQTT| Broker[("MQTT broker")]
    Broker <-->|MQTT Discovery| HA["Home Assistant"]
    Web["web.py<br/>FastAPI web UI"] <--> Main
    Config["config.py<br/>config.yaml + env"] -.-> Main
    Config -.-> Mqtt
    Config -.-> Web
```

Data flow in short: radio telegrams arrive over the serial layer, `main.py` decodes them with the MSC protocol module and updates the device table. State changes are published through the MQTT client. Commands from Home Assistant or the web UI travel the other way, are marshalled onto the asyncio loop and sent as MSC telegrams.

## Flows

```mermaid
sequenceDiagram
    participant HA as Home Assistant
    participant MQ as mqtt_client.py
    participant B as main.py (bridge)
    participant P as maico_protocol.py
    participant S as enocean_serial.py
    participant U as PP 45 RC unit

    HA->>MQ: publish maico/<device>/set/percentage
    MQ->>B: dispatch(set_level) onto the asyncio loop
    B->>P: build_set_level (MSC 27 20)
    P-->>B: telegram bytes
    B->>S: send
    S->>U: EnOcean radio
    U-->>S: status report (MSC 27 10)
    S-->>B: packet
    B->>P: parse_msc_telegram
    B->>B: update DeviceTable state
    B->>MQ: publish_state
    MQ-->>HA: retained state topics
```

The MQTT callbacks run on the paho network thread. `dispatch()` in `main.py` hands every command to the asyncio loop, so bridge state and serial sends are only touched from one thread. On every (re)connect the MQTT client publishes the bridge status as online, re-publishes the Home Assistant discovery configs and subscribes to the command topics.

## Modules

| Module | Responsibility |
|---|---|
| [`src/main.py`](../src/main.py) | Orchestration: packet handling, polling, availability checks, RLS sync, command entry points |
| [`src/enocean_serial.py`](../src/enocean_serial.py) | Raw ESP3 serial layer: framing, CRC8, send/receive, Base ID |
| [`src/maico_protocol.py`](../src/maico_protocol.py) | MSC telegram builders and parser, ventilation modes and state |
| [`src/devices.py`](../src/devices.py) | Per-device runtime state and registry (`DeviceTable`, `DeviceStatus`) |
| [`src/timers.py`](../src/timers.py) | Sleep and boost timers and restore of the previous state |
| [`src/teach_in.py`](../src/teach_in.py) | Pairing procedure (scan, teach-in response, confirmation) |
| [`src/mqtt_client.py`](../src/mqtt_client.py) | MQTT connection, HA discovery, state and availability publishing, command subscriptions |
| [`src/events.py`](../src/events.py) | Bounded event log with JSON Lines persistence |
| [`src/web.py`](../src/web.py) | Web UI (FastAPI, Jinja2 templates in [`templates/`](../templates)) and REST API |
| [`src/config.py`](../src/config.py) | Configuration from `config.yaml` with environment overrides |

## Configuration and deployment

- Example configuration: [`config.example.yaml`](../config.example.yaml), environment variables are listed in the README.
- Container: [`Dockerfile`](../Dockerfile), [`docker-compose.yml`](../docker-compose.yml), and `config.json` / `run.sh` for the Home Assistant add-on.
- Tests: [`tests/`](../tests), run with `pytest`.

## Pairing

The pairing procedure is described in the README and in the docstring of [`src/teach_in.py`](../src/teach_in.py).
