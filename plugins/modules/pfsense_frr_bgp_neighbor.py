#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Romain Tiennot
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: pfsense_frr_bgp_neighbor
short_description: Manage pfSense FRR BGP neighbors and peer groups
version_added: 0.2.0
description:
  - Manage the entries of the pfSense FRR BGP Neighbors page, which holds both neighbors and peer groups.
  - Omitted configuration options preserve their saved values. A new entry gets the defaults of the page.
  - Options set to false are saved as empty values, as the page saves unchecked boxes.
requirements:
  - pfSense with the pfSense-pkg-frr package installed
attributes:
  check_mode:
    description: Predict configuration changes without saving or applying them.
    support: full
  diff_mode:
    description: Return the configuration before and after the requested change.
    support: full
options:
  peer:
    description:
      - IP address of the neighbor, or name of the peer group. It identifies the entry.
      - An address matches a saved entry that writes the same address in another form.
    required: true
    type: str
  state:
    description:
      - Whether the entry should exist. An entry used by a peer group member, an FRR route, or a route map cannot be
        removed.
    type: str
    default: present
    choices:
      - present
      - absent
  descr:
    description:
      - Description. FRR uses its first 80 characters.
    type: str
  peergroup:
    description:
      - Existing peer group of a neighbor defined by an IP address, or C(none).
    type: str
  password:
    description:
      - Password for the neighbor, used as O(password_type) selects. Use an empty string to remove it.
      - Omitting it keeps the saved password. The password is hidden in the commands and the diff.
      - A password that FRR uses cannot contain spaces, since FRR reads it as one word.
      - A password that setkey uses cannot contain a double quote. A neighbor without a password uses the one of its
        peer group.
    type: str
  password_type:
    description:
      - Where the password is used. C(frr) sets it in FRR, C(setkey) adds a TCP MD5 security association, C(both)
        does both. The C(-bidir) variants add the security association in both directions.
    type: str
    choices:
      - none
      - both
      - both-bidir
      - frr
      - setkey
      - setkey-bidir
  shutdown:
    description:
      - Shut the neighbor down administratively.
    type: bool
  shutdownmessage:
    description:
      - Message sent with the administrative shutdown.
    type: str
  shutdownautortt:
    description:
      - Round-trip time in milliseconds, from 1 to 65535, above which the neighbor is shut down. Use an empty string
        to disable it.
    type: str
  shutdownautokeepalive:
    description:
      - Number of keepalive messages, from 1 to 255, that must exceed O(shutdownautortt). FRR counts 1 when empty.
    type: str
  asnum:
    description:
      - Remote AS, an integer from 1 to 4294967295, C(internal), or C(external). Required for a new entry, as on the
        page.
    type: str
  updatesource_type:
    description:
      - Address family of the update source address.
    type: str
    choices:
      - ipv4
      - ipv6
  updatesource:
    description:
      - Source of the BGP updates. Use C(default), an enabled interface name or description, an enabled OpenVPN
        interface such as C(ovpns1), or a CARP or IP alias virtual IP given by address, description, or C(_vip)
        ID.
    type: str
  bothaf:
    description:
      - Activate the neighbor in both the IPv4 and IPv6 unicast address families.
    type: bool
  defaultoriginate:
    description:
      - Address families in which a default route is originated to the neighbor.
    type: str
    choices:
      - 'no'
      - ipv4
      - ipv6
      - 'yes'
  defaultoriginateroutemap:
    description:
      - Existing FRR route map that restricts the default route origination, or C(none).
    type: str
  sendcommunity:
    description:
      - Communities sent to the neighbor. C(disabled) writes C(no neighbor send-community), as the package does.
    type: str
    choices:
      - disabled
      - enabled
      - standard
      - extended
      - both
  nexthopself:
    description:
      - Next hop self behavior.
    type: str
    choices:
      - disabled
      - enabled
      - force
  softreconfigurationinbound:
    description:
      - Enable inbound soft reconfiguration.
    type: bool
  timers_keepalive:
    description:
      - Keepalive interval in seconds, from 1 to 65535. Set it with O(timers_holdtime), or clear both with empty strings.
      - The package does not write a timer set to 0, so C(0) is refused.
    type: str
  timers_holdtime:
    description:
      - Hold time in seconds, from 3 to 65535. Set it with O(timers_keepalive).
    type: str
  timers_connect:
    description:
      - Connect timer in seconds, from 1 to 65535. Use an empty string for the FRR default.
    type: str
  distribute_in:
    description:
      - Existing FRR access list filtering inbound routes, or C(none).
    type: str
  distribute_out:
    description:
      - Existing FRR access list filtering outbound routes, or C(none).
    type: str
  prefixfilter_in:
    description:
      - Existing FRR prefix list filtering inbound routes, or C(none).
    type: str
  prefixfilter_out:
    description:
      - Existing FRR prefix list filtering outbound routes, or C(none).
    type: str
  aspathfilter_in:
    description:
      - Existing FRR BGP AS path list filtering inbound routes, or C(none).
    type: str
  aspathfilter_out:
    description:
      - Existing FRR BGP AS path list filtering outbound routes, or C(none).
    type: str
  routemap_in:
    description:
      - Existing FRR route map applied to inbound routes, or C(none).
    type: str
  routemap_out:
    description:
      - Existing FRR route map applied to outbound routes, or C(none).
    type: str
  unsuppressmap:
    description:
      - Existing FRR route map that selects suppressed routes to announce, or C(none).
    type: str
  bfdenable:
    description:
      - Follow BFD events for the neighbor.
    type: bool
  bfd_check_control_plane_failure:
    description:
      - Enable the BFD control plane failure check.
    type: bool
  bfd_peer:
    description:
      - Existing FRR BFD peer to follow, or an empty string for the neighbor address.
    type: str
  grmode:
    description:
      - Graceful restart mode of the neighbor.
    type: str
    choices:
      - default
      - restart
      - helper
      - disable
  weight:
    description:
      - Default weight of the routes from the neighbor, from 1 to 65535. Use an empty string for the FRR default of 0,
        since the package does not write C(0).
    type: str
  passive:
    description:
      - Do not send open messages to the neighbor.
    type: bool
  addpathtxallpaths:
    description:
      - Advertise all paths to the neighbor.
    type: bool
  addpathtxbestpathperas:
    description:
      - Advertise the best path for each neighboring AS.
    type: bool
  advertisementinterval:
    description:
      - Minimum interval in seconds between route updates, from 1 to 600. Use an empty string for the FRR default.
        The package does not write C(0).
    type: str
  allowasin:
    description:
      - Accept AS paths that contain the local AS. C(origin) accepts it only as the origin, a number accepts it up to
        that many times.
    type: str
    choices:
      - disabled
      - enabled
      - origin
      - '1'
      - '2'
      - '3'
      - '4'
      - '5'
      - '6'
      - '7'
      - '8'
      - '9'
      - '10'
  asoverride:
    description:
      - Replace the AS of the neighbor with the local AS in outbound updates.
    type: bool
  attributeunchanged:
    description:
      - Propagate attributes unchanged. The three options below select the attributes.
    type: bool
  attributeunchanged_aspath:
    description:
      - Propagate the AS path unchanged.
    type: bool
  attributeunchanged_med:
    description:
      - Propagate the MED unchanged.
    type: bool
  attributeunchanged_nexthop:
    description:
      - Propagate the next hop unchanged.
    type: bool
  capability:
    description:
      - Advertise the dynamic capability.
    type: bool
  capability_nexthop:
    description:
      - Advertise the extended next hop capability.
    type: bool
  capability_orf:
    description:
      - Advertise the outbound route filter capability.
    type: str
    choices:
      - disabled
      - send
      - receive
      - both
  dontcapabilitynegotiate:
    description:
      - Do not negotiate capabilities with the neighbor.
    type: bool
  overridecapability:
    description:
      - Override the result of the capability negotiation.
    type: bool
  ttlsecurityhops:
    description:
      - Maximum hop count, from 1 to 254. Mutually exclusive with O(ebgpmultihop). Use an empty string to disable it.
    type: str
  disableconnectedcheck:
    description:
      - Disable the connected check, for an eBGP neighbor one hop away that peers with a loopback address.
    type: bool
  ebgpmultihop:
    description:
      - Maximum hop count for an eBGP neighbor that is not directly connected, from 1 to 255. C(0) uses the FRR
        default count. Use an empty string to disable it.
    type: str
  enforcemultihop:
    description:
      - Enforce multihop for the eBGP neighbor.
    type: bool
  localas_num:
    description:
      - Local AS presented to the neighbor, from 1 to 4294967295. Use an empty string to clear it.
    type: str
  localas_noprepend:
    description:
      - Do not prepend the local AS to updates from eBGP peers.
    type: bool
  localas_replaceas:
    description:
      - Do not prepend the local AS to updates from iBGP peers. FRR uses it only with O(localas_noprepend).
    type: bool
  maximumprefix_num:
    description:
      - Maximum number of prefixes accepted, from 1 to 4294967295. Use an empty string to clear it.
    type: str
  maximumprefix_threshold:
    description:
      - Percentage of O(maximumprefix_num), from 1 to 100, at which a warning is logged.
    type: str
  maximumprefix_warnonly:
    description:
      - Only log a warning when O(maximumprefix_num) is exceeded. Mutually exclusive with O(maximumprefix_restart).
    type: bool
  maximumprefix_restart:
    description:
      - Minutes, from 1 to 65535, after which the session restarts once O(maximumprefix_num) is exceeded.
    type: str
  maximumprefixout_num:
    description:
      - Maximum number of prefixes sent, from 1 to 4294967295. Use an empty string to clear it.
    type: str
  removeprivateas:
    description:
      - Remove private AS numbers from outbound updates.
    type: bool
  removeprivateas_all:
    description:
      - Remove all private AS numbers.
    type: bool
  removeprivateas_replace:
    description:
      - Replace private AS numbers with the local AS.
    type: bool
  routeclient_reflector:
    description:
      - The neighbor is a route reflector client.
    type: bool
  routeclient_server:
    description:
      - The neighbor is a route server client.
    type: bool
  solo:
    description:
      - Keep the neighbor in its own update group.
    type: bool
