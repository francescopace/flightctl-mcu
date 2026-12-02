#!/usr/bin/env python3
"""Upgrade the kind Helm release, preserving the lab's UI route if present."""
import json
import os
from pathlib import Path
import subprocess
import sys


context = "kind-flightctl"
namespace = "flightctl"
route = subprocess.check_output([
    "kubectl", "--context", context, "-n", namespace, "get", "httproute",
    "flightctl-ui", "--ignore-not-found", "-o", "json",
], text=True)
rules = json.loads(route)["spec"].get("rules", []) if route.strip() else []
helm = [
    "helm", "upgrade", "flightctl", "oci://quay.io/flightctl/charts/flightctl",
    "--version", sys.argv[1], "--kube-context", context, "-n", namespace,
    "--reset-then-reuse-values",
]
if any(backend["name"] == "lab-basic-ui"
       for rule in rules for backend in rule.get("backendRefs", [])):
    # The chart hardcodes the UI backend. Render the live rules into the
    # release so Helm applies them in the same operation as the upgrade.
    os.environ["FC_LAB_UI_RULES"] = json.dumps(rules)
    plugins = Path(__file__).resolve().parent / "helm-plugins"
    version = subprocess.check_output(["helm", "version", "--short"], text=True)
    if version.startswith("v3."):
        renderer = str(plugins / "lab-ui" / "render.py")
    else:
        os.environ["HELM_PLUGINS"] = str(plugins)
        renderer = "lab-ui"
    helm.extend(["--post-renderer", renderer])

os.execvp("helm", [*helm, *sys.argv[2:]])
