"""Issue #42: the poll must send what the bridge wants (desired), not what the
unit last reported. Otherwise a wrong report (e.g. after a lost telegram) is
re-sent every poll interval and the unit never gets corrected."""
import asyncio
import logging
from typing import ClassVar

from src import main
from src.maico_protocol import VentilationMode, VentilationState
from src.web import create_web_app
from tests.fakes import make_bridge
from tests.test_bridge import BASE_STR, cmd_pkt, status_pkt, sync_pkt

BAD = "051EF6BA"
HE = VentilationMode.HEAT_EXCHANGER
SUMMER = VentilationMode.SUMMER

# 27 10 level bytes
LEVEL_BYTE_OFF = 0x00
LEVEL_BYTE_HE_2 = 0x02
LEVEL_BYTE_SUMMER_2 = 0x0A
LEVEL_BYTE_SUMMER_3 = 0x0B
LEVEL_BYTE_SLEEP_HEAT = 0x40


def poll_once(b: main.MaicoMqttBridge, monkeypatch) -> list[int]:
    """Run exactly one poll round and return the level bytes it sent."""
    async def stop_after_round(_delay: float) -> None:
        b._running = False

    monkeypatch.setattr(main.asyncio, "sleep", stop_after_round)
    b._running = True
    b.serial.sent.clear()
    asyncio.run(b._poll_loop())
    return [data[3] for data, _optional in b.serial.sent]


def report(b: main.MaicoMqttBridge, level_byte: int, device: str = BAD) -> None:
    b._handle_packet(status_pkt(device, BASE_STR, level_byte))


def test_poll_sends_desired_mode_after_wrong_report(monkeypatch):
    """Incident 2026-12-13: desired summer, then HE, unit reports summer."""
    b = make_bridge([("bad", BAD)])
    b.set_mode("bad", SUMMER)
    b.set_level("bad", 2)
    b.set_mode("bad", HE)
    report(b, LEVEL_BYTE_SUMMER_2)  # the HE telegram was lost

    assert b._states["bad"].mode == SUMMER  # reported state stays the truth
    assert b._poll_target("bad") == (2, HE)
    assert poll_once(b, monkeypatch) == [0xE2], "poll must send HE level 2, not summer (0xEA)"


def test_set_level_after_wrong_report_keeps_desired_mode():
    b = make_bridge([("bad", BAD)])
    b.set_mode("bad", HE)
    b.set_level("bad", 2)
    report(b, LEVEL_BYTE_SUMMER_2)

    b.serial.sent.clear()
    b.set_level("bad", 3)
    assert b.serial.sent[-1][0][3] == 0xE3  # HE level 3, not summer 0xEB


def test_set_mode_after_wrong_report_keeps_desired_level():
    b = make_bridge([("bad", BAD)])
    b.set_level("bad", 4)
    report(b, LEVEL_BYTE_SUMMER_2)

    b.serial.sent.clear()
    b.set_mode("bad", SUMMER)
    assert b.serial.sent[-1][0][3] == 0xEC  # summer level 4, not level 2


def test_set_power_reads_level_from_desired():
    b = make_bridge([("bad", BAD)])
    b.set_level("bad", 4)
    report(b, LEVEL_BYTE_HE_2)

    b.serial.sent.clear()
    b.set_power("bad", True)
    assert b.serial.sent[-1][0][3] == 0xE4


def test_never_commanded_device_follows_reported_state(monkeypatch):
    b = make_bridge([("bad", BAD)])
    # Before the first report: probe with safe defaults, as before.
    assert b._poll_target("bad") == (2, HE)
    report(b, LEVEL_BYTE_SUMMER_3)
    assert "bad" not in b.devices.desired
    assert b._poll_target("bad") == (3, SUMMER)
    assert poll_once(b, monkeypatch) == [0xEB]


def test_desired_is_a_copy_not_the_reported_state():
    b = make_bridge([("bad", BAD)])
    b.set_level("bad", 3)
    assert b.devices.desired["bad"] is not b._states["bad"]


def test_sync_telegram_does_not_change_desired():
    b = make_bridge([("leo", "051EA5D9"), ("schlaf", "05229657")])
    b.set_level("leo", 3)
    # Sync byte 0x22 = inflow level 2 from the master: touches _states only.
    b._handle_packet(sync_pkt("051EA5D9", "05229657", 0x22))
    assert b._states["leo"].fan_level == 2
    assert b._poll_target("leo") == (3, HE)


