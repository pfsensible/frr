# pfSense system tests

The playbook installs `pfSense-pkg-frr` if needed and configures IPv4 OSPF
in area 0 on the disposable VM's LAN. It checks that `ospfd` reports the
configured router ID and an active LAN interface, then captures an outbound
OSPFv2 Hello. A second router is needed to test neighbor adjacency and route
exchange.

## Appliance image

Reuse a prepared `pfsensible.core` test image, or prepare a dedicated disposable
pfSense VM with a BIOS boot, a VirtIO disk, WAN on `vtnet0` using DHCP, and LAN on
`vtnet1` at `192.168.100.2/24`. Enable SSH with root public-key login. The guest
needs PF, `/usr/local/bin/php`, and Python 3.7–3.12 under `/usr/local/bin`.

Install `files/seed.sh` in the guest as `/usr/local/etc/rc.d/pfsensible-ci.sh`
with mode `0700`, and create `/root/pfsensible-ci-appliance`. At boot, the script
reads the run's generated SSH public key from the seed CD. Shut down the guest
and export a self-contained qcow2 image. Use synthetic configuration and keep
production credentials out of the image.

## Package selection

The runner reads the collection name from `galaxy.yml` and defaults to
`pfSense-pkg-<name>`. For example, `pfsensible.frr` uses `pfSense-pkg-frr`.
If the package name differs from the collection name, pass its exact name with
`--package` or set `PFSENSE_PACKAGE`. Use `--package ''` with an image that
already has FRR installed to skip package setup and keep the WAN isolated.

When a package is selected, the runner allows outbound traffic on the VM's WAN.
If the package is missing, the guest's configured repository must provide it and
its dependencies for the image's release. The playbook forces a catalogue
refresh before installing, allows the install command to refresh stale
catalogues, and retries transient failures. It checks the package registration
in `config.xml` and reruns the native post-install hook if registration is missing.

## Run locally

Install the host packages listed in `apt-packages.txt` and install the Python
requirements. Pass an uncompressed image to the runner.

```sh
python3 -m pip install -r tests/system/requirements.txt
python3 tests/system/run.py --image /path/to/pfsense-ci.qcow2
```

The runner boots a temporary overlay and writes logs to `tests/output/system`.
For another run, use `--output` to select a new or empty directory.

If your tests use `pfsensible.core`, install it with
`ansible-galaxy collection install 'pfsensible.core:>=0.7.2'` or set
`ANSIBLE_COLLECTIONS_PATH` to the directory containing its `ansible_collections`
tree. The runner searches the checkout under test first.

## Run in GitHub Actions

Set the repository Actions variables `PFSENSE_VM_IMAGE_URL` to an HTTPS URL
and `PFSENSE_VM_IMAGE_SHA256` to the SHA-256 of the downloaded file. The download
may be an uncompressed qcow2 image or one compressed with gzip or xz. The job
skips when the URL is unset and uploads its logs as `pfsense-system-evidence`.
Set the optional `PFSENSE_PACKAGE` Actions variable to override the inferred
package name.
