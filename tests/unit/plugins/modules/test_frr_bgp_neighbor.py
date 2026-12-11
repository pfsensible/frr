# Copyright: (c) 2026, Romain Tiennot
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
    pfsense_frr_bgp_neighbor as neighbor,
)

ARGUMENTS = neighbor.FRR_BGP_NEIGHBOR_ARGUMENT_SPEC
FIELDS = [name for name in ARGUMENTS if name != "state"]
BOOLEANS = [name for name in FIELDS if ARGUMENTS[name]["type"] == "bool"]
HIDDEN = "VALUE_SPECIFIED_IN_NO_LOG_PARAMETER"


@pytest.fixture
def firewall(tmp_path):
    config = tmp_path / "config.xml"
    config.write_bytes(Path(__file__).with_name("fixtures").joinpath("frr_bgp_neighbor.xml").read_bytes())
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
        apply = stack.enter_context(patch.object(PFSenseModule, "phpshell", return_value=(0, "", "")))
        yield config, apply


def invoke(**kwargs):
    with set_module_args(kwargs), pytest.raises(AnsibleExitJson) as result:
        neighbor.main()
    return result.value.args[0]


def reject(firewall, message, **kwargs):
    config, apply = firewall
    before = config.read_bytes()
    apply_count = apply.call_count
    with set_module_args(kwargs), pytest.raises(AnsibleFailJson) as result:
        neighbor.main()
    assert message in result.value.args[0]["msg"]
    assert config.read_bytes() == before
    assert apply.call_count == apply_count


def entries(firewall):
    return ET.parse(firewall[0]).findall("installedpackages/frrbgpneighbors/config")


def entry(firewall, peer):
    matches = [item for item in entries(firewall) if item.findtext("peer") == peer]
    assert len(matches) <= 1
    return matches[0] if matches else None


def test_page_saved_neighbor_is_kept(firewall):
    config, apply = firewall
    before = config.read_bytes()
    args = {name: False for name in BOOLEANS}
    args.update(
        peer="192.0.2.253",
        descr="Tunnel 1",
        peergroup="none",
        password_type="none",
        asnum="64512",
        updatesource_type="ipv4",
        updatesource="default",
        defaultoriginate="no",
        defaultoriginateroutemap="none",
        sendcommunity="disabled",
        nexthopself="disabled",
        timers_keepalive="",
        timers_holdtime="",
        distribute_in="none",
        prefixfilter_in="any",
        prefixfilter_out="SITE-OUT",
        routemap_in="none",
        bfd_peer="",
        grmode="default",
        allowasin="disabled",
        capability_orf="disabled",
        ebgpmultihop="",
    )
    assert not invoke(**args)["changed"]
    assert not invoke(password="", **args)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()


def test_new_neighbor_uses_page_defaults(firewall):
    args = dict(peer="198.51.100.1", descr="Tunnel 2", asnum=64512, prefixfilter_in="any", prefixfilter_out="SITE-OUT")
    result = invoke(**args)
    assert result["changed"]
    assert result["commands"] == ["create frr_bgp_neighbor '198.51.100.1', descr='Tunnel 2', asnum='64512', prefixfilter_in='any', prefixfilter_out='SITE-OUT'"]
    saved = entry(firewall, "198.51.100.1")
    assert [child.tag for child in saved] == FIELDS
    reference = entry(firewall, "192.0.2.253")
    for name in FIELDS:
        if name not in ("peer", "descr"):
            assert saved.findtext(name) == reference.findtext(name), name
    assert result["diff"]["after"]["sendcommunity"] == "disabled"
    assert not invoke(**args)["changed"]
    firewall[1].assert_called_once()
    assert "frr_generate_config();" in firewall[1].call_args.args[0]


