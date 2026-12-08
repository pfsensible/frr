#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: pfsense_frr_ospf_area
short_description: Manage pfSense FRR IPv4 OSPF areas
version_added: 0.1.0
description:
  - Manage pfSense FRR IPv4 OSPF areas.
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
  descr:
    description:
      - Unique description used to identify the area entry.
    required: true
    type: str
  state:
    description:
      - Whether the area entry should exist.
    type: str
    default: present
    choices:
      - present
      - absent
  area:
    description:
      - Area ID as a dotted IPv4 address or a decimal integer from 0 to 4294967295. Required when creating an area.
    type: str
  type:
    description:
      - OSPF area type. New entries use C(none).
    type: str
    choices:
      - none
      - stub
      - nosum
      - nssa
      - nssanosum
  defaultcost:
    description:
      - Default route cost from 0 to 16777215. Use an empty string to clear it.
    type: str
  shortcut:
    description:
      - ABR shortcut behavior. New entries use C(default).
    type: str
    choices:
      - default
      - enable
      - disable
  authtype:
    description:
      - Authentication mode. Use an empty string for no area authentication.
    type: str
    choices:
      - ''
      - digest
      - simple
  exportlist:
    description:
      - Existing FRR IPv4 access list for exports, or C(none).
    type: str
  importlist:
    description:
      - Existing FRR IPv4 access list for imports, or C(none).
    type: str
  filterlist_out:
    description:
      - Existing outbound FRR IPv4 prefix list, or C(none).
    type: str
  filterlist_in:
    description:
      - Existing inbound FRR IPv4 prefix list, or C(none).
    type: str
  rangesum:
    description:
      - Replace the ordered list of area summary ranges. Use an empty list to clear it.
    type: list
    elements: dict
    suboptions:
      rangeprefix:
        description:
          - IPv4 CIDR prefix to summarize.
        type: str
        required: true
      rangenotadvertise:
        description:
          - Suppress this summary. Mutually exclusive with O(rangesum.rangecost) and O(rangesum.subprefix).
        type: bool
        default: false
      rangecost:
        description:
          - Summary cost from 0 to 16777215. Mutually exclusive with suppression and prefix substitution.
        type: str
      subprefix:
        description:
          - Substitute IPv4 CIDR prefix. Mutually exclusive with suppression and a summary cost.
        type: str
author:
  - Orion Poplawski (@opoplawski)
"""

EXAMPLES = r"""
- name: Summarize routes in the branch area
  pfsensible.frr.pfsense_frr_ospf_area:
    descr: Branch area
    area: "0.0.0.12"
    type: stub
    rangesum:
      - rangeprefix: 10.12.0.0/16
        rangecost: "20"

- name: Remove the branch area entry
  pfsensible.frr.pfsense_frr_ospf_area:
    descr: Branch area
    state: absent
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
    FrrEntryModule,
    area_id,
    area_number,
    configured_name,
    integer,
    subnet,
)

FRR_OSPF_AREA_ARGUMENT_SPEC = dict(
    descr=dict(required=True, type="str"),
    state=dict(type="str", default="present", choices=["present", "absent"]),
    area=dict(type="str"),
    type=dict(type="str", choices=AREA_TYPES),
    defaultcost=dict(type="str"),
    shortcut=dict(type="str", choices=["default", "enable", "disable"]),
    authtype=dict(type="str", choices=["", "digest", "simple"]),
    exportlist=dict(type="str"),
    importlist=dict(type="str"),
    filterlist_out=dict(type="str"),
    filterlist_in=dict(type="str"),
    rangesum=dict(
        type="list",
        elements="dict",
        options=dict(
            rangeprefix=dict(type="str", required=True),
            rangenotadvertise=dict(type="bool", default=False),
            rangecost=dict(type="str"),
            subprefix=dict(type="str"),
        ),
    ),
)


class PFSenseFRROspfAreaModule(FrrEntryModule):
    @staticmethod
    def get_argument_spec():
        return FRR_OSPF_AREA_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            package="FRR",
            name="pfsense_frr_ospf_area",
            root="frrospfdareas",
            node="config",
            key="descr",
            create_root=True,
            map_param=[("rangesum", "row")],
            create_default=dict(type="none", shortcut="default"),
        )

    def _validate_params(self):
        super()._validate_params()
        if self.params["state"] == "absent":
            return
        try:
            area = self.params["area"]
            if area is not None:
                if not area:
                    raise ValueError("area must be an IPv4 address or an integer between 0 and 4294967295")
                area_id(area, "area")
            if self.params.get("defaultcost") is not None:
                integer(self.params["defaultcost"], 0, 16777215, "defaultcost")
            for field, section in (
                ("exportlist", "frrglobalacls"),
                ("importlist", "frrglobalacls"),
                ("filterlist_out", "frrglobalprefixes"),
                ("filterlist_in", "frrglobalprefixes"),
            ):
                if self.params.get(field) is not None:
                    configured_name(self.pfsense, self.params[field], section, field, ipv4_only=True)
        except ValueError as error:
            self.module.fail_json(msg=str(error))

    def _params_to_obj(self):
        obj = super()._params_to_obj()
        if "row" in obj:
            try:
                obj["row"] = [self._range(row) for row in obj["row"]]
            except ValueError as error:
                self.module.fail_json(msg=str(error))
        return obj

    @staticmethod
    def _range(row):
        prefix = subnet(row["rangeprefix"], "rangeprefix", version=4)
        cost = row.get("rangecost") or ""
        substitute = row.get("subprefix") or ""
        suppress = row.get("rangenotadvertise")
        if sum(bool(value) for value in (cost, substitute, suppress)) > 1:
            raise ValueError("Only one of rangenotadvertise, rangecost, or subprefix may be set per range")
        integer(cost, 0, 16777215, "rangecost")
        result = dict(rangeprefix=str(prefix), rangecost=cost, subprefix="")
        if suppress:
            result["rangenotadvertise"] = "on"
        if substitute:
            result["subprefix"] = str(subnet(substitute, "subprefix", version=4))
        return result

    def _add(self):
        if "area" not in self.obj:
            if self.target_elt is None:
                self.module.fail_json(msg="area is required to create an OSPF area")
        else:
            area = area_number(self.obj["area"])
            for entry in self.elements:
                if entry is self.target_elt:
                    continue
                current = entry.findtext("area")
                if current:
                    try:
                        area_id(current, "area")
                    except ValueError:
                        continue
                    if area_number(current) == area:
                        self.module.fail_json(msg="This OSPF area is already configured under another description")
        super()._add()


def main():
    module = AnsibleModule(
        argument_spec=FRR_OSPF_AREA_ARGUMENT_SPEC,
        supports_check_mode=True,
    )
    pfmodule = PFSenseFRROspfAreaModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == "__main__":
    main()
