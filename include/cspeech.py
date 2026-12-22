'''
Modern voice (Piper voices run by Sherpa-ONNX) : the sentences are computed in advance, saved
as .wav files and played instead of the sounds of the game and of espeak.

Two voices a language, « fr » (woman) and « fr-male » : one folder each, ~/.raspydarts/voices/<voice>/ : the files of the voice pack downloaded
(include/cvoicepack.py), its model (.onnx, tokens.txt, espeak-ng-data/), and what is computed on
the cabinet afterwards (the names of the players, the sentences added by an update).
The sentences known in advance :
voices/phrases/<lang>.txt.
'''

import hashlib
import json
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
import unicodedata

from include import cplatform

# The choices of the setting « Voix moderne » (modern_voice)
CHOICES = ('no', 'female', 'male')

# The model of each voice with a pack
MODELS = {'fr': 'fr_FR-siwis-medium.onnx', 'en': 'en_GB-jenny_dioco-medium.onnx', 'de': 'de_DE-kerstin-medium.onnx',
          'es': 'es_ES-sharvard-medium.onnx', 'it': 'it_IT-serena-medium.onnx', 'nl': 'nl_BE-nathalie-medium.onnx',
          'fr-male': 'fr_FR-tom-medium.onnx', 'en-male': 'en_GB-alan-medium.onnx',
          'de-male': 'de_DE-thorsten-medium.onnx', 'es-male': 'es_ES-sharvard-medium.onnx',
          'it-male': 'it_IT-riccardo-x_low.onnx', 'nl-male': 'nl_NL-pim-medium.onnx'}
# The speaker in a model of several (sharvard : 0 is the man, 1 the woman)
SPEAKERS = {'es': 1, 'es-male': 0}

# The engine. 1.13 : the last versions reading a text by themselves (2.0 left espeak-ng out)
ENGINE_VERSION = '1.13.8'
# The oldest system (glibc) its 32 bits packages run on : Raspberry Pi OS Bookworm
GLIBC_32_BITS = (2, 34)

# In the folder of a language : the text each file was made from, written as a list
RECORD = 'phrases.txt'

# Sentences with the name of a player (keys of the translations)
NAME_PHRASES = ('{name} au service', 'Jeu {name}', 'Manche {name}', 'Jeu, Set et Match {name}',
                'Avantage {name}', '{name} est éliminé')


def choice(value):
    '''
    The setting as one of CHOICES, « no » for anything else
    '''
    value = str(value).lower()
    return value if value in CHOICES else 'no'


def voice_of(lang, chosen):
    '''
    The voice of this language for this choice
    '''
    return f'{lang}-male' if chosen == 'male' else lang


def language(voice):
    return voice.split('-')[0]


def glibc():
    try:
        return tuple(int(part) for part in platform.libc_ver()[1].split('.')[:2])
    except ValueError:
        return ()


def supported():
    '''
    Sherpa-ONNX exists for 64 bits systems, and for 32 bits ARM ones recent enough. The system
    counts, not the kernel : the Python running the game. A Pi Zero is too small for it
    '''
    machine = platform.machine().lower()
    if 'Zero' in cplatform.model():
        return False
    if sys.maxsize > 2 ** 32:
        return machine in ('aarch64', 'arm64', 'x86_64', 'amd64')
    # (a 32 bits system may run a 64 bits kernel : « aarch64 »)
    return machine in ('armv7l', 'armv8l', 'aarch64') and glibc() >= GLIBC_32_BITS


def spoken(text):
    '''
    The text given to the engine : the files stay named after the text of the game
    '''
    # (written this way for the pronunciation of espeak)
    text = re.sub(r'\bFeaute\b', 'Faute', text)
    # A score of tennis « 30 - 15 » : not « 30 moins 15 »
    return text.replace(' - ', ', ')


def file_name(text):
    '''
    Named after the text : « Benjamin » is benjamin.wav, « parade parfaite » parade-parfaite.wav
    '''
    text = unicodedata.normalize('NFC', str(text)).lower()
    name = re.sub(r'[^\w]+', '-', text).strip('-_')[:80]
    # (nothing readable left : a digest)
    return f"{name or hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]}.wav"


def user_folder():
    return os.path.join(os.path.expanduser('~'), '.raspydarts')


def pack_folder(lang):
    return os.path.join(user_folder(), 'voices', lang)


def model_path(lang):
    return os.path.join(pack_folder(lang), MODELS[lang])


def installed(lang):
    '''
    The pack of this language is there (put in place in one piece, its model last)
    '''
    return (lang in MODELS and os.path.isfile(model_path(lang))
            and os.path.isfile(os.path.join(pack_folder(lang), 'tokens.txt')))


def engine_folder():
    '''
    Where Sherpa-ONNX is installed (venv/)
    '''
    return os.environ.get('RASPYDARTS_SHERPA') or os.path.join(user_folder(), 'sherpa')


