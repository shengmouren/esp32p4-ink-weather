"""Load a verified ESP32-P4 internal RAM image, without flash operations."""
from pathlib import Path
import hashlib, time, sys
import esptool
from esptool.targets.esp32p4 import ESP32P4ROM
from esptool.bin_image import LoadFirmwareImage
from device import find_port

BASE = Path(__file__).resolve().parent

def open_ram(port, speed=921600):
    if not port or port != find_port():
        raise OSError(f"CH343 was not found on {port}")
    raw=(BASE/"mic.ram.bin").read_bytes()
    if hashlib.sha256(raw).hexdigest() != (BASE/"mic.sha256").read_text().strip():
        raise ValueError("Incorrect firmware checksum")
    img=LoadFirmwareImage("esp32p4",raw)
    limits=[(0x30100000,0x30102000),(0x4ff00000,0x4ff2bbd0),(0x4ff40000,0x4ffa0000)]
    if not all(any(lo<=s.addr and s.addr+len(s.data)<=hi for lo,hi in limits) for s in img.segments):
        raise ValueError("Non-RAM segment")
    if not any(s.addr<=img.entrypoint<s.addr+len(s.data) for s in img.segments):
        raise ValueError("Bad entry point")
    board=ESP32P4ROM(port,115200)
    try:
        board.connect(attempts=2)
        if board.get_chip_revision()!=103:
            raise OSError("Expected P4 v1.3")
        if speed!=115200:
            board.change_baud(speed)
        esptool.load_ram(board,raw)
        board._port.baudrate=115200
        board._port.timeout=0.12
        return board
    except BaseException:
        close(board)
        raise

def close(board):
    try:
        board.hard_reset()
    finally:
        board._port.close()