def test_options_are_saved_as_the_page_saves_them(firewall):
    args = {name: True for name in BOOLEANS if name != "maximumprefix_warnonly"}
    args.update(
        peer="2001:db8::2",
        asnum="external",
        shutdownmessage="Maintenance",
        shutdownautortt=100,
        shutdownautokeepalive=3,
        updatesource_type="ipv6",
        updatesource="IPv6 alias",
        defaultoriginate="ipv6",
        defaultoriginateroutemap="FROM-PEER",
        sendcommunity="both",
        nexthopself="force",
        timers_keepalive=10,
        timers_holdtime=30,
        timers_connect=5,
        distribute_in="SOURCES",
        distribute_out="SOURCES",
        prefixfilter_in="SITE6-OUT",
        prefixfilter_out="SITE6-OUT",
        aspathfilter_in="CUSTOMERS",
        aspathfilter_out="CUSTOMERS",
        routemap_in="FROM-PEER",
        routemap_out="NEXT-HOP",
        unsuppressmap="FROM-PEER",
        bfd_peer="192.0.2.250",
        grmode="helper",
        weight=100,
        advertisementinterval=5,
        allowasin=3,
        capability_orf="both",
        ebgpmultihop=0,
        localas_num=64600,
        maximumprefix_num=1000,
        maximumprefix_threshold=80,
        maximumprefix_restart=30,
        maximumprefixout_num=10,
    )
    result = invoke(**args)
    assert result["changed"]
    assert "shutdown=True" in result["commands"][0] and "solo=True" in result["commands"][0]
    saved = entry(firewall, "2001:db8::2")
    assert [child.tag for child in saved] == FIELDS
    for name in BOOLEANS:
        assert saved.findtext(name) == ("" if name == "maximumprefix_warnonly" else "on"), name
    assert saved.findtext("updatesource") == "_vipdef456|2001:db8::10"
    assert saved.findtext("allowasin") == "3"
    assert saved.findtext("ebgpmultihop") == "0"
    assert saved.findtext("weight") == "100"
    assert not invoke(**args)["changed"]
    result = invoke(peer="2001:db8::2", solo=False, bfdenable=False, maximumprefix_restart="", maximumprefix_warnonly=True)
    assert result["changed"]
    assert result["commands"] == [
        "update frr_bgp_neighbor '2001:db8::2' set bfdenable=False, maximumprefix_warnonly=True, maximumprefix_restart='', solo=False"
    ]
    saved = entry(firewall, "2001:db8::2")
    assert saved.find("solo") is not None and saved.findtext("solo") == ""
    assert saved.findtext("maximumprefix_warnonly") == "on"


def test_password_is_hidden_and_kept(firewall):
    result = invoke(peer="198.51.100.1", asnum=64512, password="first-test-key", password_type="both", _ansible_diff=True)
    assert result["changed"]
    assert "first-test-key" not in repr(result)
    assert f"password='{HIDDEN}'" in result["commands"][0]
    assert result["diff"]["after"]["password"] == HIDDEN
    assert entry(firewall, "198.51.100.1").findtext("password") == "first-test-key"
    assert not invoke(peer="198.51.100.1", password_type="both")["changed"]
    assert not invoke(peer="198.51.100.1", password="first-test-key")["changed"]
    assert entry(firewall, "198.51.100.1").findtext("password") == "first-test-key"
    result = invoke(peer="198.51.100.1", password="second-test-key", _ansible_diff=True)
    assert result["changed"]
    assert "first-test-key" not in repr(result) and "second-test-key" not in repr(result)
    assert result["diff"]["before"]["password"] == HIDDEN and result["diff"]["after"]["password"] == HIDDEN
    assert result["commands"] == [f"update frr_bgp_neighbor '198.51.100.1' set password='{HIDDEN}'"]
    assert entry(firewall, "198.51.100.1").findtext("password") == "second-test-key"
    assert invoke(peer="198.51.100.1", password="", password_type="none")["changed"]
    assert entry(firewall, "198.51.100.1").findtext("password") == ""
    invoke(peer="SPARE", asnum=64513, password="group-test-key-2", password_type="frr")
    result = invoke(peer="SPARE", state="absent", _ansible_diff=True)
    assert result["changed"] and result["diff"]["before"]["password"] == HIDDEN
    assert "group-test-key-2" not in repr(result)


def test_peer_matching(firewall):
    assert not invoke(peer="2001:DB8:0::1", descr="IPv6 peer")["changed"]
    assert invoke(peer="2001:DB8::1", descr="Renamed")["changed"]
    assert entry(firewall, "2001:db8::1").findtext("descr") == "Renamed"
    assert invoke(peer="2001:DB8::3", asnum=64514)["changed"]
    assert entry(firewall, "2001:db8::3") is not None
    config = firewall[0]
    tree = ET.parse(config)
    ET.SubElement(ET.SubElement(tree.find("installedpackages/frrbgpneighbors"), "config"), "peer").text = "2001:0db8::5"
    tree.write(config)
    # The saved form is kept, since routes and route maps refer to it.
    assert invoke(peer="2001:db8::5", asnum=64515)["changed"]
    assert entry(firewall, "2001:0db8::5").findtext("asnum") == "64515"
    assert entry(firewall, "2001:db8::5") is None


