#!/usr/bin/env python3
"""Writes a device's fc_creds partition: what it needs to reach Flight Control.

    tools/provision.py --port /dev/cu.usbmodem1101      write it to a board
    tools/provision.py --image flash.bin                put it into a merged flash image (emulator)
    tools/provision.py --out creds.bin                  just the partition
    tools/provision.py --format nuttx --out factory.bin  for a NuttX Espressif board
    tools/provision.py --format zephyr --image flash.bin    for the Zephyr build (port/zephyr/)
    tools/provision.py --format zephyr --board esp32s3_devkitc_procpu --port /dev/cu.usbmodem1101
                                                         a Zephyr build on an Espressif board

Contents (NVS namespace "fc"):
  ca, enroll_crt, enroll_key   from --secrets (default .secrets, see tools/enrollment.sh)
  signing_pub                  from --secrets/signing.pub, if there (tools/signing/keygen.sh);
                               without it the device does not check image signatures
  server_host, server_port     --server HOST[:PORT]; default: port/espidf/sdkconfig.local,
                               else agent-api.<this machine's LAN IP>.nip.io:8443
  labels                       --labels k=v,k=v; default: site=lab,os=<format> (ESP-IDF can override in sdkconfig.local)
  wifi_ssid, wifi_pass         --wifi-ssid / --wifi-password, or $WIFI_SSID / $WIFI_PASSWORD;
                               if not given, the device uses the WiFi it was built with
  prov_pop                     --pop SECRET (8+ characters): with no WiFi, the device opens a
                               provisioning access point where an installer sets it in the field
                               (esp_prov or Espressif's provisioning app); the secret proves
                               they hold the device. See docs/PROVISIONING.md.

--format zephyr writes the partition the Zephyr application reads instead: "FCC1", a length,
and a JSON object with the same fields. Its place in the flash comes from the
board's overlay, port/zephyr/boards/<--board>.overlay (default native_sim_native_64, whose flash
image is the file given to zephyr.exe --flash=).
--format nuttx uses FCC1 in a 16 KiB partition at 0x2fc000 on the supported Espressif boards.
It requires the application signing public key and factory Wi-Fi credentials.

The firmware is the same for every installation: change the credentials, not the build.
The ESP-IDF partition is generated with its NVS partition generator: the pip package
esp-idf-nvs-partition-gen when it is installed, else the generator in the espressif/idf
image ($IDF_IMAGE, default espressif/idf:v6.1.1). It holds the enrollment key: treat the output
like the key itself.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
IDF_IMAGE = os.environ.get("IDF_IMAGE", "espressif/idf:v6.1.1")


def partition(path=os.path.join(ROOT, "port", "espidf", "partitions.csv")):
    """Offset and size of fc_creds in port/espidf/partitions.csv."""
    with open(path) as f:
        for line in f:
            cols = [c.strip() for c in line.split("#")[0].split(",")]
            if cols[0] == "fc_creds":
                return int(cols[3], 0), int(cols[4], 0)
    sys.exit("no fc_creds partition in port/espidf/partitions.csv")


def sdkconfig_local(key, path=os.path.join(ROOT, "port", "espidf", "sdkconfig.local")):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        for line in f:
            m = re.match(rf'CONFIG_{key}=("?)(.*)\1\s*$', line.strip())
            if m:
                return m.group(2)
    return None


def default_labels(port_format):
    if port_format == "esp-idf":
        return sdkconfig_local("FC_LABELS") or "site=lab,os=esp-idf"
    return f"site=lab,os={port_format}"


def local_ip():
    out = subprocess.run(["bash", "-c", f"source '{ROOT}/deploy/local-ip.sh'; local_ip"],
                         capture_output=True, text=True)
    return out.stdout.strip()


def build_partition(args, size):
    secrets = os.path.abspath(args.secrets)
    values = {}
    for key, name in (("ca", "ca.crt"), ("enroll_crt", "enroll.crt"), ("enroll_key", "enroll.key"),
                      ("signing_pub", "signing.pub")):
        path = os.path.join(secrets, name)
        if not os.path.exists(path):
            if key == "signing_pub":
                print("warning: no signing.pub, the device will not check image signatures", file=sys.stderr)
                continue
            sys.exit(f"{path} missing (tools/enrollment.sh creates it)")
        with open(path, encoding="utf-8", newline="") as f:
            values[key] = f.read()
    host, port = args.server.rsplit(":", 1) if ":" in args.server else (args.server, "8443")
    values.update(server_host=host, labels=args.labels)
    if args.wifi_ssid:
        values["wifi_ssid"] = args.wifi_ssid
        if args.wifi_password:
            values["wifi_pass"] = args.wifi_password
    if args.pop:
        values["prov_pop"] = args.pop

    # Give the generator the credentials through stdin and collect its binary
    # from stdout. Both routes use the same encoder and need no staging files.
    encoder = os.path.join(ROOT, "tools", "provision-nvs.py")
    if importlib.util.find_spec("esp_idf_nvs_partition_gen") is not None:
        cmd = [sys.executable, encoder]
    else:
        cmd = ["docker", "run", "--rm", "-i", "--network=none", "-v", f"{encoder}:/encoder.py:ro",
               "--entrypoint", "bash", IDF_IMAGE, "-c",
               '. "$IDF_PATH/export.sh" >&2 && exec python /encoder.py']
    gen = subprocess.run(cmd, input=json.dumps([size, int(port), values]).encode(),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if gen.returncode or len(gen.stdout) != size:
        sys.exit(f"NVS partition generation failed (expected {size} bytes, exit {gen.returncode})")
    print(f"fc_creds: {host}:{port}, labels {args.labels}, "
          f"signing key {'yes' if 'signing_pub' in values else 'no'}, "
          f"WiFi {'provisioned' if args.wifi_ssid else 'set in the field' if args.pop else 'from the build'}")
    return gen.stdout


def zephyr_partition(board):
    """Offset and size of the fc_creds partition in the board's overlay."""
    path = os.path.join(ROOT, "port", "zephyr", "boards", f"{board}.overlay")
    if not os.path.exists(path):
        sys.exit(f"no {path}")
    with open(path) as f:
        m = re.search(r'label\s*=\s*"fc_creds";\s*reg\s*=\s*<\s*(\w+)\s+(\w+)\s*>', f.read())
    if not m:
        sys.exit(f"no fc_creds partition in {path}")
    return int(m.group(1), 0), int(m.group(2), 0)


