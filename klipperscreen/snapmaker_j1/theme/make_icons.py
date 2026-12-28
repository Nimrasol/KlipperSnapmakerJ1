#!/usr/bin/env python3
# Build the icon set of the snapmaker-j1 KlipperScreen theme
#
# Copyright (C) 2026  Nimrasol
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import os, re, shutil, sys

# The KlipperScreen material-dark icons recolored to the grey levels and
# the orange of the stock J1 display
COLORS = {
    'e2e2e2': 'c4c5cc', 'eeeeee': 'c4c5cc', 'e8eaed': 'c4c5cc',
    'd1d1d1': 'c4c5cc', 'ffffff': 'f7f8fa', 'bebebe': '9b9ca6',
    '505050': '595a66', '666666': '737480',
    'b12f35': 'fc5244', 'f14f4f': 'fc5244', '6e0b30': 'f56a00',
}
# The J1 moves the bed on Z: Z- lifts it towards the nozzles, Z+ lowers
# it, so the Z buttons (move, fine tuning) show the direction of the bed
SAME_AS = {'z-closer.svg': 'arrow-up.svg', 'z-farther.svg': 'arrow-down.svg'}

# Symbols KlipperScreen does not have (24x24 paths)
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"'
       ' viewBox="0 0 24 24"><path style="fill:#c4c5cc;fill-rule:evenodd"'
       ' d="%s"/></svg>\n')
EXTRA = {
    # Motors On: KlipperScreen's motor-off without the line across it
    'motor': 'M7,4V6H10V8H7L5,10V13H3V10H1V18H3V15H5V18H8L10,20H18V16H20V19'
             'H23V9H20V12H18V8H12V6H15V4H7Z',
    # A drop
    'grease': 'M12,20A6,6 0 0,1 6,14C6,10 12,3.25 12,3.25C12,3.25 18,10 18,14'
              'A6,6 0 0,1 12,20Z',
    # A wrench
    'maintenance': 'M22.7,19L13.6,9.9C14.5,7.6 14,4.9 12.1,3C10.1,1 7.1,0.6'
                   ' 4.7,1.7L9,6L6,9L1.6,4.7C0.4,7.1 0.9,10.1 2.9,12.1C4.8,14'
                   ' 7.5,14.5 9.8,13.6L18.9,22.7C19.3,23.1 19.9,23.1 20.3,22.7'
                   'L22.6,20.4C23.1,20 23.1,19.3 22.7,19Z',
    # A parking sign's P
    'park': 'M13.2,11H10V7H13.2A2,2 0 0,1 15.2,9A2,2 0 0,1 13.2,11ZM13,3H6V21'
            'H10V15H13A6,6 0 0,0 19,9C19,5.68 16.31,3 13,3Z',
    # A pressure gauge: ring, needle and connection
    'pressure-advance': 'M12,2A9,9 0 0,1 21,11A9,9 0 0,1 12,20A9,9 0 0,1 3,11'
                        'A9,9 0 0,1 12,2ZM12,4A7,7 0 0,0 5,11A7,7 0 0,0 12,18'
                        'A7,7 0 0,0 19,11A7,7 0 0,0 12,4ZM15.8,6.2L17,7.4'
                        'L13.6,12.2A2,2 0 1,1 10.9,9.5ZM10,21H14V23H10Z',
}


def recolor(text):
    def repl(m):
        color = m.group(1).lower()
        if len(color) == 3:
            color = ''.join(c * 2 for c in color)
        return '#' + COLORS.get(color, color)
    return re.sub(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', repl, text)


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: make_icons.py <KlipperScreen material-dark images>"
                 " <output directory>")
    src, dest = sys.argv[1:]
    os.makedirs(dest, exist_ok=True)
    for name in sorted(os.listdir(src)):
        path = os.path.join(src, SAME_AS.get(name, name))
        if name.endswith('.svg'):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            with open(os.path.join(dest, name), 'w', encoding='utf-8') as f:
                f.write(recolor(text))
        elif os.path.isfile(path):
            shutil.copy(path, dest)
    for name, path in EXTRA.items():
        with open(os.path.join(dest, name + '.svg'), 'w',
                  encoding='utf-8') as f:
            f.write(SVG % path)


if __name__ == '__main__':
    main()
