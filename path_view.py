"""Render locally supplied hop summaries as static HTML."""
import argparse
from html import escape
import ipaddress
import json
import math
from pathlib import Path
import sys

MAX_INPUT = 1_000_000
MAX_TTL = 255


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def require_keys(obj, required, optional, label):
    if type(obj) is not dict or not required <= obj.keys() <= required | optional:
        raise ValueError(f"unexpected or missing fields in {label}")


def read_trace(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("input exceeds 1 MB")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    require_keys(doc, {"label", "hops"}, set(), "capture")
    label, records = doc["label"], doc["hops"]
    if type(label) is not str or not label.strip() or len(label) > 160:
        raise ValueError("label must be 1–160 characters")
    if type(records) is not list or not 1 <= len(records) <= MAX_TTL:
        raise ValueError("hops must be a nonempty list of at most 255 rows")
    hops = {}
    for row in records:
        require_keys(row, {"ttl", "probes"}, set(), "hop")
        ttl = row["ttl"]
        if type(ttl) is not int or not 1 <= ttl <= MAX_TTL or ttl in hops:
            raise ValueError("TTL must be unique and between 1 and 255")
        probes = row["probes"]
        if type(probes) is not list or not 1 <= len(probes) <= 32:
            raise ValueError(f"hop {ttl}: supply 1–32 probes")
        normalized = []
        for probe in probes:
            if probe is None:
                normalized.append(None)
                continue
            require_keys(probe, {"address", "rtt_ms"}, set(), f"probe at hop {ttl}")
            raw_address = probe["address"]
            if type(raw_address) is not str or "%" in raw_address:
                raise ValueError(f"hop {ttl}: expected an unscoped IP address")
            address = str(ipaddress.ip_address(raw_address))
            rtt = probe["rtt_ms"]
            if type(rtt) not in (int, float) or not 0 <= rtt <= 300_000 or not math.isfinite(rtt):
                raise ValueError(f"hop {ttl}: RTT must be a finite number from 0 to 300000")
            normalized.append((address, rtt))
        hops[ttl] = normalized
    return label.strip(), hops


def render(label, hops):
    rows = []
    for ttl in range(1, max(hops) + 1):
        probes = hops.get(ttl)
        if probes is None:
            rows.append(f'<tr><th scope="row">{ttl}</th><td>Not captured</td><td>—</td></tr>')
            continue
        responders = {}
        items = []
        timeouts = 0
        for probe in probes:
            if probe is None:
                timeouts += 1
                items.append("No reply")
            else:
                address, rtt = probe
                responders[address] = None
                items.append(f"<code>{escape(address)}</code> ({rtt:.3f} ms)")
        if not responders:
            status = "No replies"
        elif len(responders) > 1:
            status = f"{len(responders)} responders"
        else:
            status = "1 responder"
        if timeouts and responders:
            status += f" · {timeouts} without reply"
        ordered = "".join(f"<li>{item}</li>" for item in items)
        rows.append(f'<tr><th scope="row">{ttl}</th><td>{status}</td><td><ol>{ordered}</ol></td></tr>')
    page = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Network path capture</title>
<style>
body{font:1rem/1.5 system-ui,sans-serif;max-width:70ch;margin:2rem auto;padding:0 1rem;color:#173040;background:#fbfeff}
table{width:100%;border-collapse:collapse}th,td{text-align:left;vertical-align:top;border-bottom:1px solid #b7cbd3;padding:.5rem}
thead{background:#d8eef4}ol{margin:0;padding-inline-start:1.5rem}code{overflow-wrap:anywhere}
</style>
<main>
<h1>Network path capture</h1>
<p>Capture: {label}</p>
<p>RTT is round-trip time to a responding address. No reply does not prove loss at a router. Replies at adjacent TTLs are not proof that those two responders connect.</p>
<table>
<caption>Hops and probes in capture order within each TTL</caption>
<thead><tr><th scope="col">TTL</th><th scope="col">Observation</th><th scope="col">Probes</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</main>
</html>
"""
    # Replace each placeholder exactly once; the CSS uses literal braces.
    before, remainder = page.split("{label}", 1)
    middle, after = remainder.split("{rows}", 1)
    return before + escape(label) + middle + "\n".join(rows) + after


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="normalized JSON capture")
    parser.add_argument("output", type=Path, help="new local HTML file")
    args = parser.parse_args(argv)
    try:
        label, hops = read_trace(args.input)
        page = render(label, hops)
        with args.output.open("x", encoding="utf-8") as file:
            file.write(page)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"path-view: {exc}", file=sys.stderr)
        return 1
    captured, gaps = len(hops), max(hops) - len(hops)
    print(f"Wrote {args.output}: {captured} captured TTL(s), {gaps} gap(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
