#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: pfsense_frr
short_description: Manage pfSense FRR Global and Zebra settings
version_added: 0.1.0
description:
  - Manage pfSense FRR Global and Zebra settings.
  - Omitted configuration options preserve their saved values.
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
  enable:
    description:
      - Enable the FRR routing daemons.
    type: bool
  routerid:
    description:
      - Default IPv4 router ID. Use an empty string to let FRR select an ID.
    type: str
  password:
    description:
      - Management password, required for initial configuration. Single quotes and control characters are invalid.
    type: str
  passwordencrypt:
    description:
      - Enable FRR password encryption in generated configuration.
    type: bool
  ignoreipsecrestart:
    description:
      - Skip resetting FRR IPsec VTI interfaces when IPsec restarts.
    type: bool
  carpstatusvid:
    description:
      - CARP virtual IP description, address, or internal ID. Use C(none) to remove the CARP dependency.
    type: str
  logging:
    description:
      - Send FRR daemon logs to syslog.
    type: bool
  pkgloglevel:
    description:
      - Package script logging level, with C(0) for normal and C(1) for extended logging. New configurations use C(0).
    type: str
    choices:
      - '0'
      - '1'
  enablesnmpagentx:
    description:
      - Enable Zebra SNMP AgentX support.
    type: bool
  routes:
    description:
      - Replace the ordered route handling list. Use an empty list to clear it.
    type: list
    elements: dict
    suboptions:
      routevalue:
        description:
          - IPv4 or IPv6 CIDR subnet.
        type: str
        required: true
      routetarget:
        description:
          - Select C(none), C(if|INTERFACE), C(gw|GATEWAY), or C(bgp|ADDRESS). Gateway and BGP targets must exist and
            use the same address family as the subnet.
        type: str
        default: none
      acceptfilter:
        description:
          - Prevent FRR from accepting routes covered by this subnet.
        type: bool
        default: false
      nullroute:
        description:
          - Install a discard route. Requires O(routes.routetarget=none).
        type: bool
        default: false
  acceptfilter0:
    description:
      - Set the accept filter on the first existing route. Mutually exclusive with O(routes).
    type: bool
  nht:
    description:
      - Use default routes for next hop tracking in the selected address families.
    type: str
    choices:
      - none
      - ipv4
      - ipv6
      - both
  service_force_restart:
    description:
      - Request an FRR restart on every invocation with this option enabled. This action is reported as a change.
    type: bool
    default: false
author:
  - Orion Poplawski (@opoplawski)
"""

EXAMPLES = r"""
- name: Configure FRR with a discard route and CARP dependency disabled
  pfsensible.frr.pfsense_frr:
    enable: true
    routerid: 192.0.2.1
    password: "{{ vault_frr_password }}"
    carpstatusvid: none
    logging: true
    routes:
      - routevalue: 198.51.100.0/24
        nullroute: true
"""

RETURN = r"""
commands:
  description: Pseudo-CLI commands describing changes.
  returned: always
  type: list
  elements: str
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.pfsensible.frr.plugins.module_utils.frr import (
    FRR_UPDATE,
    FrrPasswordMixin,
    FrrConfigModule,
    ipv4,
    one_line,
    route_target,
    subnet,
    xml_rows,
)

FRR_ARGUMENT_SPEC = dict(
    enable=dict(type="bool"),
    routerid=dict(type="str"),
    password=dict(type="str", no_log=True),
    passwordencrypt=dict(type="bool"),
    ignoreipsecrestart=dict(type="bool"),
    carpstatusvid=dict(type="str"),
    logging=dict(type="bool"),
    pkgloglevel=dict(type="str", choices=["0", "1"]),
    enablesnmpagentx=dict(type="bool"),
    routes=dict(
        type="list",
        elements="dict",
        options=dict(
            routevalue=dict(type="str", required=True),
            routetarget=dict(type="str", default="none"),
            acceptfilter=dict(type="bool", default=False),
            nullroute=dict(type="bool", default=False),
        ),
    ),
    acceptfilter0=dict(type="bool"),
    nht=dict(type="str", choices=["none", "ipv4", "ipv6", "both"]),
    service_force_restart=dict(type="bool", default=False),
)
FRR_MUTUALLY_EXCLUSIVE = [("routes", "acceptfilter0")]
FRR_GATEWAYS = """
require_once("/usr/local/pkg/frr.inc");
$protocols = [];
foreach (return_gateways_array() as $gateway) {
    $protocols[$gateway['name']] = $gateway['ipprotocol'];
}
echo json_encode((object) $protocols);
"""


