'''
Computes voice files with Piper, as a job in JSON on the standard input :
    {"model": "<.onnx file>", "speaker": null, "items": [["text said", "<file.wav>"], ...]}
Run by the game (include/cspeech.py : names of the players, sentences added by an update) with
the Python of ~/.raspydarts/piper/venv, and by tools/build_voice_pack.py.
'''

import io
import json
import os
import sys
import wave

import numpy
import soundfile
from piper import PiperVoice, SynthesisConfig


def generate(model, items, speaker=None):
    voice = PiperVoice.load(model)
    config = SynthesisConfig(speaker_id=speaker)
    for text, path in items:
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as output:
            voice.synthesize_wav(text, output, syn_config=config)
        buffer.seek(0)
        data, rate = soundfile.read(buffer)
        peak = numpy.abs(data).max() if len(data) else 0
        if peak:
            data = data * (0.89 / peak)    # -1 dBFS : as loud as the voice can be
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Written aside then renamed : the game never reads half a file
        soundfile.write(path + '.part', data, rate, format='WAV', subtype='PCM_16')
        os.replace(path + '.part', path)


if __name__ == '__main__':
    JOB = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    generate(JOB['model'], JOB['items'], JOB.get('speaker'))
