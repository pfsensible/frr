# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

import pytest

from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    exit_json,
    fail_json,
    set_module_args,
)
from ansible.module_utils.basic import AnsibleModule
from ansible_collections.pfsensible.core.plugins.module_utils.pfsense import (
    PFSenseModule,
)
from ansible_collections.pfsensible.frr.plugins.modules import (
    pfsense_frr as global_settings,
    pfsense_frr_bgp as bgp,
    pfsense_frr_ospf as ospf,
    pfsense_frr_ospf_area as area,
    pfsense_frr_ospf_interface as interface,
    pfsense_frr_prefix_list as prefix_list,
)


@pytest.fixture
def firewall(tmp_path):
    config = tmp_path / "config.xml"
    config.write_bytes(Path(__file__).with_name("fixtures").joinpath("frr.xml").read_bytes())
    original_init = PFSenseModule.__init__
    native_writer = hasattr(PFSenseModule, "_validate_native_config")

    def init(pfsense, module):
        kwargs = {}
        if native_writer:
            kwargs = dict(config_lock=str(tmp_path / "lock"), config_cache=str(tmp_path / "cache"))
        original_init(pfsense, module, config=str(config), **kwargs)
        stack.callback(pfsense.debug.close)

    def native_format(path):
        tree = PFSenseModule._parse_config(Path(path).read_bytes())
        tree.write(path, encoding="utf-8", short_empty_elements=False)

    def write_legacy(pfsense, descr):
        # The legacy writer removes the global pfSense config cache.
        pfsense.tree.write(config, encoding="utf-8", short_empty_elements=False)

    with ExitStack() as stack:
        if native_writer:
            stack.enter_context(patch.object(PFSenseModule, "DEBUG_FILE", str(tmp_path / "debug")))
            stack.enter_context(patch.object(PFSenseModule, "_validate_native_config", side_effect=native_format))
        else:
            stack.enter_context(
                patch(
                    "ansible_collections.pfsensible.core.plugins.module_utils.pfsense.open",
                    create=True,
                    side_effect=lambda path, *args, **kwargs: open(
                        tmp_path / "debug" if path == "/tmp/pfsense.debug" else path,
                        *args,
                        **kwargs,
                    ),
                )
            )
            stack.enter_context(patch.object(PFSenseModule, "write_config", write_legacy))
        stack.enter_context(patch.object(PFSenseModule, "__init__", init))
        stack.enter_context(patch.multiple(AnsibleModule, exit_json=exit_json, fail_json=fail_json))
        stack.enter_context(
            patch.object(
                PFSenseModule,
                "php",
                return_value={"UPLINK": "inet", "WAN_DHCP": "inet"},
            )
        )
        apply = stack.enter_context(patch.object(PFSenseModule, "phpshell", return_value=(0, "", "")))
        yield config, apply


def invoke(module, **kwargs):
    with set_module_args(kwargs), pytest.raises(AnsibleExitJson) as result:
        module.main()
    return result.value.args[0]


def reject(firewall, module, message, **kwargs):
    config, apply = firewall
    before = config.read_bytes()
    apply_count = apply.call_count
    with set_module_args(kwargs), pytest.raises(AnsibleFailJson) as result:
        module.main()
    assert message in result.value.args[0]["msg"]
    assert config.read_bytes() == before
    assert apply.call_count == apply_count


def section(firewall, name):
    return ET.parse(firewall[0]).find(f"installedpackages/{name}")


def test_global_routes_and_partial_update(firewall):
    args = dict(
        password="initial-key",
        enable=True,
        routerid="192.0.2.1",
        carpstatusvid="Routing VIP",
        nht="both",
        logging=True,
        routes=[
            dict(
                routevalue="198.51.100.12/24",
                routetarget="if|Inside",
                acceptfilter=True,
            ),
            dict(routevalue="2001:db8::/32", nullroute=True),
            dict(routevalue="203.0.113.0/24", routetarget="gw|UPLINK"),
            dict(routevalue="192.0.2.128/25", routetarget="bgp|192.0.2.253"),
        ],
    )
    result = invoke(global_settings, **args)
    assert result["changed"]
    settings = section(firewall, "frr").find("config")
    assert settings.findtext("password") == "initial-key"
    assert settings.findtext("carpstatusvid") == "_vipabc123"
    assert settings.findtext("pkgloglevel") == "0"
    assert settings.findtext("nht") == "both"
    assert [row.findtext("routevalue") for row in settings.findall("row")] == [
        "198.51.100.0/24",
        "2001:db8::/32",
        "203.0.113.0/24",
        "192.0.2.128/25",
    ]
    assert [row.findtext("routetarget") for row in settings.findall("row")] == [
        "if|lan",
        "none",
        "gw|UPLINK",
        "bgp|192.0.2.253",
    ]
    assert settings.findtext("row/acceptfilter") == "on"
    assert settings.findall("row")[0].find("nullroute") is None
    assert settings.findall("row")[1].findtext("nullroute") == "on"
    assert "initial-key" not in repr(result)
    assert not invoke(global_settings, **args)["changed"]
    firewall[1].assert_called_once()
    assert "frr_generate_config();" in firewall[1].call_args.args[0]

    result = invoke(
        global_settings,
        password="rotated-key",
        enable=False,
        carpstatusvid="none",
        acceptfilter0=False,
    )
    assert result["changed"]
    assert "initial-key" not in repr(result) and "rotated-key" not in repr(result)
    settings = section(firewall, "frr").find("config")
    assert settings.find("enable") is None
    assert settings.find("row/acceptfilter") is None
    assert settings.findtext("logging") == "on"
    assert settings.findtext("carpstatusvid") == "none"
    assert invoke(global_settings, routes=[])["changed"]
    assert not section(firewall, "frr").findall("config/row")
    assert not invoke(global_settings, routes=[])["changed"]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "management password"),
        ({"password": "invalid'key"}, "single quote"),
        ({"password": "key\nline"}, "single line"),
        ({"password": "key", "routerid": "2001:db8::1"}, "IPv4 address"),
        ({"password": "key", "carpstatusvid": "IP alias"}, "CARP"),
        ({"password": "key", "routes": [{"routevalue": "192.0.2.1"}]}, "CIDR"),
        (
            {
                "password": "key",
                "routes": [{"routevalue": "192.0.2.0/24", "routetarget": "gw|missing"}],
            },
            "routetarget",
        ),
        (
            {
                "password": "key",
                "routes": [
                    {
                        "routevalue": "192.0.2.0/24",
                        "routetarget": "if|wan",
                        "nullroute": True,
                    }
                ],
            },
            "null route",
        ),
    ],
)
def test_global_validation(firewall, kwargs, message):
    reject(firewall, global_settings, message, **kwargs)


