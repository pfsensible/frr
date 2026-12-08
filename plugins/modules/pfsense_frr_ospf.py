#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: pfsense_frr_ospf
short_description: Manage pfSense FRR IPv4 OSPF settings
version_added: 0.1.0
description:
  - Manage pfSense FRR IPv4 OSPF settings.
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
      - Enable the IPv4 OSPF daemon.
    type: bool
  adjacencylog:
    description:
      - Log neighbor adjacency changes when FRR logging is enabled.
    type: bool
  routerid:
    description:
      - IPv4 OSPF router ID. Use an empty string to inherit the global router ID.
    type: str
  spfholdtime:
    description:
      - Minimum SPF hold time in milliseconds, from 0 to 60000. Use an empty string for the package default.
    type: str
  spfdelay:
    description:
      - SPF delay in milliseconds, from 0 to 60000. Use an empty string for the package default.
    type: str
  enablesnmpagentx:
    description:
      - Enable OSPF SNMP AgentX support.
    type: bool
  defaultarea:
    description:
      - Default area as a dotted IPv4 address or a decimal integer from 0 to 4294967295. An empty string clears it
        when no interface or network relies on it.
    type: str
  defaultareatype:
    description:
      - Type of the default area. New configurations use C(none).
    type: str
    choices:
      - none
      - stub
      - nosum
      - nssa
      - nssanosum
  networks:
    description:
      - Replace the ordered list of IPv4 OSPF networks. Use an empty list to clear it. Mutually exclusive with O(routevalue0)
        and O(routearea0).
    type: list
    elements: dict
    suboptions:
      routevalue:
        description:
          - IPv4 CIDR subnet.
        type: str
        required: true
      routearea:
        description:
          - Area as a dotted IPv4 address or a decimal integer from 0 to 4294967295. An empty string uses O(defaultarea).
        type: str
        default: ''
  routevalue0:
    description:
      - IPv4 CIDR subnet of the first OSPF network. Use O(networks) to remove networks.
    type: str
  routearea0:
    description:
      - Area ID for the first OSPF network. An empty string uses O(defaultarea).
    type: str
  redistributedefaultroute_always:
    description:
      - Set the package option to originate a default route even without a default route in the routing table.
      - The installed FRR package must support this option in its OSPF configuration generator.
    type: bool
  rfc1583:
    description:
      - Enable compatibility with RFC 1583.
    type: bool
  opaquelsa:
    description:
      - Enable opaque link-state advertisements.
    type: bool
  referencebandwidth:
    description:
      - Reference bandwidth in Mbit/s, from 1 to 4294967. Use an empty string for the package default.
    type: str
  max_metric_administrative:
    description:
      - Advertise maximum metric administratively.
    type: bool
  max_metric_startup:
    description:
      - Advertise maximum metric on startup for 5 to 86400 seconds. Use an empty string to clear it.
    type: str
  max_metric_shutdown:
    description:
      - Advertise maximum metric on shutdown for 5 to 86400 seconds. Use an empty string to clear it.
    type: str
  writemultiplier:
    description:
      - Interfaces processed per write, from 1 to 100. Use an empty string for the package default.
    type: str
  abrtype:
    description:
      - Area border router behavior. New configurations use C(cisco).
    type: str
    choices:
      - cisco
      - ibm
      - shortcut
      - standard
  redistributeconnectedsubnets:
    description:
      - Redistribute connected routes into OSPF.
    type: bool
  redistributeconnectedsubnets_metric:
    description:
      - Metric for redistributed connected routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributeconnectedsubnets_metrictype:
    description:
      - Metric type for redistributed connected routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributeconnectedsubnets_routemap:
    description:
      - Existing FRR route map for redistributed connected routes, or C(none).
    type: str
  redistributeconnectedsubnets_distlist:
    description:
      - Existing FRR access list for redistributed connected routes, or C(none).
    type: str
  redistributekernel:
    description:
      - Redistribute kernel routes into OSPF.
    type: bool
  redistributekernel_metric:
    description:
      - Metric for redistributed kernel routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributekernel_metrictype:
    description:
      - Metric type for redistributed kernel routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributekernel_routemap:
    description:
      - Existing FRR route map for redistributed kernel routes, or C(none).
    type: str
  redistributekernel_distlist:
    description:
      - Existing FRR access list for redistributed kernel routes, or C(none).
    type: str
  redistributebgp:
    description:
      - Redistribute BGP routes into OSPF.
    type: bool
  redistributebgp_metric:
    description:
      - Metric for redistributed BGP routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributebgp_metrictype:
    description:
      - Metric type for redistributed BGP routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributebgp_routemap:
    description:
      - Existing FRR route map for redistributed BGP routes, or C(none).
    type: str
  redistributebgp_distlist:
    description:
      - Existing FRR access list for redistributed BGP routes, or C(none).
    type: str
  redistributerip:
    description:
      - Redistribute RIP routes into OSPF.
    type: bool
  redistributerip_metric:
    description:
      - Metric for redistributed RIP routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributerip_metrictype:
    description:
      - Metric type for redistributed RIP routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributerip_routemap:
    description:
      - Existing FRR route map for redistributed RIP routes, or C(none).
    type: str
  redistributerip_distlist:
    description:
      - Existing FRR access list for redistributed RIP routes, or C(none).
    type: str
  redistributestatic:
    description:
      - Redistribute static routes into OSPF.
    type: bool
  redistributestatic_metric:
    description:
      - Metric for redistributed static routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributestatic_metrictype:
    description:
      - Metric type for redistributed static routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributestatic_routemap:
    description:
      - Existing FRR route map for redistributed static routes, or C(none).
    type: str
  redistributestatic_distlist:
    description:
      - Existing FRR access list for redistributed static routes, or C(none).
    type: str
  redistributedefaultroute:
    description:
      - Redistribute default routes into OSPF.
    type: bool
  redistributedefaultroute_metric:
    description:
      - Metric for redistributed default routes, from 0 to 16777214. Use an empty string to clear it.
    type: str
  redistributedefaultroute_metrictype:
    description:
      - Metric type for redistributed default routes, either 1 or 2. Use an empty string to clear it.
    type: str
  redistributedefaultroute_routemap:
    description:
      - Existing FRR route map for redistributed default routes, or C(none).
    type: str
