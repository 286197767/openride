"""Regenerate the UI fonts in firmware/ui/fonts/ (ui.md §14). Re-runnable; run after editing text.def or fields.def.

  python -I firmware/tools/gen_fonts.py

Needs (see FIRMWARE §16 tool table): node, lv_font_conv 1.5.3 under .toolchain/host/lv_font_conv,
NotoSansSC-Medium.otf and RobotoCondensed-Bold.ttf under .toolchain/host/fonts (both SIL OFL 1.1), with their
licence files LICENSE-noto-cjk.txt and LICENSE-roboto.txt.
The 16 px full table is GB2312 level 1+2 (6763 hanzi) as a stand-in for the 8105-character
通用规范汉字表, which has no machine-readable official list in the toolchain yet.
"""
import os, re, shutil, subprocess, sys

FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TC = os.environ.get('OPENRIDE_TOOLCHAIN') or os.path.join(FW, '..', '.toolchain')   # env.sh exports it
CONV = os.path.join(TC, 'host', 'lv_font_conv', 'node_modules', 'lv_font_conv', 'lv_font_conv.js')
CN = os.path.join(TC, 'host', 'fonts', 'NotoSansSC-Medium.otf')
LAT = os.path.join(TC, 'host', 'fonts', 'RobotoCondensed-Bold.ttf')
OUT = os.path.join(FW, 'ui', 'fonts')

ASCII = ''.join(chr(c) for c in range(0x20, 0x7F))
EXTRA = '©°▲▼□♥·…「」（），。、：；！？“”‘’《》—'


def table_chars():
    s = ''
    for f in ('text.def', 'fields.def'):
        with open(os.path.join(FW, 'ui', f), encoding='utf-8') as fh:
            for line in fh:
                if line.lstrip().startswith(('T(', 'F(')):
                    s += ''.join(re.findall(r'"([^"]*)"', line))
    return s


def gb2312():
    out = []
    for hi in range(0xB0, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode('gb2312'))
            except UnicodeDecodeError:
                pass
    return ''.join(out)


def conv(font, size, chars, name, fmt='lvgl', compress=False):
    chars = ''.join(sorted(set(chars) - {'\n'}))
    ext = '.c' if fmt == 'lvgl' else '.bin'
    path = os.path.join(OUT, name + ext)
    args = ['node', CONV, '--font', font, '--symbols', chars, '--size', str(size), '--bpp', '4', '--format', fmt,
            '-o', path, '--lv-include', 'lvgl.h', '--lv-font-name', name]
    if not compress:
        args.append('--no-compress')
    subprocess.run(args, check=True)
    return path, len(chars)


def main():
    os.makedirs(OUT, exist_ok=True)
    ui = table_chars()
    report = []
    for px in (30, 34, 40, 44, 52, 56, 72, 80):
        report.append(conv(LAT, px, '0123456789.:-/ ', f'ui_font_num{px}'))
    for px in (13, 14, 16, 18):
        report.append(conv(LAT, px, ASCII + '©°', f'ui_font_lat{px}'))
    sub = ui + ASCII + EXTRA
    for px in (14, 20, 24):
        report.append(conv(CN, px, sub, f'ui_font_cn{px}'))
    report.append(conv(CN, 16, gb2312() + sub, 'ui_font_cn16', fmt='bin', compress=True))
    for src, dst in (('LICENSE-noto-cjk.txt', 'OFL-NotoSansSC.txt'), ('LICENSE-roboto.txt', 'OFL-RobotoCondensed.txt')):
        shutil.copyfile(os.path.join(TC, 'host', 'fonts', src), os.path.join(OUT, dst))   # OFL travels with the fonts
    for path, n in report:
        print(f'{os.path.relpath(path, FW)}: {n} glyphs, {os.path.getsize(path)} bytes')


if __name__ == '__main__':
    sys.exit(main())
