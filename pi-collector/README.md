# Raspberry Pi Zero 2 W collector

This headless collector uses the existing `isdttool` HID implementation. It sends only the C4 channel metrics query (`DE`) and optional sensor query (`F8`), stores every response and timing record in SQLite, and offers a read-only HTTP batch endpoint for the Android app.

## What it records

Each database row has a persistent ID, session ID, query type, UTC request and response times, monotonic timestamps, round-trip time, requested channel, unescaped response payload in hex, the existing parser's decoded fields, and any timeout or parse error.

Treat stock-firmware polling as a baseline, not a decisive measurement. The response has no ADC sample timestamp, so a Pi request timestamp cannot distinguish a fresh conversion from a cached report. Existing captures show about 9–12 ms response latency per query, which could return several replies during the reported ~65 ms interruption; it still cannot prove every internal ADC update was observed. A missing dip in the polled reports therefore does not rule out an interruption. Start with one active channel; polling all four spreads the requests across channels.

## Install on the Pi

From a checkout of this repository, install the project and run the collector:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
python pi-collector/collector.py --db "$HOME/c4-capture.sqlite3"
```

The default is channel 0, maximum response-paced polling, and one F8 sensor report per second. To poll another slot, use `--channels 1`. To cycle all slots, use `--channels 0 1 2 3`. Disable the F8 query with `--sensor-interval 0`.

The USB interface must be available to the account running the collector. The project README has an example udev rule for the shared C4 USB ID; use a group-owned rule with the least access needed rather than its broad `0666` example. The device must be in normal app mode; the collector refuses bootloader mode.

## Android batch interface

The read-only API is local-only by default:

- `GET /v1/health`
- `GET /v1/samples?after=0&limit=500`

The app should persist the last returned `id`, then request the next batch with `after=<last-id>`. SQLite keeps rows across collector restarts, so the app can catch up after a network interruption. Both endpoints return JSON; there are no charger-control routes.

For LAN access, generate a token on the Pi, store it in a file readable only by the collector account, then bind the API to the Pi's network interface. For example:

```sh
mkdir -p "$HOME/.config"
chmod 700 "$HOME/.config"
umask 077
python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$HOME/.config/c4-pi-token"
python pi-collector/collector.py --db "$HOME/c4-capture.sqlite3" \
  --listen 0.0.0.0 --token-file "$HOME/.config/c4-pi-token"
```

Clients send `Authorization: Bearer <token>`. The token is never returned by the API. Bind to a LAN address only on a network the user trusts.

## Scope

The Pi is the charger's sole USB host while collecting. The Android app reads batches from the Pi over the network; it cannot simultaneously claim the charger's USB interface. This collector does not alter firmware, calibration, settings, or charging state. A timestamped firmware-side ring buffer and batch-read command in a separate experimental firmware copy is the next step for decisive timing, whether or not DE polling appears to show the interruption. The Pi API already provides durable batch IDs for Android to drain that buffer without losing data after network interruptions.