def build_fcc1_partition(args, size):
    """Build the FCC1 factory partition shared by Zephyr and NuttX."""
    secrets = os.path.abspath(args.secrets)
    creds = {}
    for key, name in (("ca", "ca.crt"), ("enroll_crt", "enroll.crt"), ("enroll_key", "enroll.key")):
        if not os.path.exists(os.path.join(secrets, name)):
            sys.exit(f"{secrets}/{name} missing (tools/enrollment.sh creates it)")
        with open(os.path.join(secrets, name)) as f:
            creds[key] = f.read()
    if os.path.exists(os.path.join(secrets, "signing.pub")):
        with open(os.path.join(secrets, "signing.pub")) as f:
            creds["signing_pub"] = f.read()
    elif args.format == "nuttx":
        sys.exit("NuttX requires signing.pub to verify applications")
    else:
        print("warning: no signing.pub, the device will not check image signatures", file=sys.stderr)
    host, port = args.server.rsplit(":", 1) if ":" in args.server else (args.server, "8443")
    creds["server_host"] = host
    creds["server_port"] = int(port)
    creds["labels"] = dict(kv.split("=", 1) for kv in args.labels.split(",") if "=" in kv)
    # Boards with WiFi (native_sim uses the host's network): the network given
    # here; else, with a proof of possession, the one an installer gives in the
    # field; else the one in port/espidf/sdkconfig.wifi, your desk's.
    ssid, password, where = args.wifi_ssid, args.wifi_password, "given"
    if args.pop:
        creds["prov_pop"] = args.pop
    wired_network = args.format == "nuttx" and args.board in ("nucleo-f767zi", "nucleo-f767zi-eth", "nrf7002dk")
    if wired_network:
        if args.board in ("nucleo-f767zi", "nucleo-f767zi-eth"):
            creds["storage_format"] = "nuttx-nvs"
        ssid = None
    if not wired_network and not ssid and not args.pop and (args.format == "nuttx" or not args.board.startswith(("native_sim", "nucleo_f767zi"))):
        wifi = os.path.join(ROOT, "port", "espidf", "sdkconfig.wifi")
        ssid, password, where = sdkconfig_local("FC_WIFI_SSID", wifi), sdkconfig_local("FC_WIFI_PASSWORD", wifi), wifi
    if args.format == "nuttx" and not wired_network and not ssid:
        sys.exit("NuttX requires a Wi-Fi SSID")
    if ssid:
        creds["wifi_ssid"] = ssid
        creds["wifi_pass"] = password or ""
        print(f"WiFi network: {where if where != 'given' else 'from the command line'}")
    elif args.pop:
        print("WiFi network: set in the field (access point FC-xxxxxx, --pop)")
    body = json.dumps(creds, separators=(",", ":")).encode()
    data = b"FCC1" + len(body).to_bytes(4, "little") + body
    if len(data) > size:
        sys.exit(f"credentials are {len(data)} bytes, the partition holds {size}")
    print(f"fc_creds ({args.format}): {host}:{port}, labels {args.labels}, "
          f"signing key {'yes' if 'signing_pub' in creds else 'no'}")
    return data + b"\xff" * (size - len(data))


