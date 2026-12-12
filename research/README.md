# DNT Smart PRO / ISDT C4 investigation

Christopher A. Aicher

[Technical investigation report (PDF)](technical-report.pdf) · [Evidence inventory](EVIDENCE.md) · [SHA-256 fingerprints](SHA256SUMS)

This research documents experimental USB captures, recovery of the original C4 application, static firmware analysis and offline evaluation of experimental improvements. Recovered C4 behaviour is distinguished from observations of the DNT device; the combined Enhanced Edition has not been validated on physical hardware.

## Reproduce firmware acquisition and analysis

From this directory, using Python 3.10 or later (standard library only):

```sh
python download_firmware.py
```

The script downloads the original manufacturer package (or uses a local copy named `Firmware.fwd`), checks its exact SHA-256, decodes its 32-byte-header container using the rolling 32-bit XOR procedure in report §I.6.3, verifies the additive word checksum and verifies the decoded SHA-256. It will reject a different build. The manufacturer URL is historical; if it no longer serves the exact package, obtain the matching original independently. The current download has not been reverified. No device is connected, modified or flashed by this script.

The official firmware catalogue is <https://www.isdt.co/down/firmwares/firmwareDownloadList.json>. The original discovery and ILSpy analysis of ISD Go are documented in §I.5–6. The original C4 application 1.1.0.16 can be imported into Ghidra as a raw binary, language `ARM:LE:32:Cortex`, base `0x08004000`; see §I.12 and Part III. Function discovery and annotation are analysis steps, not automatically reproduced by the downloader. Exact tool versions and the complete annotation export are not included in this initial release.

## Rebuild the three measurement figures

```sh
python -m pip install matplotlib
python make_figures.py
```

The script writes three PDFs into `figures/`. The four CSVs in `figure-data/` are derived measurement/summary data, with relative timestamps only. They are sufficient for these figures, not a complete raw capture or firmware replay. The `current_ma` column retains the recorded wire field; the plots exclude current from the first mode-4 response onwards. The raw archives and other inputs are identified in the evidence inventory.

## Licensing and attribution

The independently written Python scripts in this directory are licensed under [0BSD](LICENSE-code). Existing isdttool source and contributions to it remain subject to the upstream [GPLv3](../LICENSE). No new licence is granted here for the report, photographs or third-party graphics. The vendor graphics in the report are attributed to ISDT C4 application 1.1.0.16 and reproduced for technical identification and analysis; no rights to reuse them are granted. Proprietary firmware, the decompiled updater, extracted resource archives and third-party melody assets are not distributed here.

Acknowledgements: [Max Ried's isdttool](https://github.com/maxried/isdttool), [mbirth's C4 EVO firmware investigation](https://blog.mbirth.uk/2025/01/05/isdt-c4-evo-battery-charger-firmware-downgrade.html) and [audio-to-buzzer](https://github.com/ChrisAicher/audio-to-buzzer) (separate MIT-licensed project).
