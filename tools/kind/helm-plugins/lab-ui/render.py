#!/usr/bin/env python3
"""Keep the lab UI rules while taking hostnames and listeners from the chart."""
import json
import os
import re
import sys

import yaml


documents = re.split(r"(?m)(^---[ \t]*\n)", sys.stdin.read())
for index, document in enumerate(documents):
    if not re.search(r"(?m)^kind: HTTPRoute$", document):
        continue
    route = yaml.safe_load(document)
    if route["metadata"]["name"] == "flightctl-ui" and route["metadata"]["namespace"] == "flightctl":
        route["spec"]["rules"] = json.loads(os.environ["FC_LAB_UI_RULES"])
        documents[index] = yaml.safe_dump(route, sort_keys=False)

sys.stdout.write("".join(documents))