def test_peer_groups(firewall):
    assert invoke(peer="CORE", asnum="internal", descr="Core routers")["changed"]
    assert entry(firewall, "CORE").findtext("peergroup") == "none"
    assert invoke(peer="198.51.100.1", asnum="internal", peergroup="CORE")["changed"]
    assert entry(firewall, "198.51.100.1").findtext("peergroup") == "CORE"
    reject(firewall, "Only a neighbor defined by an IP address", peer="CORE", peergroup="BRANCHES")
    reject(firewall, "peergroup must name an existing peer group", peer="198.51.100.1", peergroup="MISSING")
    reject(firewall, "peergroup must name an existing peer group", peer="198.51.100.1", peergroup="192.0.2.253")
    reject(firewall, "used by the peer group members 198.51.100.1", peer="CORE", state="absent")
    assert invoke(peer="198.51.100.1", peergroup="none")["changed"]
    assert invoke(peer="CORE", state="absent")["changed"]
    assert entry(firewall, "CORE") is None


@pytest.mark.parametrize(
    ("value", "stored"),
    [
        ("default", "default"),
        ("wan", "wan"),
        ("Inside", "lan"),
        ("ovpns3", "ovpns3"),
        ("192.0.2.10", "_vipabc123|192.0.2.10"),
        ("Routing VIP", "_vipabc123|192.0.2.10"),
        ("_vipabc123", "_vipabc123|192.0.2.10"),
        ("_vipabc123|192.0.2.10", "_vipabc123|192.0.2.10"),
        ("2001:db8::10", "_vipdef456|2001:db8::10"),
        ("2001:0DB8:0:0::10", "_vipdef456|2001:db8::10"),
    ],
)
def test_update_source(firewall, value, stored):
    assert invoke(peer="198.51.100.1", asnum=64512, updatesource=value)["changed"]
    assert entry(firewall, "198.51.100.1").findtext("updatesource") == stored
    assert not invoke(peer="198.51.100.1", updatesource=value)["changed"]


@pytest.mark.parametrize("value", ["Spare", "opt1", "ovpnc1", "ovpns4", "198.51.100.12", "Proxy ARP", "lo0", "none"])
def test_update_source_must_be_offered_by_the_page(firewall, value):
    reject(firewall, "updatesource must be", peer="198.51.100.1", asnum=64512, updatesource=value)


def test_removal(firewall):
    reject(firewall, "used by an FRR route", peer="192.0.2.253", state="absent")
    reject(firewall, "used by the route maps NEXT-HOP", peer="192.0.2.252", state="absent")
    reject(firewall, "used by the peer group members 192.0.2.252", peer="BRANCHES", state="absent")
    config, apply = firewall
    before = config.read_bytes()
    result = invoke(peer="2001:db8::1", state="absent", _ansible_check_mode=True)
    assert result["changed"]
    assert result["commands"] == ["delete frr_bgp_neighbor '2001:db8::1'"]
    assert config.read_bytes() == before
    apply.assert_not_called()
    assert invoke(peer="2001:DB8::1", state="absent")["changed"]
    assert entry(firewall, "2001:db8::1") is None
    apply.assert_called_once()
    assert not invoke(peer="2001:db8::1", state="absent")["changed"]