author:
  - Orion Poplawski (@opoplawski)
"""

EXAMPLES = r"""
- name: Enable IPv4 OSPF and set a default area
  pfsensible.frr.pfsense_frr_ospf:
    enable: true
    defaultarea: "0.0.0.0"
    redistributeconnectedsubnets: true
    redistributeconnectedsubnets_metrictype: "2"
    networks:
      - routevalue: 192.0.2.0/24
      - routevalue: 198.51.100.0/24
        routearea: "0.0.0.1"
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
    AREA_TYPES,
    FrrConfigModule,
    area_id,
    check_fields,
    configured_name,
    ipv4,
    subnet,
    xml_rows,
)

REDISTRIBUTION = (
    "redistributeconnectedsubnets",
    "redistributekernel",
    "redistributebgp",
    "redistributerip",
    "redistributestatic",
)
DEFAULT_REDISTRIBUTION = "redistributedefaultroute"

FRR_OSPF_ARGUMENT_SPEC = dict(
    enable=dict(type="bool"),
    adjacencylog=dict(type="bool"),
    routerid=dict(type="str"),
    spfholdtime=dict(type="str"),
    spfdelay=dict(type="str"),
    enablesnmpagentx=dict(type="bool"),
    defaultarea=dict(type="str"),
    defaultareatype=dict(type="str", choices=AREA_TYPES),
    networks=dict(
        type="list",
        elements="dict",
        options=dict(
            routevalue=dict(type="str", required=True),
            routearea=dict(type="str", default=""),
        ),
    ),
    routevalue0=dict(type="str"),
    routearea0=dict(type="str"),
    redistributedefaultroute_always=dict(type="bool"),
    rfc1583=dict(type="bool"),
    opaquelsa=dict(type="bool"),
    referencebandwidth=dict(type="str"),
    max_metric_administrative=dict(type="bool"),
    max_metric_startup=dict(type="str"),
    max_metric_shutdown=dict(type="str"),
    writemultiplier=dict(type="str"),
    abrtype=dict(type="str", choices=["cisco", "ibm", "shortcut", "standard"]),
)