def test_dynamic_gateway_target(firewall):
    args = dict(
        password="initial-key",
        routes=[dict(routevalue="192.0.2.128/25", routetarget="gw|WAN_DHCP")],
    )
    assert invoke(global_settings, **args)["changed"]
    assert section(firewall, "frr").findtext("config/row/routetarget") == "gw|WAN_DHCP"
    args["routes"][0]["routevalue"] = "2001:db8::/32"
    reject(firewall, global_settings, "appropriate address family", **args)


def test_ipv6_bgp_route_target_matches_saved_peer(firewall):
    config, _apply = firewall
    tree = ET.parse(config)
    neighbors = tree.find("installedpackages/frrbgpneighbors")
    ET.SubElement(ET.SubElement(neighbors, "config"), "peer").text = "2001:0DB8::1"
    tree.write(config)
    args = dict(password="initial-key", routes=[dict(routevalue="2001:db8:1::/64", routetarget="bgp|2001:db8::1")])
    before = config.read_bytes()
    assert invoke(global_settings, **args, _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    assert invoke(global_settings, **args)["changed"]
    assert section(firewall, "frr").findtext("config/row/routetarget") == "bgp|2001:0DB8::1"
    assert not invoke(global_settings, **args)["changed"]
    args["routes"][0]["routevalue"] = "192.0.2.0/24"
    reject(firewall, global_settings, "appropriate address family", **args)


def test_global_update_keeps_omitted_password(firewall):
    config, apply = firewall
    tree = ET.parse(config)
    settings = ET.SubElement(ET.SubElement(tree.find("installedpackages"), "frr"), "config")
    ET.SubElement(settings, "password")
    tree.write(config)

    assert not invoke(global_settings)["changed"]
    assert invoke(global_settings, logging=True)["changed"]
    settings = section(firewall, "frr").find("config")
    assert settings.findtext("logging") == "on"
    assert settings.findtext("password") == ""
    assert not invoke(global_settings, logging=True)["changed"]
    apply.assert_called_once()
    reject(firewall, global_settings, "management password is required", enable=True)


def test_force_restart_and_check_mode(firewall):
    config, apply = firewall
    before = config.read_bytes()
    assert invoke(global_settings, password="initial-key", _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    invoke(global_settings, password="initial-key")
    apply.reset_mock()
    before = config.read_bytes()
    assert invoke(global_settings, service_force_restart=True, _ansible_check_mode=True)["changed"]
    apply.assert_not_called()
    assert invoke(global_settings, service_force_restart=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_called_once()
    assert '$_POST["service_force_restart"]' in apply.call_args.args[0]
    assert section(firewall, "frr").find("config/service_force_restart") is None


def test_saved_force_restart_button_is_kept(firewall):
    config, apply = firewall
    tree = ET.parse(config)
    settings = ET.SubElement(ET.SubElement(tree.find("installedpackages"), "frr"), "config")
    ET.SubElement(settings, "password")
    # The page saves the label of the button it was submitted with.
    ET.SubElement(settings, "service_force_restart").text = "Force Service Restart"
    tree.write(config)
    before = config.read_bytes()

    assert not invoke(global_settings)["changed"]
    assert not invoke(global_settings, service_force_restart=False)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    assert invoke(global_settings, logging=True)["changed"]
    assert section(firewall, "frr").findtext("config/service_force_restart") == "Force Service Restart"


def bgp_rows(firewall):
    return [(row.findtext("distributeroutevalue"), row.findtext("distributeroutemap")) for row in section(firewall, "frrbgp").findall("config/row")]


def test_bgp_settings_and_networks(firewall):
    args = dict(
        enable=True,
        adjacencylog=True,
        asnum=64512,
        routerid="192.0.2.1",
        timers_keepalive=10,
        timers_holdtime=30,
        timers_updatedelay=120,
        timers_peerwait=60,
        nodefipv4unicast=False,
        enablerpki=True,
        rpkipollingperiod=300,
        rpkiexpireinterval=600,
        rpkiretryinterval=7200,
        grstalepathtime=360,
        grrestarttimetime=120,
        grselectdefertime=1,
        grribstaletime=500,
        gsenable=True,
        shutdown=True,
        shutdownmessage="Maintenance window",
        redistributeconnected="ipv4",
        redistributekernel="REDISTRIBUTE",
        networks=[
            dict(distributeroutevalue="192.0.2.77/24"),
            dict(distributeroutevalue="2001:DB8::/32", distributeroutemap="REDISTRIBUTE"),
        ],
    )
    assert invoke(bgp, **args)["changed"]
    settings = section(firewall, "frrbgp").find("config")
    assert settings.findtext("enable") == "on"
    assert settings.findtext("gsenable") == "on"
    # A disabled checkbox is saved as an empty value, as the package page does.
    assert settings.find("nodefipv4unicast") is not None and settings.findtext("nodefipv4unicast") == ""
    assert settings.find("grglobaldisable") is None
    assert settings.findtext("asnum") == "64512"
    assert settings.findtext("timers_holdtime") == "30"
    assert settings.findtext("shutdownmessage") == "Maintenance window"
    assert settings.findtext("redistributeconnected") == "ipv4"
    assert settings.findtext("redistributestatic") == "no"
    assert settings.findtext("redistributekernel") == "REDISTRIBUTE"
    assert bgp_rows(firewall) == [("192.0.2.0/24", "none"), ("2001:db8::/32", "REDISTRIBUTE")]
    assert not invoke(bgp, **args)["changed"]
    firewall[1].assert_called_once()
    assert "frr_generate_config();" in firewall[1].call_args.args[0]

    result = invoke(bgp, adjacencylog=False, shutdown=False, shutdownmessage="", timers_keepalive=20)
    assert result["changed"]
    assert result["commands"] == ["update frr_bgp frr_bgp set adjacencylog=False, timers_keepalive='20', shutdown=False, shutdownmessage=''"]
    settings = section(firewall, "frrbgp").find("config")
    assert settings.find("adjacencylog") is not None and settings.findtext("adjacencylog") == ""
    assert settings.findtext("timers_holdtime") == "30"
    assert settings.findtext("enable") == "on"
    assert len(bgp_rows(firewall)) == 2
    reject(firewall, bgp, "must be set together", timers_holdtime="")
    reject(firewall, bgp, "cannot be greater", timers_updatedelay=30)
    assert invoke(bgp, timers_keepalive="", timers_holdtime="", timers_updatedelay="", timers_peerwait="")["changed"]
    assert invoke(bgp, networks=[dict(distributeroutevalue="198.51.100.0/24")])["changed"]
    assert bgp_rows(firewall) == [("198.51.100.0/24", "none")]
    assert invoke(bgp, networks=[])["changed"]
    assert bgp_rows(firewall) == []
    assert not invoke(bgp, networks=[])["changed"]
    reject(firewall, bgp, "asnum is required", asnum="")
    assert invoke(bgp, enable=False, asnum="")["changed"]
    reject(firewall, bgp, "asnum is required", enable=True)


def test_bgp_saved_by_the_package(firewall):
    config, apply = firewall
    saved = dict(
        enable="on",
        adjacencylog="on",
        asnum="64512",
        timers_holdtime="90",
        redistributeconnected="no",
        redistributestatic="no",
        redistributekernel="no",
        redistributeospf="no",
        redistributeospf6="no",
        redistributerip="no",
    )
    tree = ET.parse(config)
    settings = ET.SubElement(ET.SubElement(tree.find("installedpackages"), "frrbgp"), "config")
    # The package page saves every field, with empty values for unset fields and disabled checkboxes.
    for field in [name for name in bgp.FRR_BGP_ARGUMENT_SPEC if name != "networks"]:
        ET.SubElement(settings, field).text = saved.get(field, "")
    row = ET.SubElement(settings, "row")
    ET.SubElement(row, "distributeroutevalue").text = "192.0.2.0/24"
    ET.SubElement(row, "distributeroutemap").text = "none"
    tree.write(config)

    args = {field: value == "on" if bgp.FRR_BGP_ARGUMENT_SPEC[field]["type"] == "bool" else value for field, value in saved.items()}
    for field, spec in bgp.FRR_BGP_ARGUMENT_SPEC.items():
        if field not in saved and field not in ("networks", "timers_keepalive"):
            args[field] = False if spec["type"] == "bool" else ""
    # The saved hold time has no keepalive, so the package does not write it.
    del args["timers_holdtime"]
    args["networks"] = [dict(distributeroutevalue="192.0.2.0/24")]
    before = config.read_bytes()
    assert not invoke(bgp, **args)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    reject(firewall, bgp, "must be set together", timers_holdtime=90)
    reject(firewall, bgp, "must be set together", timers_keepalive="", timers_holdtime=90)
    assert invoke(bgp, timers_holdtime="", _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    result = invoke(bgp, timers_holdtime="")
    assert result["changed"]
    assert result["commands"] == ["update frr_bgp frr_bgp set timers_holdtime=''"]
    assert section(firewall, "frrbgp").findtext("config/timers_holdtime") == ""
    assert not invoke(bgp, timers_keepalive="", timers_holdtime="")["changed"]

    # The page saves the update delay without checking it.
    tree = ET.parse(config)
    tree.find("installedpackages/frrbgp/config/timers_updatedelay").text = "1.5"
    tree.write(config)
    reject(firewall, bgp, "timers_updatedelay must be an integer between 1 and 3600", timers_peerwait=1)
    assert invoke(bgp, timers_updatedelay=30, timers_peerwait=30)["changed"]


def test_bgp_asnum_leading_zeros(firewall):
    result = invoke(bgp, enable=True, asnum="064512")
    assert result["changed"]
    assert "asnum='64512'" in result["commands"][0]
    # FRR refuses "router bgp 064512".
    assert section(firewall, "frrbgp").findtext("config/asnum") == "64512"
    assert not invoke(bgp, asnum="64512")["changed"]
    assert not invoke(bgp, asnum="0064512")["changed"]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"enable": True}, "asnum is required"),
        ({"enable": True, "asnum": ""}, "asnum is required"),
        ({"asnum": 0}, "asnum must be an integer between 1 and 4294967295"),
        ({"asnum": 4294967296}, "asnum must be"),
        ({"asnum": "64512.1"}, "asnum must be"),
        ({"routerid": "2001:db8::1"}, "IPv4 address"),
        ({"timers_keepalive": 10}, "must be set together"),
        ({"timers_holdtime": 30}, "must be set together"),
        ({"timers_keepalive": 0, "timers_holdtime": 0}, "timers_keepalive must be an integer between 1 and 65535"),
        ({"timers_keepalive": 10, "timers_holdtime": 2}, "timers_holdtime must be an integer between 3 and 65535"),
        ({"timers_peerwait": 10}, "requires timers_updatedelay"),
        ({"timers_updatedelay": 10, "timers_peerwait": 20}, "cannot be greater"),
        ({"timers_updatedelay": 0}, "timers_updatedelay must be"),
        ({"timers_updatedelay": 3601}, "timers_updatedelay must be"),
        ({"grstalepathtime": 4096}, "grstalepathtime must be"),
        ({"grrestarttimetime": 0}, "grrestarttimetime must be"),
        ({"grselectdefertime": 0}, "grselectdefertime must be"),
        ({"grribstaletime": 3601}, "grribstaletime must be"),
        ({"rpkipollingperiod": 86401}, "rpkipollingperiod must be"),
        ({"rpkiexpireinterval": 599}, "rpkiexpireinterval must be"),
        ({"rpkiretryinterval": 7201}, "rpkiretryinterval must be"),
        ({"shutdownmessage": "two\nlines"}, "single line"),
        ({"redistributestatic": "none"}, "redistributestatic must be no, ipv4, ipv6, yes"),
        ({"redistributeospf": "MISSING"}, "redistributeospf must be no, ipv4, ipv6, yes, or an existing FRR route map"),
        ({"networks": [{"distributeroutevalue": "192.0.2.1"}]}, "CIDR"),
        ({"networks": [{"distributeroutevalue": "192.0.2.0/24", "distributeroutemap": "MISSING"}]}, "distributeroutemap"),
        (
            {"networks": [{"distributeroutevalue": "192.0.2.0/24"}, {"distributeroutevalue": "192.0.2.1/24"}]},
            "listed only once",
        ),
    ],
)
def test_bgp_validation(firewall, kwargs, message):
    reject(firewall, bgp, message, **kwargs)


