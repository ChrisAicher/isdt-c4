# SPDX-License-Identifier: 0BSD
"""Obtain and verify the original C4 application for offline analysis only."""
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
from urllib.request import urlopen

URL = "https://www.isdt.co/down/firmwares/c4/Firmware.fwd"
PACKAGE_SHA256 = "48dddf139374fa6abdd1188b5cf89f3c33a2ee1b7d55cc004554de558b8b439b"
IMAGE_SHA256 = "874f2de7c539061cd12b525773222a705bc48b1d7c57b4b712afd7e8706be146"
PACKAGE = Path("Firmware.fwd")
IMAGE = Path("ISDT-C4-1.1.0.16-decoded.bin")
MASK = 0xFFFFFFFF


def decode(data: bytes) -> bytes:
    key, checksum, base, _, size, extra, _, _ = unpack_from("<8I", data)
    if base != 0x08004000 or extra or size % 4 or len(data) != 32 + size:
        raise ValueError("Unexpected firmware container layout")
    state = checksum
    result = bytearray()
    total = 0
    for (word,) in iter_unpack("<I", data[32:]):
        plain = word ^ state
        result.extend(pack("<I", plain))
        total = (total + plain) & MASK
        state = ((state + key) & MASK) ^ key
    if total != checksum:
        raise ValueError("Decoded word checksum does not match header")
    return bytes(result)


def main() -> None:
    if PACKAGE.exists():
        data = PACKAGE.read_bytes()
    else:
        with urlopen(URL, timeout=30) as response:
            data = response.read(219169)
    if sha256(data).hexdigest() != PACKAGE_SHA256:
        raise ValueError("Firmware package differs from the investigated version")
    decoded = decode(data)
    if sha256(decoded).hexdigest() != IMAGE_SHA256:
        raise ValueError("Decoded image differs from the investigated version")
    for path, content in ((PACKAGE, data), (IMAGE, decoded)):
        if path.exists() and path.read_bytes() != content:
            raise FileExistsError(f"Refusing to overwrite {path}")
    PACKAGE.write_bytes(data)
    IMAGE.write_bytes(decoded)
    print("Package, decoded image and additive checksum verified.")
    print(f"Import {IMAGE} as ARM:LE:32:Cortex at 0x08004000.")


if __name__ == "__main__":
    main()
