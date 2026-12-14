"""Tests for the register map and the web page parser."""

from __future__ import annotations

import pytest

from husdata_h66 import (
    ALARM_CODES,
    REGO600_REGISTERS,
    VariableKind,
    alarm_text,
    kind_from_variable_id,
    parse_controller,
    parse_firmware_version,
    parse_registers,
)


@pytest.mark.parametrize(
    ("variable_id", "kind"),
    [
        ("0007", VariableKind.TEMPERATURE),
        ("1A01", VariableKind.STATUS),
        ("2205", VariableKind.NUMBER),
        ("3104", VariableKind.PERCENT),
        ("5FAB", VariableKind.ENERGY),
        ("6C55", VariableKind.HOURS),
        ("7209", VariableKind.MINUTES),
        ("b21b", VariableKind.INTEGER),
        ("CFAA", VariableKind.POWER),
        ("9ABC", VariableKind.OTHER),
    ],
)
def test_kind_from_variable_id(variable_id: str, kind: VariableKind) -> None:
    assert kind_from_variable_id(variable_id) is kind


def test_default_map_is_sequential_and_unique() -> None:
    assert [r.address for r in REGO600_REGISTERS] == list(range(42))
    assert len({r.key for r in REGO600_REGISTERS}) == 42
    assert len({r.variable_id for r in REGO600_REGISTERS}) == 42


def test_parse_registers_matches_default_map(home_page: str) -> None:
    assert tuple(parse_registers(home_page)) == REGO600_REGISTERS


def test_parse_status(home_page: str) -> None:
    assert parse_firmware_version(home_page) == "360801"
    assert parse_controller(home_page) == "Rego 600"


def test_parse_registers_handles_moved_and_custom_registers() -> None:
    page = (
        "<table><tr><td>Idx</td><td>Modbus</td><td>Name</td><td>Value</td></tr>"
        "<tr><td>&nbsp;0007</td><td>3&nbsp;Input</td><td>Outdoor</td>"
        "<td>3.6&nbsp;C</td></tr>"
        "<tr><td>&nbsp;1A01</td><td>4&nbsp;Input</td><td>Compressor  2150W</td>"
        "<td>1</td></tr>"
        "<tr><td>&nbsp;0203</td><td>5&nbsp;Hold</td><td>Room temp setpoint</td>"
        "<td>21.0&nbsp;C</td></tr>"
        "<tr><td>&nbsp;2abc</td><td>6&nbsp;Hold</td><td>My Setting</td>"
        "<td>1.0</td></tr></table>"
    )
    registers = {r.key: r for r in parse_registers(page)}

    assert registers["outdoor"].address == 3
    assert registers["compressor"].name == "Compressor"
    assert registers["room_setpoint"].writable
    custom = registers["var_2abc_my_setting"]
    assert custom.variable_id == "2ABC"
    assert custom.address == 6
    assert custom.writable
    assert custom.scale == 0.1


def test_parse_registers_with_ext_ports(home_page: str) -> None:
    # EXP_PORT set to EXT: two Hold registers before Power consumption.
    page = home_page.replace(
        "<td>&nbsp;CFAA</td><td>40&nbsp;Input</td>",
        "<td>&nbsp;<a href='?id=40'><span class='setting' title='Setting between:"
        " 0 and 1'>12FA</span></a></td><td>40&nbsp;Hold</td><td>EXT control Port 1"
        "</td><td>0&nbsp;</td></tr><tr bgcolor='#b3b3b3'><td>&nbsp;<a href='?id=41'>"
        "<span class='setting' title='Setting between: 0 and 1'>12FB</span></a>"
        "</td><td>41&nbsp;Hold</td><td>EXT control Port 2</td><td>0&nbsp;</td></tr>"
        "<tr bgcolor='#FFFFFF'><td>&nbsp;CFAA</td><td>42&nbsp;Input</td>",
    ).replace(
        "<td>&nbsp;5FAB</td><td>41&nbsp;Input</td>",
        "<td>&nbsp;5FAB</td><td>43&nbsp;Input</td>",
    )
    registers = {r.key: r for r in parse_registers(page)}

    for key, variable_id, address in (
        ("ext_port_1", "12FA", 40),
        ("ext_port_2", "12FB", 41),
    ):
        port = registers[key]
        assert port.variable_id == variable_id
        assert port.address == address
        assert port.writable
        assert not port.write_only
        assert port.kind is VariableKind.STATUS
        assert (port.minimum, port.maximum, port.step) == (0, 1, 1)
    assert registers["power_consumption"].address == 42
    assert registers["accumulated_consumption"].address == 43


def test_parse_registers_without_table() -> None:
    with pytest.raises(ValueError):
        parse_registers("<html><body>Login</body></html>")


def test_alarm_codes() -> None:
    assert sorted(ALARM_CODES) == list(range(1, 24))
    assert alarm_text(19) == "Brine out under limit (GT11)"
    assert alarm_text(0) is None
    assert alarm_text(None) is None


def test_setting_metadata() -> None:
    registers = {r.key: r for r in REGO600_REGISTERS}
    assert registers["electric_heater_max_power"].options == (1, 2, 4)
    assert registers["external_control"].write_only
    assert not registers["room_setpoint"].write_only
    assert registers["holiday_mode"].unit == "d"
