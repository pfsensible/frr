#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: pfsense_frr_ospf_interface
short_description: Manage pfSense FRR IPv4 OSPF interfaces
version_added: 0.1.0
description:
  - Manage pfSense FRR IPv4 OSPF interfaces.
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
      - Unique description used to identify the interface entry.
    required: true
    type: str
  state:
    description:
      - Whether the interface entry should exist.
    type: str
    default: present
    choices:
      - present
      - absent
  interface:
    description:
      - Assigned pfSense interface name or description, an enabled OpenVPN interface ID, or C(lo0). New entries default
        to C(lo0).
    type: str
  networktype:
    description:
      - OSPF network type. Use an empty string for the interface default.
    type: str
    choices:
      - ''
      - broadcast
      - non-broadcast
      - point-to-multipoint
      - point-to-point
  passive:
    description:
      - Advertise the interface network without forming adjacencies.
    type: bool
  mtuignore:
    description:
      - Skip the OSPF MTU mismatch check.
    type: bool
  metric:
    description:
      - Interface cost from 1 to 65535. Use an empty string for the automatic cost.
    type: str
  interfacearea:
    description:
      - Area as a dotted IPv4 address or a decimal integer from 0 to 4294967295. An empty string inherits the configured
        OSPF default area.
    type: str
  acceptfilter:
    description:
      - Prevent FRR from accepting routes covered by the interface subnet.
    type: bool
  authtype:
    description:
      - Authentication mode. Use an empty string to inherit area authentication or C(null) to explicitly disable it.
    type: str
    choices:
      - ''
      - digest
      - simple
      - 'null'
  password:
    description:
      - Authentication key, required for simple and digest authentication. Simple accepts up to 8 bytes and digest
        up to 16 bytes.
    type: str
  routerpriorityelections:
    description:
      - Designated router election priority from 0 to 255. Use an empty string for the default.
    type: str
  retransmitinterval:
    description:
      - Retransmit interval in seconds, from 3 to 65535. Use an empty string for the default.
    type: str
  hellointervalinseconds:
    description:
      - Hello interval in seconds, from 1 to 65535. Use an empty string for the default.
    type: str
  deadtimer:
    description:
      - Dead interval in seconds, from 1 to 65535. Use an empty string for the default.
    type: str
  minimalhello:
    description:
      - Hello messages per second, from 1 to 10. Clear custom hello and dead intervals before setting this option.
        Use an empty string to disable.
    type: str
  bfdenable:
    description:
      - Use BFD to monitor OSPF neighbors on the interface.
    type: bool
author:
  - Orion Poplawski (@opoplawski)
"""

EXAMPLES = r"""
- name: Configure OSPF on a point-to-point link
  pfsensible.frr.pfsense_frr_ospf_interface:
    descr: Transit link
    interface: opt1
    interfacearea: "0.0.0.0"
    networktype: point-to-point
    metric: "10"

- name: Remove the transit link entry
  pfsensible.frr.pfsense_frr_ospf_interface:
    descr: Transit link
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
    FrrEntryModule,
    FrrPasswordMixin,
    area_id,
    check_fields,
    interface_id,
    one_line,
)

FRR_OSPF_INTERFACE_ARGUMENT_SPEC = dict(
    descr=dict(required=True, type="str"),
    state=dict(type="str", default="present", choices=["present", "absent"]),
    interface=dict(type="str"),
    networktype=dict(
        type="str",
        choices=[
            "",
            "broadcast",
            "non-broadcast",
            "point-to-multipoint",
            "point-to-point",
        ],
    ),
    passive=dict(type="bool"),
    mtuignore=dict(type="bool"),
    metric=dict(type="str"),
    interfacearea=dict(type="str"),
    acceptfilter=dict(type="bool"),
    authtype=dict(type="str", choices=["", "digest", "simple", "null"]),
    password=dict(type="str", no_log=True),
    routerpriorityelections=dict(type="str"),
    retransmitinterval=dict(type="str"),
    hellointervalinseconds=dict(type="str"),
    deadtimer=dict(type="str"),
    minimalhello=dict(type="str"),
    bfdenable=dict(type="bool"),
)
INTERFACE_RANGES = dict(
    metric=(1, 65535),
    routerpriorityelections=(0, 255),
    retransmitinterval=(3, 65535),
    hellointervalinseconds=(1, 65535),
    deadtimer=(1, 65535),
    minimalhello=(1, 10),
)

# The package's generator emits null authentication only when password is nonempty.
NULL_AUTH_PLACEHOLDER = "unused for null authentication"


class PFSenseFRROspfInterfaceModule(FrrPasswordMixin, FrrEntryModule):
    @staticmethod
    def get_argument_spec():
        return FRR_OSPF_INTERFACE_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            package="FRR",
            name="pfsense_frr_ospf_interface",
            root="frrospfdinterfaces",
            node="config",
            key="descr",
            create_root=True,
            arg_route={"interface": {}},
            bool_style="on",
            bool_values={name: (None, "on") for name, spec in FRR_OSPF_INTERFACE_ARGUMENT_SPEC.items() if spec["type"] == "bool"},
        )

    def _add(self):
        creating = self.target_elt is None
        existing = {} if creating else self.pfsense.element_to_dict(self.target_elt)
        effective = dict(existing, **self.obj)
        try:
            check_fields(self.params, INTERFACE_RANGES)
            if creating or "interface" in self.obj:
                interface = interface_id(self.pfsense, effective.get("interface", "lo0"))
                if any(entry is not self.target_elt and entry.findtext("interface") == interface for entry in self.elements):
                    raise ValueError("This OSPF interface is already configured under another description")
                self.obj["interface"] = interface
            if creating or "interfacearea" in self.obj:
                area = effective.get("interfacearea", "")
                if area:
                    area_id(area, "interfacearea")
                elif not self.pfsense.root.findtext("installedpackages/frrospfd/config/defaultarea"):
                    raise ValueError("interfacearea is required when OSPF has no defaultarea")
            if any(field in self.obj for field in ("minimalhello", "deadtimer", "hellointervalinseconds")):
                if effective.get("minimalhello") and (effective.get("deadtimer") or effective.get("hellointervalinseconds")):
                    raise ValueError("minimalhello cannot be combined with deadtimer or hellointervalinseconds")
            if effective.get("authtype") != existing.get("authtype") or "password" in self.obj:
                self._validate_password(effective)
        except ValueError as error:
            self.module.fail_json(msg=str(error))
        super()._add()

    def _validate_password(self, effective):
        password = effective.get("password", "")
        authtype = effective.get("authtype", "")
        if "password" in self.obj:
            one_line(password, "password")
        if authtype in ("simple", "digest"):
            maximum = 8 if authtype == "simple" else 16
            if password in ("", "0") or len(password.encode("utf-8")) > maximum:
                raise ValueError(f"{authtype} authentication requires a password of 1 to {maximum} bytes")
            one_line(password, "password")
        elif authtype == "null" and password in ("", "0"):
            self.obj["password"] = NULL_AUTH_PLACEHOLDER
        elif not authtype and password == NULL_AUTH_PLACEHOLDER:
            self.obj["password"] = ""


def main():
    module = AnsibleModule(
        argument_spec=FRR_OSPF_INTERFACE_ARGUMENT_SPEC,
        supports_check_mode=True,
    )
    pfmodule = PFSenseFRROspfInterfaceModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == "__main__":
    main()