def write_provisioned_file(path, data, offset=None):
    """Publish a private partition or patched image only once it is complete."""
    path = os.path.realpath(path)
    if os.path.exists(path) and not stat.S_ISREG(os.stat(path).st_mode):
        sys.exit(f"expected a regular file: {path}")
    # Even an already-open descriptor for a previously shared image must
    # keep pointing at the original, unprovisioned contents.
    out = tempfile.NamedTemporaryFile(mode="wb", dir=os.path.dirname(path), delete=False)
    try:
        with out:
            if offset is not None:
                with open(path, "rb") as src:
                    shutil.copyfileobj(src, out)
                if out.tell() < offset:
                    out.write(b"\xff" * (offset - out.tell()))
                out.seek(offset)
            out.write(data)
        os.replace(out.name, path)
    except BaseException:
        os.unlink(out.name)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--format", choices=("esp-idf", "zephyr", "nuttx"), default="esp-idf")
    p.add_argument("--board", help="Zephyr board (default native_sim_native_64) or NuttX board profile (see port/nuttx/build.sh)")
    p.add_argument("--secrets", default=os.path.join(ROOT, ".secrets"))
    p.add_argument("--server")
    p.add_argument("--labels")
    p.add_argument("--wifi-ssid", default=os.environ.get("WIFI_SSID"))
    p.add_argument("--wifi-password", default=os.environ.get("WIFI_PASSWORD"))
    p.add_argument("--pop", default=os.environ.get("PROV_POP"),
                   help="proof of possession for provisioning in the field (8+ characters)")
    dest = p.add_mutually_exclusive_group(required=True)
    dest.add_argument("--port", help="serial port of the board to write")
    dest.add_argument("--image", help="merged flash image to patch")
    dest.add_argument("--out", help="file to write the partition to")
    args = p.parse_args()
    if not args.server:
        host = sdkconfig_local("FC_SERVER_HOST") or f"agent-api.{local_ip()}.nip.io"
        args.server = f"{host}:{sdkconfig_local('FC_SERVER_PORT') or 8443}"
    if not args.labels:
        args.labels = default_labels(args.format)
    if args.pop is not None and not 8 <= len(args.pop) <= 63:
        p.error("--pop: 8 to 63 characters (it is also the provisioning access point's password)")

    if args.format == "nuttx":
        boards = ("esp32-devkitc", "esp32-devkitc-rev1", "esp32c3-devkit", "esp32c5-devkitc", "esp32c6-devkitc",
                  "esp32s3-n4r2", "esp32s3-n8r8", "esp32s3-n16r8", "pico2w", "nucleo-f767zi", "nucleo-f767zi-eth", "nrf7002dk")
        if args.board and args.board not in boards:
            p.error("unsupported NuttX board profile")
        if args.pop:
            p.error("NuttX requires factory Wi-Fi credentials")
        if args.board in ("pico2w", "nucleo-f767zi", "nucleo-f767zi-eth", "nrf7002dk") and args.port:
            p.error("use --out or --image for Arm boards")
        offset = {"pico2w": 0x300000, "nucleo-f767zi": 0x20000, "nucleo-f767zi-eth": 0x20000, "nrf7002dk": 0xfc000}.get(args.board, 0x2FC000)
        size = 0x4000
        data = build_fcc1_partition(args, size)
    elif args.format == "zephyr":
        args.board = args.board or "native_sim_native_64"
        if args.port and not args.board.startswith("esp32"):
            p.error("--format zephyr --port: Espressif boards only (esptool); for the others --image or --out")
        offset, size = zephyr_partition(args.board)
        data = build_fcc1_partition(args, size)
    else:
        offset, size = partition()
        data = build_partition(args, size)
    if args.out:
        write_provisioned_file(args.out, data)
    elif args.image:
        write_provisioned_file(args.image, data, offset)
        print(f"written into {args.image} at {offset:#x}")
    else:
        with tempfile.NamedTemporaryFile(suffix=".bin") as f:
            f.write(data)
            f.flush()
            subprocess.run(["esptool", "-p", args.port, "--before", "default-reset", "--after", "watchdog-reset",
                            "write-flash", f"{offset:#x}", f.name], check=True)


if __name__ == "__main__":
    main()
