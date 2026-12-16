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

The suite exercises local `config.xml`. If Nexus is installed, the playbook
stops it and disables its startup inside the disposable overlay, then verifies
that Nexus is no longer serving the configuration.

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
Use a new or empty `--output` directory for each image. Pass
`--expected-version` with the guest's exact `/etc/version` value to check the
image, for example `--expected-version 26.10-BETA`. Use a distinct `--ssh-port`
for each concurrent run.

If your tests use `pfsensible.core`, install it with
`ansible-galaxy collection install 'pfsensible.core:>=0.7.2'` or set
`ANSIBLE_COLLECTIONS_PATH` to the directory containing its `ansible_collections`
tree. The runner searches the checkout under test first.

## Run in GitHub Actions

Set the repository Actions variable `PFSENSE_VM_MATRIX` to a nonempty JSON array
with one entry per prepared image. For example, replace the URLs and checksum
placeholders below with your own.

```json
[
  {
    "version": "2.9.1-RELEASE",
    "url": "https://images.example.org/pfsense-2.9.1.qcow2.xz",
    "sha256": "<SHA-256 of the downloaded 2.9.1 image>"
  },
  {
    "version": "26.10-BETA",
    "url": "https://images.example.org/pfsense-26.10-beta.qcow2.xz",
    "sha256": "<SHA-256 of the downloaded 26.10 beta image>"
  }
]
```

Use the exact value from `/etc/version`, including the suffix, and give each
entry a unique version. Each job verifies the booted guest version and uploads
`pfsense-system-evidence-<version>`. A failure leaves the other jobs running.

For a single image, leave `PFSENSE_VM_MATRIX` unset and set the repository
Actions variables `PFSENSE_VM_IMAGE_URL` and `PFSENSE_VM_IMAGE_SHA256`. The job
skips when both the matrix and single-image URL are unset. Each URL must use
HTTPS and each SHA-256 must be for the downloaded file, before decompression.
Downloads can be uncompressed qcow2 images or compressed with gzip or xz.
Set the optional `PFSENSE_PACKAGE` Actions variable to override the inferred
package name.
