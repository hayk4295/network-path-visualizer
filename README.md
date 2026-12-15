# Network Path Visualizer

Turn an already captured, normalized network path into a local HTML report.
This is an offline viewer. It never runs traceroute, looks up names, or contacts
a device. The example uses imaginary hops at documentation-only IP addresses.

Requires Python 3.9+ and no dependencies. Run from this directory:

    python path_view.py example-route.json path-report.html
    python -m unittest -v

Open `path-report.html` in a browser. TTL 2 shows probes that received no reply;
TTL 3 was not captured at all. TTL 4 has two alternative responders and one
probe without a reply. RTT means round-trip time and is shown for each replying
probe. The report does not infer links or routing changes from adjacent rows,
and a nonresponse alone does not prove a forwarding fault.

## Input

Supply a JSON object with a short `label` and a list of `hops`. Each hop has a
unique integer `ttl` (1–255) and a `probes` list in capture order. Each probe is
either `null` (no reply) or an object with an IPv4/IPv6 `address` and an
`rtt_ms` number. Omit TTL rows that were never captured. Input files and
existing output files are never overwritten. Exit 0 means report written,
1 means bad data or a file error, and 2 means invalid command arguments.

Use sanitized captures: the report intentionally includes addresses and RTTs.
Its HTML has no scripts or external resources.

## Try it

Copy `example-route.json` to `my-capture.json`. Add a row for TTL 3 with one
`null` probe, then run `python path_view.py my-capture.json my-report.html`.
The missing TTL becomes a captured hop with no reply, while TTL 4 still lists
both responders. Explain why these two observations are not interchangeable.