def test_ospf_networks_and_redistribution(firewall):
    args = dict(
        enable=True,
        adjacencylog=True,
        defaultarea="0",
        spfdelay=60000,
        redistributekernel=True,
        redistributekernel_metric=10,
        redistributekernel_metrictype=2,
        redistributekernel_routemap="REDISTRIBUTE",
        redistributekernel_distlist="ROUTES",
        redistributedefaultroute_always=True,
        networks=[
            dict(routevalue="192.0.2.0/24"),
            dict(routevalue="198.51.100.0/24", routearea="0.0.0.1"),
        ],
    )
    assert invoke(ospf, **args)["changed"]
    settings = section(firewall, "frrospfd").find("config")
    assert settings.findtext("adjacencylog") == "on"
    assert settings.findtext("redistributekernel_routemap") == "REDISTRIBUTE"
    assert settings.findtext("redistributekernel_distlist") == "ROUTES"
    assert settings.findtext("redistributekernel_metric") == "10"
    assert settings.findtext("redistributekernel_metrictype") == "2"
    assert settings.findtext("redistributedefaultroute_always") == "on"
    assert [(row.findtext("routevalue"), row.findtext("routearea")) for row in settings.findall("row")] == [
        ("192.0.2.0/24", ""),
        ("198.51.100.0/24", "0.0.0.1"),
    ]
    assert not invoke(ospf, **args)["changed"]
    assert invoke(ospf, adjacencylog=False, routearea0="0.0.0.2")["changed"]
    settings = section(firewall, "frrospfd").find("config")
    assert settings.find("adjacencylog") is None
    assert [row.findtext("routearea") for row in settings.findall("row")] == [
        "0.0.0.2",
        "0.0.0.1",
    ]
    reject(firewall, ospf, "Use networks to remove networks", routevalue0="")
    assert invoke(ospf, networks=[dict(routevalue="198.51.100.0/24", routearea="0.0.0.1")])["changed"]
    assert section(firewall, "frrospfd").findtext("config/row/routevalue") == "198.51.100.0/24"
    assert invoke(ospf, networks=[])["changed"]
    assert not invoke(ospf, networks=[])["changed"]


