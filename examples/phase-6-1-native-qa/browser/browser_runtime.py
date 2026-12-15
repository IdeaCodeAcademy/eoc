"""Run optional Chrome UI proof after main QA in the same disposable Compose project."""

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import socketserver
import threading
import subprocess
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

SCRIPT = Path(__file__).resolve().parent
NATIVE = Path("/private/tmp/eoc-p61-native.v4ddOg/eoc_demo_asset_register")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def probe(args, *, data=None, timeout=75):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=False, timeout=timeout)


RELAY = """import os, socket, threading
with socket.create_connection(('127.0.0.1', 8069), timeout=45) as server:
    server.settimeout(95)
    def upload():
        try:
            while chunk := os.read(0, 65536):
                server.sendall(chunk)
            server.shutdown(socket.SHUT_WR)
        except OSError:
            pass
    threading.Thread(target=upload, daemon=True).start()
    while chunk := server.recv(65536):
        os.write(1, chunk)
"""


def loopback_relay(docker, container):
    command = [*docker, "exec", "-i", container, "python3", "-c", RELAY]

    class HTTPRelay(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(100)
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as child:
                def upload():
                    try:
                        while chunk := self.request.recv(65536):
                            child.stdin.write(chunk)
                            child.stdin.flush()
                    except OSError:
                        pass
                    finally:
                        child.stdin.close()

                threading.Thread(target=upload, daemon=True).start()
                try:
                    while chunk := child.stdout.read1(65536):
                        self.request.sendall(chunk)
                except OSError:
                    pass
                finally:
                    if child.poll() is None:
                        child.terminate()

    class HostRelay(socketserver.ThreadingTCPServer):
        daemon_threads = True

    relay = HostRelay(("127.0.0.1", 0), HTTPRelay)
    threading.Thread(target=relay.serve_forever, daemon=True).start()
    return relay


def main(scratch, output):
    scratch = scratch.resolve(strict=True)
    check(re.fullmatch(r"/private/tmp/eoc-p61f-docker\.[A-Za-z0-9]+", str(scratch)), "Unexpected Compose scratch")
    report = json.loads((scratch / "evidence/runtime-report.json").read_text())
    check(report["status"] == "PASS" and report["pinned_source"]["source_revision"] ==
          "3cd2912ec1fd23193316157c1fa0001226b5cda0", "Main QA must finish at the exact pin before browser smoke")
    existing = report["module_inventory"]["files"]
    listing = "".join(f"{digest}  {file}\n" for file, digest in sorted(existing.items()))
    check(hashlib.sha256(listing.encode()).hexdigest() == report["module_inventory"]["sha256"],
          "Module inventory digest does not match the validated runtime report")
    for owner in (NATIVE, scratch / "addons/eoc_demo_asset_register"):
        actual = {path.relative_to(owner).as_posix() for path in owner.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}
        check(actual == existing.keys(), "Mounted module has unexpected files")
        for file, digest in existing.items():
            path = owner / file
            check(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                  f"Changed module input {file}")
    project, db = report["compose_project"], report["database_name"]
    check(re.fullmatch(r"eoc_p61f_native_[a-z0-9]+", project), "Unexpected Compose name")
    check(re.fullmatch(r"eoc_p61f_asset_[a-z0-9_]+", db), "Unexpected database")
    check(report.get("host_ports") == [], "Unexpected prior port metadata")
    password = (scratch / "throwaway.env").read_text().strip().split("=", 1)[1]
    check(re.fullmatch(r"[a-f0-9]{28,}", password), "Unexpected temporary DB credential format")
    docker = [shutil.which("docker") or "/usr/local/bin/docker", "--context", "desktop-linux"]
    compose = docker + ["compose", "--env-file", str(scratch / "throwaway.env"), "-f", str(scratch / "compose.yaml"),
                        "-p", project]
    config = ["--db_host=db", "--db_user=eoc_qa", f"--db_password={password}", "--db_port=5432",
              "--addons-path=/opt/community/odoo/addons,/opt/community/addons,/mnt/native-addons",
              "-d", db, "--db-filter=^" + db + "$", "--no-database-list", "--without-demo", "--max-cron-threads=0"]
    token = secrets.token_hex(5)
    fixture = {
        "database": db, "prefix": "EocUi" + token,
        "operator": {"login": "eoc_ui_operator_" + token, "password": secrets.token_hex(16)},
        "outsider": {"login": "eoc_ui_outsider_" + token, "password": secrets.token_hex(16)},
    }
    secret_strings = (password, fixture["operator"]["password"], fixture["outsider"]["password"])
    def sanitized(value):
        for secret in secret_strings:
            value = value.replace(secret, "<redacted>")
        return value
    seed_source = ("UI_SETUP = " + repr(fixture) + "\n" + (SCRIPT / "seed.py").read_text()).encode()
    seed = probe(compose + ["run", "--rm", "--no-deps", "-T", "odoo", "shell", "--no-http", *config], data=seed_source)
    seed_log = sanitized(seed.stdout.decode(errors="replace"))
    check(seed.returncode == 0, "Browser seed failed: " + sanitized(seed.stderr.decode(errors="replace"))[-1200:])
    markers = [line.split("=", 1)[1] for line in seed_log.splitlines() if line.startswith("EOC_BROWSER_SEED=")]
    check(len(markers) == 1, "Browser seed marker missing")
    seed_records = json.loads(markers[0])
    browser_container = project + "_browser_" + token
    invocation = compose + [
        "run", "--detach", "--no-deps", "--name", browser_container,
        "odoo",
        "--http-interface=127.0.0.1", "--http-port=8069", *config,
    ]
    no_proxy = build_opener(ProxyHandler({}))
    evidence = {
        "status": "FAIL", "module_sha256": report["module_inventory"]["sha256"],
        "source_revision": report["pinned_source"]["source_revision"], "database": db,
        "compose_project": project, "main_qa_had_no_host_ports": True,
        "verified_port_bind": None, "synthetic_assets": seed_records["records"],
        "workspace_native_module_writes": False,
    }
    relay = None
    try:
        launched = probe(invocation, timeout=50)
        check(launched.returncode == 0, "Loopback Odoo container failed: " + sanitized(launched.stderr.decode(errors="replace"))[-1200:])
        observed = probe(docker + ["port", browser_container], timeout=10)
        check(observed.returncode == 0 and not observed.stdout.strip(), "Disposable container has a published port")
        relay = loopback_relay(docker, browser_container)
        check(relay.server_address[0] == "127.0.0.1", "Unsafe HTTP relay bind")
        binding = "127.0.0.1:" + str(relay.server_address[1])
        evidence["verified_port_bind"] = binding
        evidence["container_published_ports"] = []
        evidence["transport"] = "temporary host loopback TCP relay over docker exec to container loopback"
        origin = "http://" + binding
        for _ in range(70):
            try:
                with no_proxy.open(origin + "/web/login?db=" + db, timeout=2) as response:
                    if response.status == 200:
                        break
            except (OSError, URLError):
                time.sleep(0.5)
        else:
            raise TimeoutError("Disposable loopback Odoo server never reached HTTP ready")
        executed = probe([shutil.which("node") or "node", str(SCRIPT / "smoke.mjs")],
                         data=json.dumps(dict(fixture, seed=seed_records, origin=origin)).encode(), timeout=190)
        try:
            observed_js = json.loads(executed.stdout)
        except ValueError as error:
            raise RuntimeError("Chrome did not emit structured evidence: " +
                               sanitized(executed.stderr.decode(errors="replace"))[-1200:]) from error
        evidence["chrome_checks"] = observed_js
        check(executed.returncode == 0 and observed_js["status"] == "PASS",
              "Chrome did not finish all UI checks: " + observed_js.get("failure", "unknown failure"))
        evidence["status"] = "PASS"
    except Exception as error:
        evidence["failure"] = sanitized(str(error))
    finally:
        if relay is not None:
            relay.shutdown()
            relay.server_close()
            evidence["loopback_relay_closed"] = True
        probe(docker + ["stop", "-t", "6", browser_container], timeout=18)
        probe(docker + ["rm", browser_container], timeout=12)
        for _ in range(15):
            exists = probe(docker + ["ps", "-aq", "--filter", f"name=^{browser_container}$"], timeout=10)
            evidence["browser_container_removed"] = exists.returncode == 0 and not exists.stdout.strip()
            if evidence["browser_container_removed"]:
                break
            time.sleep(0.2)
        if not evidence["browser_container_removed"]:
            evidence["status"] = "FAIL"
        output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(json.dumps(evidence, indent=2, sort_keys=True))
    return int(evidence["status"] != "PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compose_scratch", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    raise SystemExit(main(args.compose_scratch, args.output))
