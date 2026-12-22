'''
Builds the pack of a voice (« fr », « fr-male »...) from voices/phrases/<lang>.txt : the sounds, the model of the
voice (names computed on the cabinet) and its licence, in voix-<lang>.zip, and the index.json the
cabinet reads (size and digest). Run with a Python having onnx and sherpa-onnx
(cspeech.ENGINE_VERSION) :

    python tools/build_voice_pack.py fr --models <folder> --espeak-data <espeak-ng-data> --out <folder>

--models : the .onnx and .onnx.json files of https://huggingface.co/rhasspy/piper-voices
--espeak-data : the folder of this name in any vits-piper-* archive of
https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models

The .zip and index.json are hosted outside the game (PACKS_URL, include/cvoicepack.py).
'''

import argparse
import hashlib
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import onnx    # pylint: disable=wrong-import-position
from include import cspeech    # pylint: disable=wrong-import-position
from generate_voices import generate    # pylint: disable=wrong-import-position


def convert(source, folder):
    '''
    The Piper voice as Sherpa-ONNX reads it, in folder : what it needs to know written in the
    model, and tokens.txt beside it
    '''
    with open(f'{source}.json', encoding='utf-8') as data:
        config = json.load(data)
    model = onnx.load(source)
    del model.metadata_props[:]
    for key, value in (('model_type', 'vits'), ('comment', 'piper'), ('has_espeak', 1),
                       ('language', config['language']['name_english']), ('voice', config['espeak']['voice']),
                       ('n_speakers', config['num_speakers']), ('sample_rate', config['audio']['sample_rate'])):
        entry = model.metadata_props.add()
        entry.key, entry.value = key, str(value)
    os.makedirs(folder, exist_ok=True)
    converted = os.path.join(folder, os.path.basename(source))
    onnx.save(model, converted)
    with open(os.path.join(folder, 'tokens.txt'), 'w', encoding='utf-8', newline='\n') as tokens:
        # (single characters only : Sherpa-ONNX refuses the file otherwise)
        tokens.writelines(f'{symbol} {ids[0]}\n' for symbol, ids in config['phoneme_id_map'].items()
                          if len(symbol) == 1)
    return converted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('lang', choices=sorted(cspeech.MODELS))
    parser.add_argument('--models', required=True)
    parser.add_argument('--espeak-data', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    sounds = os.path.join(args.out, args.lang)
    voice = os.path.join(args.out, f'{args.lang}-model')
    model = convert(os.path.join(args.models, cspeech.MODELS[args.lang]), voice)
    shutil.copytree(args.espeak_data, os.path.join(voice, 'espeak-ng-data'), dirs_exist_ok=True)
    sentences = cspeech.read_list(os.path.join(ROOT, 'voices', 'phrases', f'{cspeech.language(args.lang)}.txt'))
    generate(model, [(text, os.path.join(sounds, name)) for text, name in sentences],
             cspeech.SPEAKERS.get(args.lang, 0))

    files = [(os.path.join(sounds, name), name) for _, name in sentences]
    files += [(path, os.path.basename(path)) for path in (model, os.path.join(voice, 'tokens.txt'))]
    for folder, _, names in os.walk(os.path.join(voice, 'espeak-ng-data')):
        files += [(os.path.join(folder, name), os.path.relpath(os.path.join(folder, name), voice).replace(os.sep, '/'))
                  for name in names]
    # The texts of these sounds : a correction of the list is seen by the cabinet
    files.append((os.path.join(ROOT, 'voices', 'phrases', f'{cspeech.language(args.lang)}.txt'), cspeech.RECORD))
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
