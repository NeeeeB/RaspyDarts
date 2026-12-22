'''
Computes voice files with Sherpa-ONNX, as a job in JSON on the standard input :
    {"model": "<.onnx file>", "speaker": 0, "items": [["text said", "<file.wav>"], ...]}
tokens.txt and espeak-ng-data/ are read beside the model. Run by the game (include/cspeech.py :
names of the players, sentences added by an update) with the Python of
~/.raspydarts/sherpa/venv, and by tools/build_voice_pack.py. No other package needed.
'''

import array
import json
import os
import sys
import wave

import sherpa_onnx


def load(model):
    folder = os.path.dirname(os.path.abspath(model))
    vits = sherpa_onnx.OfflineTtsVitsModelConfig(model=model, tokens=os.path.join(folder, 'tokens.txt'),
                                                 data_dir=os.path.join(folder, 'espeak-ng-data'))
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(vits=vits, num_threads=min(4, os.cpu_count() or 1)))
    if not config.validate():
        raise ValueError(f'voice not loaded : {model}')
    return sherpa_onnx.OfflineTts(config)


def save(path, samples, rate):
    peak = max(map(abs, samples), default=0)
    if not peak:
        raise ValueError(f'nothing said : {path}')
    gain = 0.89 * 32767 / peak    # -1 dBFS : as loud as the voice can be
    data = array.array('h', (round(sample * gain) for sample in samples))
    if sys.byteorder == 'big':
        data.byteswap()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Written aside then renamed : the game never reads half a file
    with wave.open(path + '.part', 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(data.tobytes())
    os.replace(path + '.part', path)


def generate(model, items, speaker=0):
    voice = load(model)
    for text, path in items:
        audio = voice.generate(text, sid=speaker, speed=1.0)
        save(path, audio.samples, audio.sample_rate)


if __name__ == '__main__':
    JOB = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    generate(JOB['model'], JOB['items'], JOB.get('speaker', 0))
