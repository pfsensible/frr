# Ansible Collection - pfsensible.frr

This is a set of modules to allow you to configure FRR on pfSense firewalls with ansible.

## Installation using ansible galaxy

This collection requires ansible-core 2.14 or later.

To install:

```
ansible-galaxy collection install pfsensible.frr
```

Optionally, you can specify the path of the collection installation with the `-p` option.

```
ansible-galaxy collection install pfsensible.frr -p ./collections
```

Additionally, you can set the `collections_paths` option in your `ansible.cfg` file to automatically designate install locations.

```ini
# ansible.cfg
[defaults]
collections_paths=collections
```

## Configuration

Current versions of ansible should automatically detect the version of Python on the pfSense system.  If Python discovery fails, you can set
ansible_python_interpreter in your playbook or hosts vars, e.g.:

```
ansible_python_interpreter: /usr/local/bin/python3.11
```

Modules must run as root in order to make changes to the system.  By default pfSense does not have sudo capability so `become` will not work.  You can install it with:
```
  - name: "Install packages"
    package:
      name:
        - pfSense-pkg-sudo
      state: present
```
and then configure sudo so that your user has permission to use sudo.

This package assumes that the FRR pfSense package has been installed.
```
  - name: Install the pfSense FRR package
    package:
      name:
        - pfSense-pkg-frr
      state: present
```

## Modules

When updating an existing object, omit any options whose saved values you want to keep. Use the explicit clearing
values documented by each module to remove settings. Options that replace entire lists apply to the full list when supplied.

The following modules are currently available:

* [pfsense_frr](plugins/modules/pfsense_frr.py) manages FRR Global and Zebra settings, including route handling.
* [pfsense_frr_bgp](plugins/modules/pfsense_frr_bgp.py) manages BGP router settings, redistribution, and announced networks.
* [pfsense_frr_bgp_advanced](plugins/modules/pfsense_frr_bgp_advanced.py) manages BGP advanced settings, including aggregate addresses, dampening, and best path selection.
* [pfsense_frr_bgp_neighbor](plugins/modules/pfsense_frr_bgp_neighbor.py) manages BGP neighbors and peer groups, including passwords, filters, and timers.
* [pfsense_frr_ospf](plugins/modules/pfsense_frr_ospf.py) manages IPv4 OSPF, including networks and redistribution.
* [pfsense_frr_ospf_area](plugins/modules/pfsense_frr_ospf_area.py) manages areas, route filtering, and area summaries.
* [pfsense_frr_ospf_interface](plugins/modules/pfsense_frr_ospf_interface.py) manages interface settings, authentication, and timers.
* [pfsense_frr_prefix_list](plugins/modules/pfsense_frr_prefix_list.py) manages IPv4 and IPv6 prefix lists and their entries.

## License

GPLv3.0 or later
