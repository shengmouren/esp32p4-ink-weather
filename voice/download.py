"""Install SenseVoice INT8 from the upstream release, checking the two model files."""
import hashlib
from pathlib import Path
import tarfile

import requests


MODEL = Path(__file__).resolve().parent / 'model'
ARCHIVE = 'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17'
URL = f'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{ARCHIVE}.tar.bz2'
FILES = {
    'model.int8.onnx': (239233841, 'c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51'),
    'tokens.txt': (315894, 'f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc'),
}


def valid(path, name):
    size, sha = FILES[name]
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() == sha


def install(stream):
    with tarfile.open(fileobj=stream, mode='r|bz2') as tar:
        for member in tar:
            name = Path(member.name).name
            if name not in FILES or not member.isfile() or member.size != FILES[name][0]:
                continue
            target = MODEL / name
            if valid(target, name):
                continue
            temp = target.with_suffix('.part')
            try:
                with tar.extractfile(member) as src, temp.open('wb') as dst:
                    while chunk := src.read(1024 * 1024):
                        dst.write(chunk)
                if not valid(temp, name):
                    raise ValueError(f'SHA-256 mismatch for {name}')
                temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)


def main():
    MODEL.mkdir(exist_ok=True)
    if not all(valid(MODEL / name, name) for name in FILES):
        print('Downloading SenseVoice INT8 from GitHub (163 MB)...', flush=True)
        with requests.get(URL, stream=True, timeout=(15, 90)) as response:
            response.raise_for_status()
            response.raw.decode_content = True
            install(response.raw)
    if not all(valid(MODEL / name, name) for name in FILES):
        raise RuntimeError('Incomplete model. Please retry the download.')
    print('SenseVoice model and tokens verified.')


if __name__ == '__main__':
    main()
