# Evidence and reproducibility

This initial publication contains the corrected 43-page report, independently written reproduction scripts and derived plot data. No new hardware experiments were performed for publication. The archived PDF was rebuilt with the thermal timing clarification and an attribution in the resource atlas caption; the source report otherwise retains its scope. The four CSVs contain relative times, measurements and summary counts, not unique unit identifiers, raw USB packets or camera metadata. Full raw capture/replay and Ghidra exports are not included. Missing public inputs must not be interpreted as independently verified by the release scripts.

## Released measurement evidence

| File | Role | Access |
|---|---|---|
| `figure-data/dnt-charge-df-ch1.csv` | 4,218 CH1 replies; current wire value, mode, progress and temperatures; Parts I and III | Public derived data |
| `figure-data/dnt-charge-f9.csv` | 4,218 shared-temperature replies; Parts I and III | Public derived data |
| `figure-data/dnt-charge-markers.csv` | Four relative-time manual fan observations | Public derived data |
| `figure-data/idle-f8-byte-statistics.csv` | 29 byte-offset transition/distinct-value counts; Part I | Public derived summary |

See `SHA256SUMS` for exact release-file fingerprints, computed on the supplied bytes. The first mode-4 reply is at 693,898 ms and the Off observation at 702,594 ms (8.696 s apart); this does not establish an electronic fan state or a measured current in mode 4.

## Original inputs (not distributed here)

The hashes in this table are recorded in the existing report/evidence inventory and were not recomputed from original files during this publication preparation. They identify original inputs, not the public derivatives.

| Original | SHA-256 / status | Role and access |
|---|---|---|
| `smartpro-idle.zip` | `6701cd095ad75a7b0a58d4caaf5e3974585276b98052273d5d489760dcdfec1d` | Stock idle capture; not distributed; private original |
| `smartpro-single-battery-charge.zip` | `522d242433bfc5737b50d1d9d2349a31acb1eaa3c5ef93ce5754549f3a446ff0` | Stock DNT charging/fan observations; not distributed; private original |
| `Firmware.fwd` | `48dddf139374fa6abdd1188b5cf89f3c33a2ee1b7d55cc004554de558b8b439b` | Manufacturer package; [original source](https://www.isdt.co/down/firmwares/c4/Firmware.fwd); no redistribution clearance asserted |
| `ISDT-C4-1.1.0.16-decoded.bin` | `874f2de7c539061cd12b525773222a705bc48b1d7c57b4b712afd7e8706be146` | Original application; reproduce locally with the script; no redistribution clearance asserted |
| `ISD Go.zip` | `a6a1c99360fbff950e679a10d4c3db45829ac5897e505b8608de57476963f484` | Official updater; not distributed |
| `ISD-Go-dotnet.zip` | `19068ca4e43ac3019c5c5ac340c1b807d0d455daa4dc5010f82d4d0c4aadbb56` | Reconstructed updater project; not distributed |
| `smartpro-utility-v0.2.10-source.zip` | `68c99815208ec861e82d4d48486b2a919e9f79d7cead004baeec5d688df8929e` | Capture implementation; exact archive and dependency review pending |
| Post-installation capture archive | `c3f37fa37096b93d71234cfda023f204187842fb7ec80287ee7fe9d0821e2427` | Part V; camera and voltage comparison; not distributed |
| Ghidra export and annotated catalogue | Exact hash not established here | Part III; full export not distributed |
| Enhanced Edition validation kit | Exact hash not established here | Part VI; offline evidence, physical validation pending |
| Earlier HID logs and CSVs | Exact hashes not established here | Parts I/III; not distributed |

The existing report's references and section labels describe the broader evidence base. The publication does not promise that every referenced artefact is publicly accessible or that all results are fully reproducible from this subset. Third-party material retains its existing rights; no permission for redistribution of proprietary inputs is asserted. The author's independent code is 0BSD; data and report reuse terms have not been separately established.
