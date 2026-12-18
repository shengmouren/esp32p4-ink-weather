"""Bind by USB serial locally. Port discovery never opens the serial port."""
from pathlib import Path
import argparse
from serial.tools.list_ports import comports

BINDING = Path(__file__).resolve().with_name('device.txt')


def candidates():
    return [p for p in comports()
            if (p.vid, p.pid) == (0x1A86, 0x55D3) and p.serial_number]


def find_port():
    try:
        serial = BINDING.read_text(encoding='utf-8').strip()
    except FileNotFoundError:
        return None
    matches = [p.device for p in candidates() if p.serial_number == serial]
    return matches[0] if len(matches) == 1 else None


def main():
    parser = argparse.ArgumentParser(description='为纸景绑定果云 P4 的 CH343 串口')
    parser.add_argument('port', nargs='?', help='例如 COM5')
    args = parser.parse_args()
    ports = candidates()
    if not ports:
        parser.exit(1, '未找到带序列号的 CH343，请检查 Type-C 数据线和串口驱动。\n')
    print('可选端口', ', '.join(p.device for p in ports))
    target = (args.port or input('输入果云 P4 端口号，例如 COM5，直接回车取消 > ')).strip()
    if not target:
        return
    matches = [p for p in ports if p.device.upper() == target.upper()]
    if len(matches) != 1 or sum(p.serial_number == matches[0].serial_number for p in ports) != 1:
        parser.error('无法唯一确定设备，请检查端口或断开其他同型号设备。')
    BINDING.write_text(matches[0].serial_number + '\n', encoding='utf-8')
    print('已在本机绑定', matches[0].device)


if __name__ == '__main__':
    main()