def test_check_mode(firewall):
    config, apply = firewall
    before = config.read_bytes()
    assert invoke(peer="198.51.100.1", asnum=64512, _ansible_check_mode=True)["changed"]
    assert invoke(peer="192.0.2.253", weight=100, _ansible_check_mode=True)["changed"]
    assert config.read_bytes() == before
    apply.assert_not_called()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"asnum": None}, "asnum is required"),
        ({"asnum": ""}, "asnum is required"),
        ({"asnum": "0"}, "asnum"),
        ({"asnum": "4294967296"}, "asnum"),
        ({"asnum": "AS64512"}, "asnum"),
        ({"peer": "bad peer"}, "peer must be"),
        ({"peer": "group."}, "peer must be"),
        ({"peer": "none"}, "peer must be"),
        ({"peer": "-group"}, "peer must be"),
        ({"timers_keepalive": 10}, "must be set together"),
        ({"timers_holdtime": 30}, "must be set together"),
        ({"timers_keepalive": 10, "timers_holdtime": 2}, "timers_holdtime must be an integer between 3 and 65535"),
        ({"timers_keepalive": 10, "timers_holdtime": 0}, "timers_holdtime must be an integer between 3 and 65535"),
        ({"timers_keepalive": 10, "timers_holdtime": 65536}, "timers_holdtime"),
        ({"timers_keepalive": 0, "timers_holdtime": 30}, "timers_keepalive must be an integer between 1 and 65535"),
        ({"timers_keepalive": 65536, "timers_holdtime": 30}, "timers_keepalive"),
        ({"shutdownautortt": 0}, "shutdownautortt"),
        ({"shutdownautokeepalive": 256}, "shutdownautokeepalive"),
        ({"timers_connect": 0}, "timers_connect"),
        ({"weight": 0}, "weight must be an integer between 1 and 65535"),
        ({"weight": 65536}, "weight"),
        ({"advertisementinterval": 0}, "advertisementinterval must be an integer between 1 and 600"),
        ({"advertisementinterval": 601}, "advertisementinterval"),
        ({"ttlsecurityhops": 255}, "ttlsecurityhops"),
        ({"ebgpmultihop": 256}, "ebgpmultihop"),
        ({"localas_num": 0}, "localas_num"),
        ({"maximumprefix_num": 0}, "maximumprefix_num"),
        ({"maximumprefix_threshold": 101}, "maximumprefix_threshold"),
        ({"maximumprefix_restart": 0}, "maximumprefix_restart"),
        ({"maximumprefixout_num": 4294967296}, "maximumprefixout_num"),
        ({"ttlsecurityhops": 2, "ebgpmultihop": 2}, "mutually exclusive"),
        ({"maximumprefix_num": 10, "maximumprefix_warnonly": True, "maximumprefix_restart": 5}, "mutually exclusive"),
        ({"prefixfilter_in": "MISSING"}, "prefixfilter_in"),
        ({"prefixfilter_out": ""}, "prefixfilter_out"),
        ({"distribute_in": "MISSING"}, "distribute_in"),
        ({"aspathfilter_out": "MISSING"}, "aspathfilter_out"),
        ({"routemap_out": "MISSING"}, "routemap_out"),
        ({"unsuppressmap": "SOURCES"}, "unsuppressmap"),
        ({"defaultoriginateroutemap": "MISSING"}, "defaultoriginateroutemap"),
        ({"bfd_peer": "192.0.2.99"}, "bfd_peer"),
        ({"descr": "Tunnel\n2"}, "single line"),
        ({"shutdownmessage": "Down\r"}, "single line"),
        ({"password": "test\nkey", "password_type": "frr"}, "single line"),
        ({"password": "test key", "password_type": "frr"}, "cannot contain spaces"),
        ({"password": "test key", "password_type": "both-bidir"}, "cannot contain spaces"),
        ({"password": 'test"key', "password_type": "setkey"}, "double quote"),
        ({"password": 'test"key', "password_type": "both-bidir"}, "double quote"),
    ],
)
def test_validation(firewall, kwargs, message):
    args = dict(peer="198.51.100.1", asnum="64512")
    args.update(kwargs)
    reject(firewall, message, **{name: value for name, value in args.items() if value is not None})


def test_combinations_checked_against_saved_values(firewall):
    assert invoke(peer="192.0.2.253", timers_keepalive=10, timers_holdtime=30, ttlsecurityhops=1)["changed"]
    reject(firewall, "must be set together", peer="192.0.2.253", timers_keepalive="")
    reject(firewall, "mutually exclusive", peer="192.0.2.253", ebgpmultihop=2)
    assert invoke(peer="192.0.2.253", timers_keepalive="", timers_holdtime="", ttlsecurityhops="", ebgpmultihop=2)["changed"]
    # FRR reads the password as one word, so a double quote is fine without setkey.
    assert invoke(peer="192.0.2.253", password='test"key', password_type="frr")["changed"]
    reject(firewall, "double quote", peer="192.0.2.253", password_type="setkey-bidir")
    reject(firewall, "asnum is required", peer="192.0.2.253", asnum="")
    # setkey reads the password between double quotes, so a space is fine without FRR.
    assert invoke(peer="192.0.2.253", password="test key", password_type="setkey")["changed"]
    reject(firewall, "cannot contain spaces", peer="192.0.2.253", password_type="both")