def test_ospf_first_network_updates_only_supplied_fields(firewall):
    config, apply = firewall
    tree = ET.parse(config)
    settings = ET.SubElement(ET.SubElement(tree.find("installedpackages"), "frrospfd"), "config")
    first = ET.SubElement(settings, "row")
    ET.SubElement(first, "routevalue").text = "192.0.2.42/24"
    ET.SubElement(first, "routearea").text = "0.0.0.1"
    ET.SubElement(first, "extra").text = "saved value"
    later = ET.SubElement(settings, "row")
    ET.SubElement(later, "routevalue").text = "198.51.100.0/24"
    tree.write(config)

    before = config.read_bytes()
    assert not invoke(ospf)["changed"]
    assert invoke(ospf, routearea0="0.0.0.2", _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    assert invoke(ospf, routearea0="0.0.0.2")["changed"]
    first, later = section(firewall, "frrospfd").findall("config/row")
    assert first.findtext("routevalue") == "192.0.2.42/24"
    assert first.findtext("routearea") == "0.0.0.2"
    assert first.findtext("extra") == "saved value"
    assert later.findtext("routevalue") == "198.51.100.0/24"
    assert later.find("routearea") is None
    assert not invoke(ospf, routearea0="0.0.0.2")["changed"]
    apply.assert_called_once()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"defaultarea": "4294967296"}, "defaultarea"),
        ({"spfholdtime": "0.1"}, "spfholdtime"),
        ({"spfdelay": 60001}, "spfdelay"),
        ({"max_metric_shutdown": 4}, "max_metric_shutdown"),
        ({"redistributerip_metrictype": 3}, "redistributerip_metrictype"),
        ({"redistributestatic_metric": 16777215}, "redistributestatic_metric"),
        ({"redistributebgp_routemap": "MISSING"}, "redistributebgp_routemap"),
        ({"redistributekernel_distlist": "V6-ROUTES"}, "redistributekernel_distlist"),
        (
            {"networks": [{"routevalue": "2001:db8::/64", "routearea": "0"}]},
            "IPv4 CIDR",
        ),
        ({"networks": [{"routevalue": "192.0.2.0/24"}]}, "require defaultarea"),
    ],
)
def test_ospf_validation(firewall, kwargs, message):
    reject(firewall, ospf, message, **kwargs)


