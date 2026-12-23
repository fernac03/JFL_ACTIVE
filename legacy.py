"""Legacy JFL protocol, spoken by panels with older firmware (e.g. 5.3).

Newer firmware wraps everything in 0x7B frames with a length byte. Older
firmware sends fixed-size packets, told apart by their first byte:

    0x21  login       30 bytes  [26] firmware (BCD), [27] model
    0x36  status      66 bytes  [9] battery, [27..30] partitions, [31..62] zones
    0x24  Contact ID  16 bytes  [5..8] event, [9..10] partition, [11..13] zone/user
    0x40  keepalive    1 byte

Commands are 0xB3, six bytes and an XOR checksum.

This module has no Home Assistant dependency.
"""
from __future__ import annotations

LOGIN = 0x21
EVENT = 0x24
STATUS = 0x36
KEEPALIVE = 0x40

PACKET_SIZES = {LOGIN: 30, EVENT: 16, STATUS: 66, KEEPALIVE: 1}

LOGIN_ACK = b"\x2b"
EVENT_ACK = b"\x40\x05"

# name, has electric fence support
MODELS = {
    0xA0: ("Active-32 Duo", True),
    0xA1: ("Active 20 Ultra/GPRS", True),
    0xA2: ("Active 8 Ultra", False),
    0xA3: ("Active 20 Ethernet", True),
    0xA4: ("Active 100 Bus", True),
    0xA5: ("Active 20 Bus", True),
}

PARTITIONS = 4
ZONES = 32

# Low nibble of each zone byte. These differ from the 0x7B protocol.
ZONE_INHIBITED = 1
ZONE_TRIGGERED = 2
ZONE_LOW_BATTERY = 5
ZONE_OPEN = 7
ZONE_CLOSED = 8


def checksum(data: bytes) -> int:
    """XOR of all bytes."""
    result = 0
    for byte in data:
        result ^= byte
    return result


def command(action: int, target: int = 0) -> bytes:
    """Build a command frame."""
    frame = bytes([0xB3, 0x36, action, target, 0, 0, 0])
    return frame + bytes([checksum(frame)])


STATUS_REQUEST = command(0x00)


def is_login(data: bytes) -> bool:
    """Tell whether a new connection comes from a legacy panel."""
    return len(data) >= PACKET_SIZES[LOGIN] and data[0] == LOGIN


def split_packets(buffer: bytes) -> tuple[list[bytes], bytes]:
    """Split received bytes into packets, returning them and the incomplete rest.

    A single recv() can hold several packets: panels repeat the login a few
    times when connecting. An unknown first byte discards what is left, since
    there is no length field to resynchronize with.
    """
    packets = []
    while buffer:
        size = PACKET_SIZES.get(buffer[0])
        if size is None:
            return packets, b""
        if len(buffer) < size:
            break
        packets.append(buffer[:size])
        buffer = buffer[size:]
    return packets, buffer


def translate(frame: bytes) -> bytes | None:
    """Translate a command queued by the entities to the legacy protocol.

    Returns None when there is no known legacy equivalent.
    """
    if frame[:1] == b"\xb3":
        return frame
    if len(frame) == 6 and frame[0] == 0x7B and 1 <= frame[4] <= PARTITIONS:
        if frame[3] == 0x4E:
            return command(0x01, frame[4])
        if frame[3] == 0x4F:
            return command(0x02, frame[4])
    return None