OSPF_RANGES = dict(
    spfholdtime=(0, 60000),
    spfdelay=(0, 60000),
    referencebandwidth=(1, 4294967),
    max_metric_startup=(5, 86400),
    max_metric_shutdown=(5, 86400),
    writemultiplier=(1, 100),
)
for source in (*REDISTRIBUTION, DEFAULT_REDISTRIBUTION):
    FRR_OSPF_ARGUMENT_SPEC[source] = dict(type="bool")
    for suffix, limits in (("metric", (0, 16777214)), ("metrictype", (1, 2))):
        field = f"{source}_{suffix}"
        FRR_OSPF_ARGUMENT_SPEC[field] = dict(type="str")
        OSPF_RANGES[field] = limits
    FRR_OSPF_ARGUMENT_SPEC[f"{source}_routemap"] = dict(type="str")
    if source != DEFAULT_REDISTRIBUTION:
        FRR_OSPF_ARGUMENT_SPEC[f"{source}_distlist"] = dict(type="str")


class PFSenseFRROspfModule(FrrConfigModule):
    module_controls = ("networks", "routevalue0", "routearea0")

    @staticmethod
    def get_argument_spec():
        return FRR_OSPF_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            package="FRR",
            name="pfsense_frr_ospf",
            root="frrospfd",
            node="config",
            create_root=True,
            create_default=dict(defaultareatype="none", abrtype="cisco"),
            bool_style="on",
            bool_values={name: (None, "on") for name, spec in FRR_OSPF_ARGUMENT_SPEC.items() if spec["type"] == "bool"},
        )

    def _params_to_obj(self):
        params = self.params
        obj = super()._params_to_obj()
        try:
            self._validate_ospf(params)
            changed_networks = []
            if params.get("networks") is not None:
                changed_networks = [self._network(row) for row in params["networks"]]
                obj["row"] = changed_networks
            elif params.get("routevalue0") is not None or params.get("routearea0") is not None:
                rows = xml_rows(obj)
                first = rows[0].copy() if rows else {}
                routevalue = params.get("routevalue0")
                routearea = params.get("routearea0")
                if routevalue is not None:
                    if not routevalue:
                        raise ValueError("routevalue0 requires an IPv4 CIDR. Use networks to remove networks")
                    first["routevalue"] = str(subnet(routevalue, "routevalue", version=4))
                elif not first.get("routevalue"):
                    raise ValueError("routearea0 requires an existing first network or routevalue0")
                if routearea is not None:
                    area_id(routearea, "routearea")
                    first["routearea"] = routearea
                elif not rows:
                    first["routearea"] = ""
                saved_rows = obj.get("row")
                obj["row"] = [first] + (saved_rows[1:] if isinstance(saved_rows, list) else [])
                changed_networks = [first]
            if not obj.get("defaultarea"):
                networks = changed_networks
                if params.get("defaultarea") is not None:
                    configured = self.pfsense.root.findall("installedpackages/frrospfdinterfaces/config")
                    if any(entry.findtext("interface") and not entry.findtext("interfacearea") for entry in configured):
                        raise ValueError("defaultarea is used by an OSPF interface")
                    networks = xml_rows(obj)
                if any(row.get("routevalue") and not row.get("routearea") for row in networks):
                    raise ValueError("Networks without a routearea require defaultarea")
        except ValueError as error:
            self.module.fail_json(msg=str(error))
        return obj

    def _validate_ospf(self, params):
        check_fields(params, OSPF_RANGES)
        if params.get("routerid") is not None:
            ipv4(params["routerid"], "routerid")
        if params.get("defaultarea") is not None:
            area_id(params["defaultarea"], "defaultarea")
        for field, value in params.items():
            if value is None:
                continue
            if field.endswith("_routemap"):
                configured_name(self.pfsense, value, "frrglobalroutemaps", field)
            if field.endswith("_distlist"):
                configured_name(
                    self.pfsense,
                    value,
                    "frrglobalacls",
                    field,
                    ipv4_only=field != "redistributeconnectedsubnets_distlist",
                )

    @staticmethod
    def _network(row):
        routearea = row.get("routearea", "")
        area_id(routearea, "routearea")
        return dict(
            routevalue=str(subnet(row["routevalue"], "routevalue", version=4)),
            routearea=routearea,
        )


def main():
    module = AnsibleModule(
        argument_spec=FRR_OSPF_ARGUMENT_SPEC,
        mutually_exclusive=[("networks", "routevalue0"), ("networks", "routearea0")],
        supports_check_mode=True,
    )
    pfmodule = PFSenseFRROspfModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == "__main__":
    main()