def test_area_summaries_and_removal(firewall):
    descr = "Branch's area"
    args = dict(
        descr=descr,
        area="12",
        type="stub",
        defaultcost=10,
        exportlist="ROUTES",
        filterlist_in="BRANCHES",
        rangesum=[
            dict(rangeprefix="10.0.0.0/16", rangenotadvertise=True),
            dict(rangeprefix="172.16.0.0/16", subprefix="172.17.0.0/16"),
            dict(rangeprefix="198.51.100.0/24", rangecost=20),
        ],
    )
    assert invoke(area, **args)["changed"]
    settings = section(firewall, "frrospfdareas").find("config")
    assert settings.findtext("exportlist") == "ROUTES"
    assert settings.findtext("filterlist_in") == "BRANCHES"
    rows = settings.findall("row")
    assert rows[0].findtext("rangenotadvertise") == "on"
    assert rows[1].findtext("subprefix") == "172.17.0.0/16"
    assert rows[2].findtext("rangecost") == "20"
    assert not invoke(area, **args)["changed"]
    reject(firewall, area, "already configured", descr="Duplicate", area="0.0.0.12")
    assert not invoke(area, descr=descr)["changed"]
    assert invoke(area, descr=descr, rangesum=[])["changed"]
    settings = section(firewall, "frrospfdareas").find("config")
    assert not settings.findall("row")
    assert settings.findtext("area") == "12"
    assert settings.findtext("type") == "stub"
    assert invoke(area, descr=descr, state="absent", _ansible_check_mode=True)["changed"]
    assert section(firewall, "frrospfdareas").find("config") is not None
    assert invoke(area, descr=descr, state="absent")["changed"]
    assert not invoke(area, descr=descr, state="absent")["changed"]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "area is required to create an OSPF area"),
        ({"area": ""}, "area must be"),
        ({"area": "2001:db8::1"}, "IPv4"),
        ({"area": "1", "defaultcost": -1}, "defaultcost"),
        ({"area": "1", "importlist": "V6-ROUTES"}, "importlist"),
        (
            {
                "area": "1",
                "rangesum": [
                    {
                        "rangeprefix": "192.0.2.0/24",
                        "rangecost": 0,
                        "rangenotadvertise": True,
                    }
                ],
            },
            "Only one",
        ),
        (
            {
                "area": "1",
                "rangesum": [{"rangeprefix": "192.0.2.0/24", "subprefix": "bad"}],
            },
            "subprefix",
        ),
    ],
)
def test_area_validation(firewall, kwargs, message):
    reject(firewall, area, message, descr="Branch", **kwargs)


