"""Build a DarkLive plug-in map from a rack saved after a manual Configure.

For VST3 plug-ins whose ParameterIds cannot be probed (hashed or sparse ids: RC-20, ShaperBox 3):
1. In Live: Configure the plug-in, touch every wanted control, Group it (Audio Effect Rack), save the rack.
2. Keep the configured plug-in loaded in that rack and run:

   .venv\\Scripts\\python installers\\map_from_rack.py --rack "<...>.adg" \\
       --device "song.tracks[4].devices[2].chains[0].devices[0]" --map "<User Library>\\DarkLive\\Maps\\<key>_vst3.json"

The map file must already exist (live_plugin_param_map writes it with the identity and the full name list);
its `parameters` are replaced by [name, ParameterId] pairs: rack XML `Index` i = Live parameter i + 1.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
from darklive_mcp.client import BridgeClient  # noqa: E402

PAIR = re.compile(r'<Index Value="(\d+)" />\s*<VisualIndex Value="\d+" />\s*<ParameterId Value="(-?\d+)" />')


def live_names(client: BridgeClient, device: str) -> dict[int, str]:
    names: dict[int, str] = {}
    offset = 0
    while True:
        page = client.request("devices.parameters", {"device": device, "offset": offset,
                                                     "limit": 200, "detail": "minimal"})
        for p in page["parameters"]:
            names[p["index"]] = p["name"]
        if not page.get("next_offset"):
            return names
        offset = page["next_offset"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rack", required=True)
    ap.add_argument("--device", required=True, help="LOM path of the configured plug-in")
    ap.add_argument("--map", required=True)
    ap.add_argument("--config", default=str(Path.home() / ".darklive" / "config.json"))
    args = ap.parse_args()

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    config.setdefault("host", "127.0.0.1")
    names = live_names(BridgeClient.from_config(config), args.device)
    xml = gzip.open(args.rack).read().decode("utf-8")
    pairs = [[names[int(i) + 1], int(pid)] for i, pid in PAIR.findall(xml)]

    path = Path(args.map)
    data = json.loads(path.read_text(encoding="utf-8"))
    got = {n for n, _ in pairs}
    data.update(parameters=pairs, count=len(pairs),
                missing=[n for n in data.get("missing", []) if n not in got],
                source="ParameterIds read from a rack saved after a manual Configure",
                created=time.strftime("%Y-%m-%d %H:%M:%S"))
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print("%d parameters -> %s" % (len(pairs), path))


if __name__ == "__main__":
    main()