def engine_python():
    for path in (os.path.join(engine_folder(), 'venv', 'bin', 'python'),
                 os.path.join(engine_folder(), 'venv', 'Scripts', 'python.exe')):
        if os.path.isfile(path):
            return path
    return None


def find(lang, text):
    '''
    The file of this sentence, None if it has not been computed
    '''
    path = os.path.join(pack_folder(lang), file_name(text))
    return path if os.path.isfile(path) else None


def replacement(root_dir, lang, requested, found):
    '''
    The sound of the pack said instead of a sound of the game. found : the file the game was
    going to play. A sound of the theme or of the player (not in sounds/ of the game) is kept
    '''
    if not found:
        return found
    official = os.path.abspath(os.path.join(root_dir, 'sounds')) + os.sep
    if not os.path.abspath(found).startswith(official):
        return found
    name = os.path.basename(str(requested))
    if name.endswith('.ogg'):
        name = name[:-4]
    path = os.path.join(pack_folder(lang), f'{name}.wav')
    return path if os.path.isfile(path) else found


def read_list(path):
    '''
    A list of sentences « text said=file.wav » : [(text, file)]
    '''
    with open(path, encoding='utf-8') as lines:
        return [tuple(line.rstrip('\r\n').rsplit('=', 1)) for line in lines
                if '=' in line and not line.startswith('#')]


def record_path(lang):
    return os.path.join(pack_folder(lang), RECORD)


def record(lang):
    '''
    {file: text it was made from} : the list of the pack, then what was computed since
    '''
    try:
        return {name: text for text, name in read_list(record_path(lang))}
    except OSError:
        return {}


def save_record(lang, made):
    path = record_path(lang)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(f'{path}.part', 'w', encoding='utf-8') as lines:
        lines.writelines(f'{text}={name}\n' for name, text in made.items())
    os.replace(f'{path}.part', path)


def missing(root_dir, lang):
    '''
    The sentences of the list to compute : without their file (added by an update of the game),
    or with a file made from another text (corrected by an update)
    '''
    try:
        sentences = read_list(os.path.join(root_dir, 'voices', 'phrases', f'{language(lang)}.txt'))
    except OSError:
        return []
    there = {name for _, name in sentences if os.path.isfile(os.path.join(pack_folder(lang), name))}
    made = record(lang)
    if not made and there:
        # A pack installed without its list : its files taken as made from the list of today
        made = {name: text for text, name in sentences if name in there}
        save_record(lang, made)
    return [(text, name) for text, name in sentences
            if name not in there or made.get(name, text) != text]


def texts_of(name, translate):
    '''
    What the games and the main loop say about a player
    '''
    name = str(name)
    return ([name] + [translate(key).format(name=name) for key in NAME_PHRASES]
            + [f"{translate('setwinneris')} {name}"])


class Generator:
    '''
    Computes the missing sentences one after the other, in a process of low priority : the
    game is never waited for
    '''

    def __init__(self, root_dir, logs):
        self.root_dir = root_dir
        self.logs = logs
        self.waiting = queue.Queue()
        self.asked = set()
        self.thread = None

    def ask(self, lang, texts):
        '''
        Sentences said by the games, their files named after them
        '''
        self.ask_files(lang, [(spoken(str(text)), file_name(text)) for text in texts])

    def ask_files(self, lang, sentences, again=False):
        '''
        [(text said, file)]. The files already there are left as they are, unless again (their
        text corrected : the old one is heard until the new one replaces it)
        '''
        if not installed(lang) or not engine_python():
            return
        items = []
        for text, name in sentences:
            path = os.path.join(pack_folder(lang), name)
            if (path, text) in self.asked or (not again and os.path.isfile(path)):
                continue
            self.asked.add((path, text))
            items.append((text, path))
        if not items:
            return
        self.waiting.put((lang, items))
        if self.thread is None:
            self.thread = threading.Thread(target=self.work, daemon=True)
            self.thread.start()

    def work(self):
        script = os.path.join(self.root_dir, 'tools', 'generate_voices.py')
        nice = ['nice', '-n', '15'] if shutil.which('nice') else []
        while True:
            lang, items = self.waiting.get()
            job = json.dumps({'model': model_path(lang), 'speaker': SPEAKERS.get(lang, 0), 'items': items})
            try:
                subprocess.run(nice + [engine_python(), script], input=job.encode('utf-8'),
                               check=True, capture_output=True, timeout=1800)
                made = record(lang)
                made.update((os.path.basename(path), text) for text, path in items)
                save_record(lang, made)
            except (OSError, subprocess.SubprocessError) as error:
                self.logs.warning(f'Voice not generated : {error}')
                # (asked again later)
                self.asked.difference_update((path, text) for text, path in items)


_shared = None


def generator(root_dir, logs):
    global _shared
    if _shared is None:
        _shared = Generator(root_dir, logs)
    return _shared