def test_interface_update_and_delete(firewall):
    invoke(ospf, defaultarea="0")
    args = dict(
        descr="Transit",
        interface="Inside",
        networktype="point-to-point",
        passive=True,
        mtuignore=True,
        acceptfilter=True,
        authtype="digest",
        password="digest-key",
        metric=20,
        routerpriorityelections=0,
        hellointervalinseconds=5,
        deadtimer=20,
        bfdenable=True,
    )
    assert invoke(interface, **args)["changed"]
    saved = section(firewall, "frrospfdinterfaces").find("config")
    assert saved.findtext("interface") == "lan"
    assert saved.findtext("routerpriorityelections") == "0"
    assert saved.findtext("bfdenable") == "on"
    assert saved.findtext("password") == "digest-key"
    assert not invoke(interface, **args)["changed"]
    reject(firewall, ospf, "used by an OSPF interface", defaultarea="")
    reject(firewall, interface, "already configured", descr="Duplicate", interface="lan")
    reject(firewall, interface, "cannot be combined", descr="Transit", minimalhello=5)
    reject(
        firewall,
        interface,
        "simple authentication requires",
        descr="Transit",
        authtype="simple",
    )
    result = invoke(
        interface,
        descr="Transit",
        passive=False,
        minimalhello=5,
        deadtimer="",
        hellointervalinseconds="",
    )
    assert result["changed"]
    assert "digest-key" not in repr(result)
    saved = section(firewall, "frrospfdinterfaces").find("config")
    assert saved.find("passive") is None
    assert saved.findtext("interface") == "lan"
    assert saved.findtext("minimalhello") == "5"
    assert invoke(interface, descr="Transit", state="absent")["changed"]
    assert not invoke(interface, descr="Transit", state="absent")["changed"]


def test_loopback_openvpn_and_null_auth(firewall):
    invoke(ospf, defaultarea="0")
    args = dict(descr="Loopback", authtype="null")
    assert invoke(interface, **args)["changed"]
    assert not invoke(interface, **args)["changed"]
    saved = section(firewall, "frrospfdinterfaces").find("config")
    assert saved.findtext("interface") == "lo0"
    assert saved.findtext("authtype") == "null"
    assert saved.findtext("password")
    reject(firewall, interface, "password", descr="Loopback", authtype="digest")
    assert invoke(interface, descr="Loopback", authtype="")["changed"]
    assert section(firewall, "frrospfdinterfaces").findtext("config/password") == ""
    assert invoke(interface, descr="VPN", interface="ovpns3")["changed"]
    reject(
        firewall,
        interface,
        "Unknown FRR interface",
        descr="Disabled",
        interface="ovpnc1",
    )


def test_interface_keeps_omitted_authentication_fields(firewall):
    config, apply = firewall
    tree = ET.parse(config)
    settings = ET.SubElement(ET.SubElement(tree.find("installedpackages"), "frrospfdinterfaces"), "config")
    for name, value in dict(descr="Loopback", interface="lo0", authtype="null").items():
        ET.SubElement(settings, name).text = value
    tree.write(config)

    before = config.read_bytes()
    assert not invoke(interface, descr="Loopback")["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    assert invoke(interface, descr="Loopback", passive=True)["changed"]
    saved = section(firewall, "frrospfdinterfaces").find("config")
    assert saved.findtext("passive") == "on"
    assert saved.findtext("authtype") == "null"
    assert saved.find("password") is None
    assert not invoke(interface, descr="Loopback", passive=True)["changed"]
    apply.assert_called_once()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"interface": "wan"}, "interfacearea is required"),
        ({"interface": "wan", "interfacearea": "0", "metric": 0}, "metric"),
        (
            {"interface": "wan", "interfacearea": "0", "retransmitinterval": 2},
            "retransmitinterval",
        ),
        (
            {
                "interface": "wan",
                "interfacearea": "0",
                "authtype": "simple",
                "password": "ééééé",
            },
            "8 bytes",
        ),
        (
            {
                "interface": "wan",
                "interfacearea": "0",
                "authtype": "digest",
                "password": "secret\nline",
            },
            "single line",
        ),
    ],
)
def test_interface_validation(firewall, kwargs, message):
    reject(firewall, interface, message, descr="Uplink", **kwargs)


def add_package_entry(firewall, name, xml):
    tree = ET.parse(firewall[0])
    packages = tree.find("installedpackages")
    parent = packages.find(name)
    if parent is None:
        parent = ET.SubElement(packages, name)
    parent.append(ET.fromstring(xml))
    tree.write(firewall[0])


def prefix_list_entry(firewall, name):
    matches = [entry for entry in section(firewall, "frrglobalprefixes").findall("config") if entry.findtext("name") == name]
    assert len(matches) <= 1
    return matches[0] if matches else None


def prefix_list_rows(firewall, name):
    return [{child.tag: child.text or "" for child in row} for row in prefix_list_entry(firewall, name).findall("row")]


