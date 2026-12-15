# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import re
from ipaddress import IPv4Address, ip_address, ip_network

from ansible_collections.pfsensible.core.plugins.module_utils.module_base import (
    PFSenseModuleBase,
)
from ansible_collections.pfsensible.core.plugins.module_utils.module_config_base import (
    PFSenseModuleConfigBase,
)

FRR_UPDATE = 'require_once("/usr/local/pkg/frr.inc");\nfrr_generate_config();'
AREA_TYPES = ["none", "stub", "nosum", "nssa", "nssanosum"]


def integer(value, minimum, maximum, field):
    """Validate a GUI numeric field, where an empty string clears the setting."""
    if value != "" and (
        not re.fullmatch(r"[0-9]+", value) or len(value.lstrip("0")) > len(str(maximum)) or not minimum <= int(value.lstrip("0") or "0") <= maximum
    ):
        raise ValueError(f"{field} must be an integer between {minimum} and {maximum}")


def ipv4(value, field):
    if value:
        try:
            IPv4Address(value)
        except ValueError:
            raise ValueError(f"{field} must be an IPv4 address") from None


def area_id(value, field):
    if re.fullmatch(r"[0-9]+", value):
        integer(value, 0, 4294967295, field)
    else:
        ipv4(value, field)


def area_number(value):
    if "." in value:
        return int(IPv4Address(value))
    return int(value.lstrip("0") or "0")


def subnet(value, field, version=None):
    try:
        slash, prefix = value.partition("/")[1:]
        if slash and re.fullmatch(r"[0-9]{1,3}", prefix) and "%" not in value:
            network = ip_network(value, strict=False)
            if version is None or network.version == version:
                return network
    except ValueError:
        pass
    family = "IPv4 " if version == 4 else ""
    raise ValueError(f"{field} must be an {family}CIDR subnet")


def one_line(value, field):
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"{field} must be a single line without control characters")


def check_fields(params, ranges):
    for name, (minimum, maximum) in ranges.items():
        if params.get(name) is not None:
            integer(params[name], minimum, maximum, name)


def configured_name(pfsense, value, section, field, ipv4_only=False):
    if value == "none":
        return
    if not re.fullmatch(r"\S+", value) or not any(
        entry.findtext("name") == value and (not ipv4_only or entry.findtext("iptype", "").lower() == "ipv4")
        for entry in pfsense.root.findall(f"installedpackages/{section}/config")
    ):
        raise ValueError(f"{field} must name an existing FRR entry or be 'none'")


def interface_id(pfsense, value):
    if value == "lo0":
        return value
    match = re.fullmatch(r"ovpn([sc])([0-9]+)", value)
    if match:
        mode = "server" if match[1] == "s" else "client"
        for entry in pfsense.root.findall(f"openvpn/openvpn-{mode}"):
            if entry.findtext("vpnid") == match[2] and entry.find("disable") is None:
                return value
    if pfsense.interfaces is not None:
        interface = pfsense.parse_interface(value, fail=False, with_virtual=False)
        if interface is not None and pfsense.is_interface_port(interface):
            return interface
    raise ValueError(f"Unknown FRR interface '{value}'")


def peer_address(value):
    try:
        return ip_address(value)
    except ValueError:
        return None


def route_target(pfsense, value, network, gateways):
    if value == "none":
        return value
    kind, separator, target = value.partition("|")
    if separator and target:
        if kind == "if":
            return f"if|{interface_id(pfsense, target)}"
        protocol = "inet" if network.version == 4 else "inet6"
        if kind == "gw" and gateways.get(target) == protocol:
            return value
        if kind == "bgp":
            address = peer_address(target)
            if address is not None and address.version == network.version:
                peers = {entry.findtext("peer", "") for entry in pfsense.root.findall("installedpackages/frrbgpneighbors/config")}
                if target in peers:
                    return value
                matches = [peer for peer in peers if peer_address(peer) == address]
                if len(matches) == 1:
                    return f"bgp|{matches[0]}"
                if matches:
                    raise ValueError("routetarget matches multiple FRR BGP neighbors")
    raise ValueError("routetarget must be 'none' or select an existing interface, gateway, or BGP neighbor of the appropriate address family")


def xml_rows(config):
    rows = config.get("row")
    if isinstance(rows, list):
        return [row if isinstance(row, dict) else {} for row in rows]
    return [rows] if isinstance(rows, dict) else []


class FrrApplyMixin:
    def _update(self):
        return self._apply_frr(FRR_UPDATE)

    def _apply_frr(self, command):
        rc, stdout, stderr = self.pfsense.phpshell(command)
        if rc:
            self.module.fail_json(
                msg="Could not apply the FRR configuration",
                changed=self.result["changed"],
                rc=rc,
                stdout=stdout,
                stderr=stderr,
            )
        return rc, stdout, stderr


class FrrConfigModule(FrrApplyMixin, PFSenseModuleConfigBase):
    """Update singleton settings while keeping module controls out of XML."""

    module_controls = ()

    def _params_to_obj(self):
        params = self.params
        self.params = {name: value for name, value in params.items() if name not in self.module_controls}
        try:
            obj = super()._params_to_obj()
        finally:
            self.params = params
        if not self.elements:
            # pfsensible.core 0.7.2 did not seed defaults for singleton nodes.
            obj = dict(self.create_default, **obj)
        return obj

    def _get_params_to_remove(self):
        # A control is not a saved field: a false one must not remove a field
        # of the same name that the page saved, such as the label of the
        # "Force Service Restart" button.
        return [name for name in super()._get_params_to_remove() if name not in self.module_controls]

    def _copy_and_update_target(self):
        # Validation uses the effective configuration. Write only the fields
        # that differ, so untouched XML does not round-trip through a dict.
        obj = self.obj
        before = self.pfsense.element_to_dict(self.target_elt)
        self.obj = {name: value for name, value in obj.items() if name not in before or before[name] != value}
        try:
            return super()._copy_and_update_target()
        finally:
            self.obj = obj


class FrrEntryModule(FrrApplyMixin, PFSenseModuleBase):
    """Find list entries by literal description, including descriptions with quotes."""

    def _find_target(self):
        matches = [entry for entry in self.elements if entry.findtext("descr") == self.obj["descr"]]
        if len(matches) > 1:
            self.module.fail_json(msg="Multiple entries have the requested description")
        return matches[0] if matches else None

    def _validate_params(self):
        super()._validate_params()
        try:
            one_line(self.params["descr"], "descr")
            if not self.params["descr"].strip():
                raise ValueError("descr must not be blank")
        except ValueError as error:
            self.module.fail_json(msg=str(error))


class FrrPasswordMixin:
    """Keep previous and current passwords out of module output."""

    def format_cli_field(self, after, field, *args, **kwargs):
        if field == "password":
            after = {field: "VALUE_SPECIFIED_IN_NO_LOG_PARAMETER"} if field in after else {}
        return super().format_cli_field(after, field, *args, **kwargs)

    def _run_post(self):
        super()._run_post()
        for side in ("before", "after"):
            if self.diff[side].get("password"):
                self.diff[side] = dict(self.diff[side], password="VALUE_SPECIFIED_IN_NO_LOG_PARAMETER")
