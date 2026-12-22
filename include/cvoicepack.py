'''
The voice pack of the modern voice (include/cspeech.py) : proposed, downloaded, checked, then put
in place in one piece ; Sherpa-ONNX installed the first time. Nothing is changed when something fails.
'''

import hashlib
import json
import os
import shutil
import subprocess
import urllib.request
import zipfile

from include import cspeech

# Where index.json and the packs are (tools/build_voice_pack.py)
PACKS_URL = 'https://github.com/NeeeeB/RaspyDarts/releases/download/voix-sherpa-1/'
# Sherpa-ONNX (sherpa-onnx, sherpa-onnx-core), from the size of its ARM packages, in bytes :
# downloaded, then on the card (with its venv)
ENGINE_DOWNLOAD = 25 * 10 ** 6
ENGINE_SIZE = 100 * 10 ** 6
# Folder of the archive kept as it is : the pronunciation rules of the model
DATA_FOLDER = 'espeak-ng-data/'


def packs_url():
    return os.environ.get('RASPYDARTS_VOICES_URL') or PACKS_URL


def pack_of(lang):
    '''
    What index.json says of the pack of this language, None without one
    '''
    with urllib.request.urlopen(packs_url() + 'index.json', timeout=20) as answer:
        return json.load(answer).get(lang)


def room_needed(pack):
    '''
    The archive and its files side by side during the installation, the engine the first time
    '''
    return pack['size'] + pack['unpacked'] + (0 if cspeech.engine_python() else ENGINE_SIZE)


def to_download(lang, pack):
    '''
    What is still to be fetched, said in the question
    '''
    return ((0 if cspeech.installed(lang) else pack['size'])
            + (0 if cspeech.engine_python() else ENGINE_DOWNLOAD))


def room_free():
    os.makedirs(cspeech.user_folder(), exist_ok=True)
    return shutil.disk_usage(cspeech.user_folder()).free


def download(pack, path, progress):
    '''
    The archive in path, its size and digest checked. progress(percent)
    '''
    digest = hashlib.sha256()
    done, shown = 0, -10
    with urllib.request.urlopen(packs_url() + pack['file'], timeout=30) as answer, open(path, 'wb') as output:
        for block in iter(lambda: answer.read(1 << 18), b''):
            output.write(block)
            digest.update(block)
            done += len(block)
            percent = min(100, done * 100 // pack['size'])
            if percent >= shown + 10:
                shown = percent
                progress(percent)
    if done != pack['size'] or digest.hexdigest() != pack['sha256']:
        raise ValueError('archive incomplete or damaged')


def install_engine():
    '''
    Sherpa-ONNX in ~/.raspydarts/sherpa (nothing when it is already there)
    '''
    if cspeech.engine_python():
        return
    venv = os.path.join(cspeech.engine_folder(), 'venv')
    try:
        subprocess.run(['python3', '-m', 'venv', venv], check=True, capture_output=True, timeout=600)
        subprocess.run([os.path.join(venv, 'bin', 'pip'), 'install', '--only-binary=:all:',
                        f'sherpa-onnx=={cspeech.ENGINE_VERSION}'],
                       check=True, capture_output=True, timeout=1800)
    except (OSError, subprocess.SubprocessError):
        # (half installed : it would be taken as installed)
        shutil.rmtree(venv, ignore_errors=True)
        raise


def expected(name):
    '''
    A plain file, or one of the folder of the pronunciation rules : nothing written elsewhere
    '''
    parts = name.rstrip('/').split('/')
    if any(part in ('', '.', '..') or '\\' in part or ':' in part for part in parts):
        return False
    return len(parts) == 1 or name.startswith(DATA_FOLDER)


def install(lang, pack, progress):
    '''
    The pack downloaded and put in ~/.raspydarts/voices/<lang>/. The files already there (names of
    the players) are kept
    '''
    voices = os.path.dirname(cspeech.pack_folder(lang))
    archive = os.path.join(voices, f'{lang}.zip.part')
    aside = os.path.join(voices, f'{lang}.part')
    os.makedirs(voices, exist_ok=True)
    try:
        download(pack, archive, progress)
        shutil.rmtree(aside, ignore_errors=True)
        with zipfile.ZipFile(archive) as content:
            if not all(expected(name) for name in content.namelist()):
                raise ValueError('unexpected file in the archive')
            content.extractall(aside)
        if not os.path.isfile(os.path.join(aside, cspeech.MODELS[lang])):
            raise ValueError('archive without its voice')
        target = cspeech.pack_folder(lang)
        os.makedirs(target, exist_ok=True)
        # The model last : the pack is there once everything is (cspeech.installed)
        for name in sorted(os.listdir(aside), key=lambda name: name == cspeech.MODELS[lang]):
            # (a folder is not replaced while it has files)
            if os.path.isdir(os.path.join(target, name)):
                shutil.rmtree(os.path.join(target, name))
            os.replace(os.path.join(aside, name), os.path.join(target, name))
    finally:
        shutil.rmtree(aside, ignore_errors=True)
        if os.path.isfile(archive):
            os.remove(archive)


def offer(screen, lang):
    '''
    Proposes the voice of this language when it is missing. True : it can be used
    '''
    translate = screen.lang.translate

    def tell(key, wait=2500, color=None, **values):
        screen.message(translate(key).format(**values).split('\n'), wait, color, 'middle', 'big')

    if lang not in cspeech.MODELS:
        tell('voice-pack-none')
        return False
    if cspeech.installed(lang) and cspeech.engine_python():
        return True
    try:
        tell('voice-pack-search', 0)
        pack = pack_of(lang)
        if not pack:
            tell('voice-pack-none')
            return False
        needed = room_needed(pack)
        if room_free() < needed:
            tell('voice-pack-space', 4000, screen.colorset['menu-ko'], size=needed // 10 ** 6)
            return False
        if not screen.ask_yes_no(translate('voice-pack-question').format(size=to_download(lang, pack) // 10 ** 6)):
            return False
        if not cspeech.installed(lang):
            install(lang, pack, lambda percent: tell('voice-pack-download', 0, percent=percent))
        # The engine is shared by every language : installed the first time only
        if not cspeech.engine_python():
            tell('voice-pack-engine', 0)
            install_engine()
    except Exception as error:    # pylint: disable=broad-except
        # (network, card full, damaged archive, pip : the cabinet stays as it was)
        screen.logs.warning(f'Voice pack not installed : {error}')
        tell('voice-pack-error', 4000, screen.colorset['menu-ko'])
        return False
    tell('voice-pack-ok')
    return True
