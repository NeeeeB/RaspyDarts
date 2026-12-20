'''
Builds the voice pack of a language from voices/phrases/<lang>.txt : the sounds, the model of the
voice (names computed on the cabinet) and its licence, in voix-<lang>.zip, and the index.json the
cabinet reads (size and digest). Run with a Python having piper-tts and soundfile :

    python tools/build_voice_pack.py fr --models <folder of the .onnx files> --out <folder>

The .zip and index.json are hosted outside the game (PACKS_URL, include/cvoicepack.py).
'''

import argparse
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from include import cspeech    # pylint: disable=wrong-import-position
from generate_voices import generate    # pylint: disable=wrong-import-position


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('lang', choices=sorted(cspeech.MODELS))
    parser.add_argument('--models', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    model = os.path.join(args.models, cspeech.MODELS[args.lang])
    sentences = cspeech.read_list(os.path.join(ROOT, 'voices', 'phrases', f'{args.lang}.txt'))
    sounds = os.path.join(args.out, args.lang)
    generate(model, [(text, os.path.join(sounds, name)) for text, name in sentences],
             cspeech.SPEAKERS.get(args.lang))

    files = [(os.path.join(sounds, name), name) for _, name in sentences]
    files += [(path, os.path.basename(path)) for path in (model, f'{model}.json')]
    # The texts of these sounds : a correction of the list is seen by the cabinet
    files.append((os.path.join(ROOT, 'voices', 'phrases', f'{args.lang}.txt'), cspeech.RECORD))
    files.append((os.path.join(ROOT, 'voices', 'LICENCE.txt'), 'LICENCE.txt'))
    archive = os.path.join(args.out, f'voix-{args.lang}.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as pack:
        for path, name in files:
            pack.write(path, name)

    digest = hashlib.sha256()
    with open(archive, 'rb') as data:
        for block in iter(lambda: data.read(1 << 20), b''):
            digest.update(block)
    index_path = os.path.join(args.out, 'index.json')
    index = {}
    if os.path.isfile(index_path):
        with open(index_path, encoding='utf-8') as data:
            index = json.load(data)
    with zipfile.ZipFile(archive) as pack:
        unpacked = sum(info.file_size for info in pack.infolist())
    index[args.lang] = {'file': os.path.basename(archive), 'size': os.path.getsize(archive),
                        'unpacked': unpacked, 'sha256': digest.hexdigest()}
    with open(index_path, 'w', encoding='utf-8') as data:
        json.dump(index, data, indent=1)
    print(f"{archive} : {len(sentences)} sounds, {index[args.lang]['size'] / 1e6:.0f} MB "
          f"({unpacked / 1e6:.0f} MB unpacked)")


if __name__ == '__main__':
    main()
