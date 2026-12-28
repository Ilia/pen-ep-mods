"""Rebuild the E126 private SD trial from the camera-tested ORF spec."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epl8_sd import DIGEST, STOCK
from make import apply
from oe import unpack

NAME = 'e-pl8-v27-crops-sd-bank-4'
PARENT = Path('builds/e-pl8-v27-crops-exif-2.json')
PARENT_SHA = '66b4bad1271fe3f13f93a5bee27c12f37c627876f018bfa2b10988fb1a71d59f'
LINK = """
import {readFileSync} from 'node:fs';
import {installBank} from './emulator/epl8/sd-bank.mjs';
const main=readFileSync(0);
installBank(main,JSON.parse(process.argv[1]));
process.stdout.write(main);
"""


def overlay(ops, stock, linked, wide=False):
    # Keep all copied stock resources as parts. Existing Y, wheel, matrix
    # and EXIF stubs receive their new targets inside the original ops.
    for op in ops:
        if op['block'] == 0 and 'new' in op:
            start = int(op['offset'], 16)
            op['new'] = linked[start:start+len(op['new'])//2].hex()
    # The two Grainy ops previously changed only a four-byte operand.
    # Replace the complete instruction, not an overlapping second op.
    for site in (0x47706a, 0x4772e1):
        op = next(o for o in ops if o['block'] == 0 and int(o['offset'], 16) == site+2)
        op.clear()
        op.update(block=0, offset=hex(site), expect=stock[site:site+6].hex(),
                  new=linked[site:site+6].hex())
    loader = linked[0x3a400:0x3d400].rstrip(b'\xff')
    hooks = [(0x476f6b, 5), (0x4751d8, 5)] if wide else []
    if wide in ('single', 'live'):
        hooks.extend((site, 5) for site in (0x49ca65, 0x4aceda, 0x44e38a, 0x4a620e,
                                            0x469e77, 0x4742bf, 0x475d48, 0x475e7d))
    for site, size in ((0x3a400, len(loader)), (0xe0bdc9, 4), (0xe0d659, 4),
                       (0x2ae82e, 5), (0x8ee46d, 5), *hooks):
        end = site+size
        ops.append(dict(block=0, offset=hex(site), expect_sha256=sha256(stock[site:end]).hexdigest(),
                        new=linked[site:end].hex()))


def candidate(stock, parent, wide=False):
    if sha256(stock).hexdigest() != DIGEST or sha256(parent).hexdigest() != PARENT_SHA:
        raise ValueError('expected E126 1.1 and the pinned ORF revision')
    spec = json.loads(parent)
    original = unpack(stock)[0][0].code
    baseline = unpack(apply(stock, spec['ops'])[0])[0]
    linked = check_output(['node', '--input-type=module', '-e', LINK, '--', json.dumps(wide)],
                          input=baseline[0].code)
    overlay(spec['ops'], original, linked, wide)
    image, _ = apply(stock, spec['ops'])
    blocks, _ = unpack(image)
    if [b.code for b in blocks] != [linked, baseline[1].code, baseline[2].code]:
        raise ValueError('packed firmware differs from guest replay')
    spec.update(name=NAME, sha256=sha256(image).hexdigest(),
                description='#196, #207: activate the private SD bank at load completion')
    if wide == 'live':
        spec.update(name='e-pl8-v27-crops-sd-14-4',
                    description='#209, #207: apply the single SD look to direct Picture Mode jobs too')
    elif wide == 'single':
        spec.update(name='e-pl8-v27-crops-sd-14-3',
                    description='#209, #207: override variants and secondary effects for accepted SD looks')
    elif wide == 'passes':
        spec.update(name='e-pl8-v27-crops-sd-14-2',
                    description='#209, #207: retain Key Line and Watercolor white mask passes')
    elif wide:
        spec.update(name='e-pl8-v27-crops-sd-14',
                    description='#209, #199, #207: load fourteen ART slots and name fixed-effect shots')
    return spec


if __name__ == '__main__':
    modes = {(): False, ('--art14',): True, ('--art14-passes',): 'passes',
             ('--art14-single',): 'single', ('--art14-live',): 'live'}
    if tuple(sys.argv[1:]) not in modes:
        raise SystemExit('usage: python3 -I tools/epl8_sd_bank.py [--art14 | --art14-passes | --art14-single | --art14-live]')
    mode = modes[tuple(sys.argv[1:])]
    trial = candidate((Path('firmware')/STOCK).read_bytes(), PARENT.read_bytes(), mode)
    name = trial['name']
    Path(f'builds/{name}.json').write_text(json.dumps(trial, indent=2)+'\n')
    print(name, trial['sha256'])