def test_prefix_list_entries_and_update(firewall):
    args = dict(
        name="SITE-ONLY",
        descr="Site networks",
        entries=[
            dict(seq=100, action="deny", any=True),
            dict(seq="010", action="permit", source="192.0.2.77/24", le=26),
            dict(seq=15, action="permit", source="198.51.100.0/24", ge=24, le=32),
        ],
    )
    result = invoke(prefix_list, **args)
    assert result["changed"]
    assert result["commands"] == ["create frr_prefix_list 'SITE-ONLY', iptype='IPv4', descr='Site networks'"]
    saved = prefix_list_entry(firewall, "SITE-ONLY")
    assert [child.tag for child in saved] == ["iptype", "name", "descr", "row", "row", "row"]
    assert prefix_list_rows(firewall, "SITE-ONLY") == [
        dict(seq="10", action="permit", source="192.0.2.0/24", ge="", le="26"),
        dict(seq="15", action="permit", source="198.51.100.0/24", ge="24", le="32"),
        dict(seq="100", action="deny", source="", any="ON", ge="", le=""),
    ]
    assert not invoke(prefix_list, **args)["changed"]
    firewall[1].assert_called_once()
    assert "frr_generate_config();" in firewall[1].call_args.args[0]

    assert invoke(prefix_list, name="SITE-ONLY", descr="")["changed"]
    assert prefix_list_entry(firewall, "SITE-ONLY").findtext("descr") == ""
    assert len(prefix_list_rows(firewall, "SITE-ONLY")) == 3
    assert invoke(prefix_list, name="SITE-ONLY", entries=[dict(seq=10, action="permit", any=True)])["changed"]
    assert prefix_list_rows(firewall, "SITE-ONLY") == [dict(seq="10", action="permit", source="", any="ON", ge="", le="")]
    assert invoke(prefix_list, name="SITE-ONLY", entries=[dict(seq=10, action="permit", source="192.0.2.0/24", any=False)])["changed"]
    assert prefix_list_rows(firewall, "SITE-ONLY") == [dict(seq="10", action="permit", source="192.0.2.0/24", ge="", le="")]

    reject(firewall, prefix_list, "requires entries", name="SITE-ONLY", iptype="IPv6")
    assert not invoke(prefix_list, name="SITE-ONLY", iptype="IPv4")["changed"]
    args = dict(name="SITE-ONLY", iptype="IPv6", entries=[dict(seq=5, action="permit", source="2001:DB8::/32", ge=40, le=48)])
    assert invoke(prefix_list, **args)["changed"]
    assert prefix_list_entry(firewall, "SITE-ONLY").findtext("iptype") == "IPv6"
    assert prefix_list_rows(firewall, "SITE-ONLY") == [dict(seq="5", action="permit", source="2001:db8::/32", ge="40", le="48")]
    assert not invoke(prefix_list, **args)["changed"]