def test_boost_poll_sends_summer_level_5_then_restored_mode():
    async def scenario() -> None:
        b = make_bridge([("bad", BAD)])
        b.set_mode("bad", HE)
        b.set_level("bad", 2)
        b.set_mode("bad", VentilationMode.BOOST)
        assert b._poll_target("bad") == (5, SUMMER)
        b._restore_mode("bad")
        assert b._poll_target("bad") == (2, HE)
        b.timers.cancel("bad")

    asyncio.run(scenario())


def test_boost_poll_bytes(monkeypatch):
    b = make_bridge([("bad", BAD)])
    b.set_level("bad", 2)
    b.serial.sent.clear()

    async def boost() -> None:
        b.set_mode("bad", VentilationMode.BOOST)
        b.timers.cancel("bad")

    asyncio.run(boost())
    assert poll_once(b, monkeypatch) == [0xED]  # summer level 5


def test_deferred_ha_command_during_boost_keeps_poll_target():
    async def scenario() -> None:
        b = make_bridge([("bad", BAD)])
        b.set_level("bad", 2)
        b.set_mode("bad", VentilationMode.BOOST)
        assert b.set_mode("bad", HE, source="ha")
        assert b.set_level("bad", 1, source="ha")
        assert b._poll_target("bad") == (5, SUMMER)
        b.timers.cancel("bad")

    asyncio.run(scenario())


def test_second_boost_keeps_original_pre_timer_state():
    async def scenario() -> None:
        b = make_bridge([("bad", BAD)])
        b.set_mode("bad", SUMMER)
        b.set_level("bad", 3)
        b.set_mode("bad", VentilationMode.BOOST)
        b.set_mode("bad", VentilationMode.BOOST)
        b._restore_mode("bad")
        assert b._poll_target("bad") == (3, SUMMER)
        b.timers.cancel("bad")

    asyncio.run(scenario())


