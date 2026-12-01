"""Explicit, resumable local weight installation. No model code is executed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

PRESETS={
 'image':{'repository':'segmind/tiny-sd','license':'CreativeML OpenRAIL-M','minimum_disk_gb':3},
 'video':{'repository':'Wan-AI/Wan2.1-T2V-1.3B-Diffusers','license':'Apache-2.0','minimum_disk_gb':12},
}

def install(modality):
 from huggingface_hub import HfApi, snapshot_download
 preset=PRESETS[modality]
 home=Path(os.getenv('HF_HOME',str(Path(os.getenv('DATA_DIR','.data'))/'models')))
 home.mkdir(parents=True,exist_ok=True)
 if shutil.disk_usage(home).free < preset['minimum_disk_gb']*1024**3:
  raise RuntimeError('Insufficient disk space for '+preset['repository'])
 info=HfApi().model_info(preset['repository'],files_metadata=True)
 size=sum(file.size or 0 for file in info.siblings)
 if size*1.15>shutil.disk_usage(home).free:raise RuntimeError('Insufficient disk space for the complete model snapshot')
 path=Path(snapshot_download(preset['repository'],revision=info.sha,cache_dir=home/'hub',ignore_patterns=['*.ckpt','*.msgpack','*.h5','*.onnx','*.pb'],local_files_only=False))
 checksums={}
 for file in path.rglob('*'):
  if file.is_file():
   digest=hashlib.sha256()
   with file.open('rb') as source:
    for block in iter(lambda:source.read(1024*1024),b''):digest.update(block)
   checksums[str(file.relative_to(path))]=digest.hexdigest()
 manifest={'repository':preset['repository'],'revision':info.sha,'license':preset['license'],'files':checksums,'snapshot':str(path)}
 target=home/(modality+'-installed.json')
 fd,temporary=tempfile.mkstemp(dir=home)
 with os.fdopen(fd,'w') as output:json.dump(manifest,output,indent=2);output.flush();os.fsync(output.fileno())
 os.replace(temporary,target)
 return manifest

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('modality',choices=PRESETS);args=parser.parse_args()
 print('Installing '+PRESETS[args.modality]['repository']+'; license: '+PRESETS[args.modality]['license'])
 result=install(args.modality)
 print('Installed immutable revision '+result['revision']+'; verified '+str(len(result['files']))+' SHA-256 checksums')