def test_prefix_list_saved_by_the_package(firewall):
    add_package_entry(
        firewall,
        "frrglobalprefixes",
        "<config><iptype>IPv4</iptype><name>SITE</name><descr></descr>"
        "<row><seq>1</seq><action>permit</action><source>192.0.2.0/24</source><ge></ge><le>24</le></row>"
        "<row><seq>2</seq><action>deny</action><source></source><any>ON</any><ge></ge><le></le></row></config>",
    )
    args = dict(
        name="SITE",
        iptype="IPv4",
        descr="",
        entries=[
            dict(seq=1, action="permit", source="192.0.2.0/24", le=24),
            dict(seq=2, action="deny", any=True),
        ],
    )
    config, apply = firewall
    before = config.read_bytes()
    assert not invoke(prefix_list, **args)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    assert invoke(prefix_list, name="SITE", descr="Site", _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()


def test_prefix_list_removal(firewall):
    users = dict(
        PEER="BGP neighbor 192.0.2.252",
        MATCH="route map MAP",
        NEXTHOP="route map MAP",
        AREA="OSPF area Backbone",
        AREA6="OSPF6 area Backbone6",
        DEFAULT6="OSPF6 default area",
    )
    for name in ["UNUSED", *users]:
        assert invoke(prefix_list, name=name, entries=[dict(seq=10, action="permit", any=True)])["changed"]
    add_package_entry(
        firewall,
        "frrbgpneighbors",
        "<config><peer>192.0.2.252</peer><prefixfilter_in>none</prefixfilter_in><prefixfilter_out>PEER</prefixfilter_out></config>",
    )
    add_package_entry(firewall, "frrglobalroutemaps", "<config><name>MAP</name><prefix_match>MATCH</prefix_match><nexthop_pl>none</nexthop_pl></config>")
    add_package_entry(firewall, "frrglobalroutemaps", "<config><name>MAP</name><prefix_match>none</prefix_match><nexthop_pl>NEXTHOP</nexthop_pl></config>")
    add_package_entry(firewall, "frrospfdareas", "<config><descr>Backbone</descr><filterlist_in>AREA</filterlist_in></config>")
    add_package_entry(firewall, "frrospfd6areas", "<config><descr>Backbone6</descr><filterlist_out>AREA6</filterlist_out></config>")
    add_package_entry(firewall, "frrospf6d", "<config><filterlist_in>DEFAULT6</filterlist_in></config>")
    add_package_entry(firewall, "frrglobalroutemaps", "<config><name>MAP</name><prefix_match>MATCH</prefix_match><nexthop_pl>none</nexthop_pl></config>")
    with set_module_args(dict(name="MATCH", state="absent")), pytest.raises(AnsibleFailJson) as result:
        prefix_list.main()
    assert result.value.args[0]["msg"] == "Prefix list MATCH is in use by: route map MAP"
    for name, user in users.items():
        reject(firewall, prefix_list, f"in use by: {user}", name=name, state="absent")
        reject(firewall, prefix_list, f"in use by: {user}", name=name, state="absent", _ansible_check_mode=True)
    firewall[1].reset_mock()
    assert invoke(prefix_list, name="UNUSED", state="absent", _ansible_check_mode=True)["changed"]
    assert prefix_list_entry(firewall, "UNUSED") is not None
    firewall[1].assert_not_called()
    result = invoke(prefix_list, name="UNUSED", state="absent")
    assert result["changed"]
    assert result["commands"] == ["delete frr_prefix_list 'UNUSED'"]
    assert prefix_list_entry(firewall, "UNUSED") is None
    firewall[1].assert_called_once()
    assert not invoke(prefix_list, name="UNUSED", state="absent")["changed"]
    assert not invoke(prefix_list, name="MISSING.list", state="absent")["changed"]


def entry(**kwargs):
    return dict(dict(seq=10, action="permit", source="192.0.2.0/24"), **kwargs)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"name": "bad name", "state": "absent"}, "may only contain"),
        ({"name": "bad'name", "entries": [entry()]}, "may only contain"),
        ({"name": "ACCEPTFILTER6", "entries": [entry()]}, "reserved"),
        ({"name": "NEW"}, "entries is required"),
        ({"name": "NEW", "entries": []}, "at least one entry"),
        ({"name": "NEW", "descr": "two\nlines", "entries": [entry()]}, "single line"),
        ({"name": "NEW", "entries": [entry(seq="")]}, "seq must be"),
        ({"name": "NEW", "entries": [entry(seq=0)]}, "seq must be"),
        ({"name": "NEW", "entries": [entry(seq=4294967296)]}, "seq must be"),
        ({"name": "NEW", "entries": [entry(seq="1.5")]}, "seq must be"),
        ({"name": "NEW", "entries": [entry(), entry(seq="010", action="deny")]}, "seq 10 is used by more than one entry"),
        ({"name": "NEW", "entries": [entry(action="allow")]}, "action"),
        ({"name": "NEW", "entries": [entry(any=True)]}, "cannot be combined with any"),
        ({"name": "NEW", "entries": [entry(source=None, any=True, le=24)]}, "cannot be combined with any"),
        ({"name": "NEW", "entries": [entry(source=None)]}, "needs a source"),
        ({"name": "NEW", "entries": [entry(source="192.0.2.1")]}, "CIDR"),
        ({"name": "NEW", "entries": [entry(source="any")]}, "CIDR"),
        ({"name": "NEW", "entries": [entry(source="2001:db8::/32")]}, "IPv4 CIDR subnet to match iptype"),
        ({"name": "NEW", "iptype": "IPv6", "entries": [entry()]}, "IPv6 CIDR subnet to match iptype"),
        ({"name": "NEW", "entries": [entry(ge=33)]}, "ge must be an integer between 1 and 32"),
        ({"name": "NEW", "entries": [entry(ge=0)]}, "ge must be an integer between 1 and 32"),
        ({"name": "NEW", "iptype": "IPv6", "entries": [entry(source="2001:db8::/32", le=129)]}, "le must be an integer between 1 and 128"),
        ({"name": "NEW", "entries": [entry(ge=16)]}, "less than the prefix length"),
        ({"name": "NEW", "entries": [entry(le=23)]}, "less than the prefix length"),
        ({"name": "NEW", "entries": [entry(ge=24, le=24)]}, "differ by more than 1"),
        ({"name": "NEW", "entries": [entry(ge=24, le=25)]}, "differ by more than 1"),
        ({"name": "NEW", "entries": [entry(ge=28, le=26)]}, "differ by more than 1"),
        ({"name": "NEW", "entries": [entry(source="0.0.0.0/0", le=1)]}, "differ by more than 1"),
    ],
)
def test_prefix_list_validation(firewall, kwargs, message):
    reject(firewall, prefix_list, message, **kwargs)


def test_frr_package_required(firewall):
    config = firewall[0]
    tree = ET.parse(config)
    packages = tree.find("installedpackages")
    packages.remove(packages.find("package"))
    tree.write(config)
    reject(firewall, global_settings, "Unable to find package FRR", password="initial-key")


def test_apply_failure_reports_saved_change(firewall):
    apply = firewall[1]
    apply.return_value = (1, "", "FRR apply failed")
    with (
        set_module_args({"defaultarea": "0"}),
        pytest.raises(AnsibleFailJson) as result,
    ):
        ospf.main()
    failure = result.value.args[0]
    assert failure["changed"]
    assert failure["rc"] == 1
    assert failure["stderr"] == "FRR apply failed"
    assert section(firewall, "frrospfd").findtext("config/defaultarea") == "0"