def test_saved_zero_timer_is_refused_with_its_pair(firewall):
    # The page can save a timer of 0, which the package writes as no timers line or an incomplete one.
    config = firewall[0]
    tree = ET.parse(config)
    saved = [item for item in tree.findall("installedpackages/frrbgpneighbors/config") if item.findtext("peer") == "192.0.2.253"][0]
    saved.find("timers_keepalive").text = "10"
    saved.find("timers_holdtime").text = "0"
    tree.write(config)
    assert invoke(peer="192.0.2.253", descr="Tunnel one")["changed"]
    reject(firewall, "timers_holdtime must be an integer between 3 and 65535", peer="192.0.2.253", timers_keepalive="20")
    assert invoke(peer="192.0.2.253", timers_keepalive="20", timers_holdtime="60")["changed"]


def test_setkey_uses_the_peer_group_password(firewall):
    # setkey ignores peer groups themselves, so their own password type does not matter.
    assert invoke(peer="SPARE", asnum=64513, password='group"key', password_type="setkey")["changed"]
    assert invoke(peer="BRANCHES", password='group"key')["changed"]
    # A member without its own password uses the password of its group.
    reject(firewall, "double quote", peer="192.0.2.252", password_type="setkey")
    reject(firewall, "double quote", peer="198.51.100.1", asnum=64513, peergroup="BRANCHES", password_type="both")
    assert invoke(peer="192.0.2.252", password="member-test-key", password_type="setkey")["changed"]
    assert invoke(peer="BRANCHES", password='other"key')["changed"]
    reject(firewall, "double quote", peer="192.0.2.252", password="")
    assert invoke(peer="BRANCHES", password="group-test-key")["changed"]
    assert invoke(peer="192.0.2.252", password="")["changed"]
    reject(firewall, "double quote", peer="BRANCHES", password='bad"key')
    assert invoke(peer="192.0.2.252", peergroup="none")["changed"]
    assert invoke(peer="BRANCHES", password='bad"key')["changed"]
    reject(firewall, "double quote", peer="192.0.2.252", peergroup="BRANCHES")
    # A password saved by the page on another neighbor does not block this one.
    config = firewall[0]
    tree = ET.parse(config)
    saved = [item for item in tree.findall("installedpackages/frrbgpneighbors/config") if item.findtext("peer") == "2001:db8::1"][0]
    saved.find("password_type").text = "setkey"
    ET.SubElement(saved, "password").text = 'page"key'
    tree.write(config)
    assert invoke(peer="198.51.100.1", asnum=64513, password="new-test-key", password_type="setkey")["changed"]


def test_saved_combination_left_alone_by_unrelated_change(firewall):
    # The page does not check its fields, so it can save values that the module refuses.
    config = firewall[0]
    tree = ET.parse(config)
    saved = [item for item in tree.findall("installedpackages/frrbgpneighbors/config") if item.findtext("peer") == "192.0.2.253"][0]
    saved.find("timers_keepalive").text = "10"
    saved.find("ttlsecurityhops").text = "2"
    saved.find("ebgpmultihop").text = "2"
    tree.write(config)
    assert invoke(peer="192.0.2.253", descr="Tunnel one")["changed"]
    reject(firewall, "must be set together", peer="192.0.2.253", timers_keepalive="20")


def test_frr_package_required(firewall):
    config = firewall[0]
    tree = ET.parse(config)
    packages = tree.find("installedpackages")
    packages.remove(packages.find("package"))
    tree.write(config)
    reject(firewall, "Unable to find package FRR", peer="198.51.100.1", asnum="64512")


def test_apply_failure_reports_saved_change(firewall):
    firewall[1].return_value = (1, "", "FRR apply failed")
    with set_module_args({"peer": "198.51.100.1", "asnum": "64512"}), pytest.raises(AnsibleFailJson) as result:
        neighbor.main()
    failure = result.value.args[0]
    assert failure["changed"]
    assert failure["stderr"] == "FRR apply failed"
    assert entry(firewall, "198.51.100.1").findtext("asnum") == "64512"