author:
  - Romain Tiennot (@RomainTie)
"""

EXAMPLES = r"""
- name: Peer with a router over an IPsec tunnel
  pfsensible.frr.pfsense_frr_bgp_neighbor:
    peer: 169.254.10.1
    descr: Cloud tunnel 1
    asnum: "64512"
    prefixfilter_in: CLOUD-IN
    prefixfilter_out: SITE-OUT

- name: Define a peer group and a member with a TCP MD5 password
  pfsensible.frr.pfsense_frr_bgp_neighbor:
    peer: "{{ item.peer }}"
    asnum: "64513"
    peergroup: "{{ item.peergroup }}"
    password: "{{ item.password | default(omit) }}"
    password_type: "{{ item.password_type | default('none') }}"
  loop_control:
    label: "{{ item.peer }}"
  loop:
    - peer: BRANCHES
      peergroup: none
    - peer: 192.0.2.10
      peergroup: BRANCHES
      password: "{{ vault_branch_password }}"
      password_type: both

- name: Remove a neighbor
  pfsensible.frr.pfsense_frr_bgp_neighbor:
    peer: 169.254.10.1
    state: absent
"""

RETURN = r"""
commands:
  description: Pseudo-CLI commands describing changes.
  returned: always
  type: list
  elements: str
"""

import re
from ipaddress import ip_address

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.pfsensible.core.plugins.module_utils.module_base import (
    PFSenseModuleBase,
)

from ansible_collections.pfsensible.frr.plugins.module_utils.frr import (
    FrrApplyMixin,
    FrrPasswordMixin,
    check_fields,
    configured_name,
    integer,
    one_line,
)

PASSWORD_TYPES = ["none", "both", "both-bidir", "frr", "setkey", "setkey-bidir"]

# The fields of the page, in its order. A new entry gets these values, as a save of the page stores them.
FRR_BGP_NEIGHBOR_ARGUMENT_SPEC = dict(
    peer=dict(required=True, type="str"),
    state=dict(type="str", default="present", choices=["present", "absent"]),
    descr=dict(type="str"),
    peergroup=dict(type="str"),
    password=dict(type="str", no_log=True),
    password_type=dict(type="str", choices=PASSWORD_TYPES, no_log=False),
    shutdown=dict(type="bool"),
    shutdownmessage=dict(type="str"),
    shutdownautortt=dict(type="str"),
    shutdownautokeepalive=dict(type="str"),
    asnum=dict(type="str"),
    updatesource_type=dict(type="str", choices=["ipv4", "ipv6"]),
    updatesource=dict(type="str"),
    bothaf=dict(type="bool"),
    defaultoriginate=dict(type="str", choices=["no", "ipv4", "ipv6", "yes"]),
    defaultoriginateroutemap=dict(type="str"),
    sendcommunity=dict(type="str", choices=["disabled", "enabled", "standard", "extended", "both"]),
    nexthopself=dict(type="str", choices=["disabled", "enabled", "force"]),
    softreconfigurationinbound=dict(type="bool"),
    timers_keepalive=dict(type="str"),
    timers_holdtime=dict(type="str"),
    timers_connect=dict(type="str"),
    distribute_in=dict(type="str"),
    distribute_out=dict(type="str"),
    prefixfilter_in=dict(type="str"),
    prefixfilter_out=dict(type="str"),
    aspathfilter_in=dict(type="str"),
    aspathfilter_out=dict(type="str"),
    routemap_in=dict(type="str"),
    routemap_out=dict(type="str"),
    unsuppressmap=dict(type="str"),
    bfdenable=dict(type="bool"),
    bfd_check_control_plane_failure=dict(type="bool"),
    bfd_peer=dict(type="str"),
    grmode=dict(type="str", choices=["default", "restart", "helper", "disable"]),
    weight=dict(type="str"),
    passive=dict(type="bool"),
    addpathtxallpaths=dict(type="bool"),
    addpathtxbestpathperas=dict(type="bool"),
    advertisementinterval=dict(type="str"),
    allowasin=dict(type="str", choices=["disabled", "enabled", "origin"] + [str(count) for count in range(1, 11)]),
    asoverride=dict(type="bool"),
    attributeunchanged=dict(type="bool"),
    attributeunchanged_aspath=dict(type="bool"),
    attributeunchanged_med=dict(type="bool"),
    attributeunchanged_nexthop=dict(type="bool"),
    capability=dict(type="bool"),
    capability_nexthop=dict(type="bool"),
    capability_orf=dict(type="str", choices=["disabled", "send", "receive", "both"]),
    dontcapabilitynegotiate=dict(type="bool"),
    overridecapability=dict(type="bool"),
    ttlsecurityhops=dict(type="str"),
    disableconnectedcheck=dict(type="bool"),
    ebgpmultihop=dict(type="str"),
    enforcemultihop=dict(type="bool"),
    localas_num=dict(type="str"),
    localas_noprepend=dict(type="bool"),
    localas_replaceas=dict(type="bool"),
    maximumprefix_num=dict(type="str"),
    maximumprefix_threshold=dict(type="str"),
    maximumprefix_warnonly=dict(type="bool"),
    maximumprefix_restart=dict(type="str"),
    maximumprefixout_num=dict(type="str"),
    removeprivateas=dict(type="bool"),
    removeprivateas_all=dict(type="bool"),
    removeprivateas_replace=dict(type="bool"),
    routeclient_reflector=dict(type="bool"),
    routeclient_server=dict(type="bool"),
    solo=dict(type="bool"),
)

PAGE_DEFAULTS = dict(
    peergroup="none",
    password_type="none",
    updatesource_type="ipv4",
    updatesource="default",
    defaultoriginate="no",
    defaultoriginateroutemap="none",
    sendcommunity="disabled",
    nexthopself="disabled",
    distribute_in="none",
    distribute_out="none",
    prefixfilter_in="none",
    prefixfilter_out="none",
    aspathfilter_in="none",
    aspathfilter_out="none",
    routemap_in="none",
    routemap_out="none",
    unsuppressmap="none",
    grmode="default",
    allowasin="disabled",
    capability_orf="disabled",
)

# The package does not write a timer, weight or advertisement interval set to 0, so these ranges start at 1.
# FRR refuses a hold time of 1 or 2.
NEIGHBOR_RANGES = dict(
    shutdownautortt=(1, 65535),
    shutdownautokeepalive=(1, 255),
    timers_keepalive=(1, 65535),
    timers_holdtime=(3, 65535),
    timers_connect=(1, 65535),
    weight=(1, 65535),
    advertisementinterval=(1, 600),
    ttlsecurityhops=(1, 254),
    ebgpmultihop=(0, 255),
    localas_num=(1, 4294967295),
    maximumprefix_num=(1, 4294967295),
    maximumprefix_threshold=(1, 100),
    maximumprefix_restart=(1, 65535),
    maximumprefixout_num=(1, 4294967295),
)

REFERENCES = dict(
    defaultoriginateroutemap="frrglobalroutemaps",
    distribute_in="frrglobalacls",
    distribute_out="frrglobalacls",
    prefixfilter_in="frrglobalprefixes",
    prefixfilter_out="frrglobalprefixes",
    aspathfilter_in="frrbgpaspaths",
    aspathfilter_out="frrbgpaspaths",
    routemap_in="frrglobalroutemaps",
    routemap_out="frrglobalroutemaps",
    unsuppressmap="frrglobalroutemaps",
)

# The package names peer groups with frr_validate_word(), which uses pfSense's is_hostname().
GROUP_NAME = re.compile(r"(?:(?:[a-z_0-9]|[a-z_0-9][a-z_0-9\-]*[a-z_0-9])\.)*(?:[a-z_0-9]|[a-z_0-9][a-z_0-9\-]*[a-z_0-9\.])", re.IGNORECASE)


def peer_address(value):
    try:
        return ip_address(value)
    except ValueError:
        return None


def same_peer(saved, peer):
    address = peer_address(peer)
    if address is not None:
        return peer_address(saved or "") == address
    return saved == peer


class PFSenseFrrBgpNeighborModule(FrrPasswordMixin, FrrApplyMixin, PFSenseModuleBase):
    @staticmethod
    def get_argument_spec():
        return FRR_BGP_NEIGHBOR_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        defaults = {name: "" for name in FRR_BGP_NEIGHBOR_ARGUMENT_SPEC if name != "state"}
        defaults.update(PAGE_DEFAULTS)
        super().__init__(
            module,
            pfsense,
            package="FRR",
            name="pfsense_frr_bgp_neighbor",
            root="frrbgpneighbors",
            node="config",
            key="peer",
            create_root=True,
            create_default=defaults,
            bool_style="on",
            bool_values={name: ("", "on") for name, spec in FRR_BGP_NEIGHBOR_ARGUMENT_SPEC.items() if spec["type"] == "bool"},
        )

    @staticmethod
    def fvalue_bool(value):
        # An unchecked box is saved as an empty value.
        return "True" if value == "on" else "False"

    def _log_fields(self, before=None):
        if before is not None:
            return super()._log_fields(before)
        values = ""
        for param in [name for name in self.argument_spec if name not in ("state", self.key)]:
            if self.argument_spec[param]["type"] == "bool":
                values += self.format_cli_field(self.obj, param, fvalue=self.fvalue_bool)
            else:
                values += self.format_cli_field(self.obj, param)
        return values

    def _find_target(self):
        matches = [entry for entry in self.elements if same_peer(entry.findtext("peer"), self.obj["peer"])]
        if len(matches) > 1:
            self.module.fail_json(msg="Multiple BGP neighbors match the requested peer")
        return matches[0] if matches else None

    def _validate_params(self):
        super()._validate_params()
        params = self.params
        try:
            one_line(params["peer"], "peer")
            if peer_address(params["peer"]) is None and (
                not GROUP_NAME.fullmatch(params["peer"]) or re.fullmatch(r"[^.]*\.", params["peer"]) or params["peer"] == "none"
            ):
                raise ValueError("peer must be an IP address or a peer group name")
            if params["state"] == "absent":
                return
            check_fields(params, NEIGHBOR_RANGES)
            for field in ("descr", "shutdownmessage", "password"):
                if params.get(field) is not None:
                    one_line(params[field], field)
            if params.get("asnum") is not None and params["asnum"] not in ("internal", "external"):
                if not params["asnum"]:
                    raise ValueError("asnum is required")
                integer(params["asnum"], 1, 4294967295, "asnum")
            for field, section in REFERENCES.items():
                if params.get(field) is not None:
                    configured_name(self.pfsense, params[field], section, field)
            if params.get("bfd_peer"):
                peers = [entry.findtext("peer") for entry in self.pfsense.root.findall("installedpackages/frrbfdpeers/config")]
                if params["bfd_peer"] not in peers:
                    raise ValueError("bfd_peer must name an existing FRR BFD peer or be empty")
        except ValueError as error:
            self.module.fail_json(msg=str(error))

    def _params_to_obj(self):
        obj = super()._params_to_obj()
        address = peer_address(obj["peer"])
        if address is not None:
            obj["peer"] = str(address)
        if self.params["state"] == "present" and self.params.get("updatesource") is not None:
            try:
                obj["updatesource"] = self._update_source(self.params["updatesource"])
            except ValueError as error:
                self.module.fail_json(msg=str(error))
        return obj

    def _update_source(self, value):
        """Return the value that the page stores for an update source offered by frr_get_interfaces()."""
        if value == "default":
            return value
        interfaces = self.pfsense.root.find("interfaces")
        for interface in interfaces if interfaces is not None else ():
            if interface.find("enable") is not None and value in (interface.tag, interface.findtext("descr")):
                return interface.tag
        match = re.fullmatch(r"ovpn([sc])([0-9]+)", value)
        if match:
            mode = "server" if match[1] == "s" else "client"
            for entry in self.pfsense.root.findall(f"openvpn/openvpn-{mode}"):
                if entry.findtext("vpnid") == match[2] and entry.find("disable") is None:
                    return value
        vips = [vip for vip in self.pfsense.root.findall("virtualip/vip") if vip.findtext("mode") in ("carp", "ipalias") and vip.findtext("uniqid")]
        for field in ("stored", "uniqid", "subnet", "descr"):
            matches = []
            for vip in vips:
                vipid = "_vip" + vip.findtext("uniqid")
                key = dict(stored=f"{vipid}|{vip.findtext('subnet')}", uniqid=vipid).get(field) or vip.findtext(field)
                if key == value:
                    matches.append(f"{vipid}|{vip.findtext('subnet')}")
            if len(matches) > 1:
                raise ValueError("updatesource matches multiple virtual IPs")
            if matches:
                return matches[0]
        raise ValueError("updatesource must be 'default', an enabled interface, an enabled OpenVPN interface, or a CARP or IP alias virtual IP")

    def _add(self):
        creating = self.target_elt is None
        if creating:
            existing = dict(self.create_default)
        else:
            existing = self.pfsense.element_to_dict(self.target_elt)
            # Keep the address as saved, since routes and route maps refer to it.
            self.obj["peer"] = existing["peer"]
        effective = dict(existing, **self.obj)
        try:
            if creating and not effective.get("asnum"):
                raise ValueError("asnum is required to create a BGP neighbor")
            self._check_peergroup(effective)
            self._check_combinations(effective)
            self._check_password(effective)
        except ValueError as error:
            self.module.fail_json(msg=str(error))
        super()._add()
        if creating:
            self.diff["after"] = self.pfsense.element_to_dict(self.target_elt)

    def _check_peergroup(self, effective):
        if self.params.get("peergroup") is None or self.params["peergroup"] == "none":
            return
        if peer_address(effective["peer"]) is None:
            raise ValueError("Only a neighbor defined by an IP address can belong to a peer group")
        groups = [entry.findtext("peer") for entry in self.elements if peer_address(entry.findtext("peer") or "") is None]
        if self.params["peergroup"] not in groups:
            raise ValueError("peergroup must name an existing peer group or be 'none'")

    def _check_combinations(self, effective):
        """Refuse combinations that FRR rejects or that the package would write only in part."""

        def given(*fields):
            return any(self.params.get(field) is not None for field in fields)

        def is_set(field):
            return effective.get(field, "") != ""

        if given("timers_keepalive", "timers_holdtime"):
            if is_set("timers_keepalive") != is_set("timers_holdtime"):
                raise ValueError("timers_keepalive and timers_holdtime must be set together")
            # A saved value of 0 would make the package write an incomplete or no timers line.
            for field in ("timers_keepalive", "timers_holdtime"):
                if is_set(field):
                    integer(effective[field], *NEIGHBOR_RANGES[field], field)
        if given("ttlsecurityhops", "ebgpmultihop") and is_set("ttlsecurityhops") and is_set("ebgpmultihop"):
            raise ValueError("ttlsecurityhops and ebgpmultihop are mutually exclusive")
        if given("maximumprefix_warnonly", "maximumprefix_restart") and is_set("maximumprefix_warnonly") and is_set("maximumprefix_restart"):
            raise ValueError("maximumprefix_warnonly and maximumprefix_restart are mutually exclusive")

    def _check_password(self, effective):
        """Refuse a password that FRR or setkey cannot read as the package writes it."""
        if all(self.params.get(field) is None for field in ("password", "password_type", "peergroup")):
            return
        # The package writes the password of a neighbor or peer group on the FRR command line, which reads one word.
        if (effective.get("password_type") or "none").split("-")[0] in ("frr", "both") and re.search(r"\s", effective.get("password") or ""):
            raise ValueError("A password used by FRR cannot contain spaces")
        # setkey reads the password between double quotes.
        saved = {entry.findtext("peer"): self.pfsense.element_to_dict(entry) for entry in self.elements if entry is not self.target_elt}
        saved[effective["peer"]] = effective
        for values in saved.values():
            # Only this entry and the members of this peer group are affected by the change.
            if values is not effective and values.get("peergroup") != effective["peer"]:
                continue
            # The package adds a security association only for a neighbor defined by an IP address.
            if peer_address(values.get("peer") or "") is None or (values.get("password_type") or "none").split("-")[0] not in ("setkey", "both"):
                continue
            # A neighbor without a password uses the password of its group.
            if '"' in (values.get("password") or saved.get(values.get("peergroup"), {}).get("password") or ""):
                raise ValueError("A password used by setkey cannot contain a double quote")

    def _pre_remove_target_elt(self):
        peer = self.target_elt.findtext("peer")
        users = []
        members = [entry.findtext("peer") for entry in self.elements if entry.findtext("peergroup") == peer]
        if members:
            users.append("the peer group members " + ", ".join(members))
        if any(row.findtext("routetarget") == f"bgp|{peer}" for row in self.pfsense.root.findall("installedpackages/frr/config/row")):
            users.append("an FRR route")
        maps = [
            entry.findtext("name")
            for entry in self.pfsense.root.findall("installedpackages/frrglobalroutemaps/config")
            if entry.findtext("nexthop_peer") == peer
        ]
        if maps:
            users.append("the route maps " + ", ".join(sorted(set(maps))))
        if users:
            self.module.fail_json(msg=f"BGP neighbor {peer} is used by {' and '.join(users)}")
        super()._pre_remove_target_elt()


def main():
    module = AnsibleModule(
        argument_spec=FRR_BGP_NEIGHBOR_ARGUMENT_SPEC,
        supports_check_mode=True,
    )
    pfmodule = PFSenseFrrBgpNeighborModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == "__main__":
    main()