def test_mismatch_warning_logged_once_per_transition(caplog):
    b = make_bridge([("bad", BAD)])
    b.set_mode("bad", HE)
    b.set_level("bad", 2)
    caplog.set_level(logging.INFO, logger="src.main")

    report(b, LEVEL_BYTE_SUMMER_2)
    report(b, LEVEL_BYTE_SUMMER_2)
    report(b, LEVEL_BYTE_SUMMER_2)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1

    caplog.clear()
    report(b, LEVEL_BYTE_HE_2)
    report(b, LEVEL_BYTE_HE_2)
    assert not [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len([r for r in caplog.records if "matches desired" in r.getMessage()]) == 1

    caplog.clear()
    report(b, LEVEL_BYTE_SUMMER_2)  # new transition into mismatch
    assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1


def test_sleep_report_matches_desired_sleep(caplog):
    async def scenario() -> None:
        b = make_bridge([("bad", BAD)])
        b.set_level("bad", 2)
        b.set_mode("bad", VentilationMode.SLEEP_SUMMER)
        caplog.set_level(logging.INFO, logger="src.main")
        # The unit reports its own sleep variant; level 0 vs level 0 is no mismatch.
        report(b, LEVEL_BYTE_SLEEP_HEAT)
        assert not [r for r in caplog.records if r.levelno == logging.WARNING]
        b.timers.cancel("bad")

    asyncio.run(scenario())


def test_sleep_reported_as_off_matches_desired_sleep(caplog):
    """The poll sends sleep as plain HE level 0, so the unit then reports OFF."""
    async def scenario() -> None:
        b = make_bridge([("bad", BAD)])
        b.set_level("bad", 2)
        b.set_mode("bad", VentilationMode.SLEEP_HEAT)
        caplog.set_level(logging.INFO, logger="src.main")
        report(b, LEVEL_BYTE_OFF)
        assert not [r for r in caplog.records if r.levelno == logging.WARNING]
        b.timers.cancel("bad")

    asyncio.run(scenario())


def test_rls_compares_against_desired_not_reported():
    b = make_bridge([("bad", BAD)], rls_global_sync=True)
    b.set_mode("bad", HE)
    b.set_level("bad", 2)
    report(b, LEVEL_BYTE_SUMMER_2)  # reported summer, desired HE

    b.serial.sent.clear()
    b._rls_apply("bad", VentilationState(mode=SUMMER, fan_level=2))
    assert next(d[3] for d, _o in b.serial.sent) == 0xEA, "summer telegram must go out"


def test_rls_sync_all_compares_against_desired(monkeypatch):
    async def no_sleep(_d: float) -> None:
        return None

    monkeypatch.setattr(main.asyncio, "sleep", no_sleep)
    b = make_bridge([("bad", BAD)], rls_global_sync=True)
    b.set_mode("bad", HE)
    b.set_level("bad", 2)
    report(b, LEVEL_BYTE_SUMMER_2)

    b.serial.sent.clear()
    asyncio.run(b._rls_sync_all(VentilationState(mode=SUMMER, fan_level=2)))
    assert next(d[3] for d, _o in b.serial.sent) == 0xEA


def test_rls_command_without_global_sync_clears_desired():
    rls = "05123456"
    b = make_bridge([("bad", BAD), ("buero", "051EA803")], rls_id=rls, rls_global_sync=False)
    b.set_level("bad", 2)
    b.set_level("buero", 3)
    assert b.devices.desired

    b._handle_packet(cmd_pkt(rls, BASE_STR, 0xE4))
    assert b.devices.desired == {}


def test_repeated_rls_broadcast_without_global_sync_keeps_desired():
    """The RLS repeats its broadcast periodically. Only a change yields to it,
    otherwise every repeat would wipe desired and bring back issue #42."""
    rls = "05123456"
    b = make_bridge([("bad", BAD)], rls_id=rls, rls_global_sync=False)
    b.set_level("bad", 2)
    b._handle_packet(cmd_pkt(rls, BASE_STR, 0xE4))  # RLS change: yield
    assert b.devices.desired == {}

    b.set_mode("bad", HE)
    b.set_level("bad", 3)
    b.serial.sent.clear()
    b._handle_packet(cmd_pkt(rls, BASE_STR, 0xE4))  # same broadcast again
    assert "bad" in b.devices.desired
    assert b._poll_target("bad") == (3, HE)
    assert len(b.serial.sent) == 1, "status report to the RLS still goes out"


def test_rls_command_with_global_sync_keeps_desired_of_commanded_devices():
    rls = "05123456"
    b = make_bridge([("bad", BAD)], rls_id=rls, rls_global_sync=True)
    b._handle_packet(cmd_pkt(rls, BASE_STR, 0xE4))
    assert b.devices.desired["bad"].fan_level == 4


def test_poll_ignores_desired_of_slave():
    b = make_bridge([("leo", "051EA5D9"), ("schlaf", "05229657")])
    b.set_level("schlaf", 1)  # not yet a slave: commands the unit itself
    assert "schlaf" in b.devices.desired
    b._handle_packet(sync_pkt("051EA5D9", "05229657", 0x22))
    assert b._device_status["schlaf"].detected_role == "slave"
    assert "schlaf" not in b.devices.desired, "becoming slave drops desired"

    # Even a desired entry that is still present is ignored for a slave.
    b.devices.desired["schlaf"] = VentilationState(mode=SUMMER, fan_level=5)
    mirrored = b._states["schlaf"]
    assert b._poll_target("schlaf") == (mirrored.fan_level, mirrored.mode)


def _call_route(app, path: str, method: str, name: str, body: dict | None = None) -> None:
    class _Request:
        cookies: ClassVar[dict[str, str]] = {}

        async def json(self) -> dict | None:
            return body

    route = next(r for r in app.routes
                 if getattr(r, "path", "") == path and method in getattr(r, "methods", set()))
    asyncio.run(route.endpoint(name, _Request()))


def test_web_remove_drops_desired(tmp_path):
    b = make_bridge([("bad", BAD)])
    b.config.config_path = str(tmp_path / "config.yaml")
    b.set_level("bad", 3)
    app = create_web_app(b)
    _call_route(app, "/api/device/{name}/remove", "POST", "bad")
    assert "bad" not in b.devices.desired


def test_web_rename_carries_desired_along(tmp_path):
    b = make_bridge([("bad", BAD)])
    b.config.config_path = str(tmp_path / "config.yaml")
    b.set_level("bad", 3)
    app = create_web_app(b)
    _call_route(app, "/api/device/{name}/rename", "POST", "bad", {"name": "bad2"})
    assert "bad" not in b.devices.desired
    assert b.devices.desired["bad2"].fan_level == 3
