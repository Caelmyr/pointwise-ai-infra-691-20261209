import argparse
import json
import sys

from .protocol import FRAME_MAX


def dataset(total):
    first = total // 2
    forward = [[i * 2, 130 + (i % 9)] for i in range(first)]
    reverse = [[i * 2 + i % 2, 118 + (i % 7)] for i in range(total - first)]
    return forward, reverse


def commands(total):
    forward, reverse = dataset(total)
    upper = str(min(forward[-1][0], reverse[-1][0]))
    yield {'op': 'measure', 'specimen': 'polymer-batch', 'press': forward, 'release': reverse}
    yield {'op': 'anvil', 'anvil': 'depth-stop', 'specimen': 'polymer-batch'}
    yield {'op': 'order', 'ticket': 'shift', 'anvils': ['depth-stop'], 'checks': [
        {'check': 'overall', 'window': [0, upper], 'press_max': '1000000', 'release_max': 0},
        {'check': 'early', 'window': [1, 200], 'press_max': '1000000', 'release_max': 0},
    ]}
    yield {'op': 'preview', 'ticket': 'shift'}
    yield {'op': 'seal', 'ticket': 'shift'}
    yield {'op': 'receipt', 'ticket': 'shift'}
    yield {'op': 'audit_many', 'ticket': 'shift', 'windows': [[0, 37], ['47/2', '1111/2']]}


def write(stream, total, full=False):
    for index, request in enumerate(commands(total)):
        packet = json.dumps(request, separators=(',', ':')).encode()
        if index == 0 and full:
            remaining = FRAME_MAX - len(packet)
            if remaining < 0:
                raise ValueError('input exceeds legal frame')
            packet += b' ' * remaining
        stream.write(packet + b'\n')


def main():
    options = argparse.ArgumentParser(description='Generate paired compression readings for a complete shift.')
    options.add_argument('--points', type=int, default=32_000)
    options.add_argument('--max-frame', action='store_true')
    arguments = options.parse_args()
    if not 220 <= arguments.points <= 32_000:
        options.error('--points must be between 220 and 32,000 for this fixture')
    write(sys.stdout.buffer, arguments.points, arguments.max_frame)


if __name__ == '__main__':
    main()