class PFSenseFrrModule(FrrPasswordMixin, FrrConfigModule):
    module_controls = ("routes", "acceptfilter0", "service_force_restart")

    @staticmethod
    def get_argument_spec():
        return FRR_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            package="FRR",
            name="pfsense_frr",
            root="frr",
            node="config",
            create_root=True,
            create_default=dict(carpstatusvid="none", pkgloglevel="0", nht="none"),
            bool_style="on",
            bool_values={name: (None, "on") for name, spec in FRR_ARGUMENT_SPEC.items() if spec["type"] == "bool"},
        )

    def _params_to_obj(self):
        params = self.params
        obj = super()._params_to_obj()
        try:
            if not self.elements or params.get("enable") or params.get("password") is not None:
                password = obj.get("password", "")
                if not password.strip() or password == "0":
                    raise ValueError("A management password is required for FRR")
            if params.get("password") is not None:
                one_line(obj["password"], "password")
                if "'" in obj["password"]:
                    raise ValueError("password cannot contain a single quote")
            if params.get("routerid") is not None:
                ipv4(obj["routerid"], "routerid")
            if params.get("carpstatusvid") is not None:
                obj["carpstatusvid"] = self._carp_vip(params["carpstatusvid"])
            if params.get("routes") is not None:
                gateways = {}
                if any(row["routetarget"].startswith("gw|") for row in params["routes"]):
                    # pfSense also offers dynamic gateways absent from config.xml.
                    gateways = self.pfsense.php(FRR_GATEWAYS)
                obj["row"] = [self._route(row, gateways) for row in params["routes"]]
            if params.get("acceptfilter0") is not None:
                rows = xml_rows(obj)
                if not rows or not rows[0].get("routevalue"):
                    raise ValueError("acceptfilter0 requires an existing first route")
                first = rows[0].copy()
                if params["acceptfilter0"]:
                    first["acceptfilter"] = "on"
                else:
                    first.pop("acceptfilter", None)
                saved_rows = obj["row"]
                obj["row"] = [first] + (saved_rows[1:] if isinstance(saved_rows, list) else [])
        except ValueError as error:
            self.module.fail_json(msg=str(error))
        return obj

    def _carp_vip(self, value):
        if value == "none":
            return value
        if value.startswith("_vip"):
            value = value[4:]
            fields = ("uniqid",)
        else:
            fields = ("descr", "subnet")
        vips = [entry for entry in self.pfsense.root.findall("virtualip/vip") if entry.findtext("mode") == "carp" and entry.findtext("uniqid")]
        for field in fields:
            matches = [vip for vip in vips if vip.findtext(field) == value]
            if len(matches) > 1:
                raise ValueError("carpstatusvid matches multiple CARP virtual IPs")
            if matches:
                return "_vip" + matches[0].findtext("uniqid")
        raise ValueError("carpstatusvid must select an existing CARP virtual IP or be 'none'")

    def _route(self, row, gateways):
        network = subnet(row["routevalue"], "routevalue")
        if row["nullroute"] and row["routetarget"] != "none":
            raise ValueError("A null route cannot have a static route target")
        target = route_target(self.pfsense, row["routetarget"], network, gateways)
        result = dict(routevalue=str(network), routetarget=target)
        # Zebra tests these keys with isset().
        for flag in ("acceptfilter", "nullroute"):
            if row[flag]:
                result[flag] = "on"
        return result

    def commit_changes(self):
        # The restart button applies even when the requested configuration is unchanged.
        if self.params["service_force_restart"] and not self.result["changed"]:
            self.result.update(changed=True, stdout="", stderr="")
            if not self.module.check_mode:
                self.result["stdout"], self.result["stderr"] = self._update()[1:]
            self.module.exit_json(**self.result)
        super().commit_changes()

    def _update(self):
        command = FRR_UPDATE
        if self.params["service_force_restart"]:
            command = '$_POST["service_force_restart"] = "on";\n' + command
        return self._apply_frr(command)


def main():
    module = AnsibleModule(
        argument_spec=FRR_ARGUMENT_SPEC,
        mutually_exclusive=FRR_MUTUALLY_EXCLUSIVE,
        supports_check_mode=True,
    )
    pfmodule = PFSenseFrrModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == "__main__":
    main()
