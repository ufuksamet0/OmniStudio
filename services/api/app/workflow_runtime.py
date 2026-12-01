"""Compile a validated, immutable generation workflow into a bounded worker spec."""
import json
from .dag import validate

GENERATORS={'generate_image':'image','generate_audio':'audio','generate_video':'video','generate_3d':'model3d'}

def compile_workflow(conn, workflow_id, modality, prompt, seed, params):
 if not workflow_id:return prompt,seed,params,None
 row=conn.execute('SELECT * FROM workflows WHERE id=?',(workflow_id,)).fetchone()
 if not row:raise ValueError('Workflow does not exist')
 graph=json.loads(row['graph']);ok,errors,order=validate(graph)
 if not ok:raise ValueError('; '.join(errors))
 generators=[node for node in order if node['type'] in GENERATORS]
 if len(generators)!=1 or GENERATORS[generators[0]['type']]!=modality or row['modality']!=modality:
  raise ValueError('A generation job requires one generator matching its modality')
 result=dict(params);post=[]
 for node in order:
  kind=node['type'];values=node.get('params',{})
  if not isinstance(values,dict):raise ValueError('Workflow node params must be an object')
  if kind=='prompt' and 'text' in values:prompt=str(values['text'])[:2000]
  elif kind=='seed' and 'value' in values:seed=int(values['value'])
  elif kind in GENERATORS:result.update(values)
  elif kind=='upscale':
   factor=int(values.get('factor',2))
   if modality!='image' or factor not in (2,4):raise ValueError('Upscale supports image factors 2 or 4')
   post.append({'type':'upscale','factor':factor})
  elif kind=='transcode':
   fps=int(values.get('fps',24))
   if modality!='video' or not 1<=fps<=60:raise ValueError('Transcode supports video at 1..60 fps')
   post.append({'type':'transcode','fps':fps})
 result['_postprocess']=post
 return prompt,seed,result,{'id':workflow_id,'version':row['version'],'graph':graph}

def postprocess(data,mime,steps,workdir,ffmpeg):
 import io
 import os
 import subprocess
 for step in steps:
  if step['type']=='upscale':
   from PIL import Image
   image=Image.open(io.BytesIO(data));width,height=image.size;factor=step['factor']
   if width*height*factor*factor>16777216:raise ValueError('Upscaled image exceeds 16 megapixels')
   image=image.resize((width*factor,height*factor),Image.Resampling.LANCZOS);output=io.BytesIO();image.save(output,format='PNG');data=output.getvalue();mime='image/png'
  elif step['type']=='transcode':
   source=os.path.join(workdir,'transcode-input.mp4');target=os.path.join(workdir,'transcode-output.mp4')
   with open(source,'wb') as output:output.write(data)
   process=subprocess.run([ffmpeg,'-nostdin','-y','-i',source,'-r',str(step['fps']),'-c:v','libx264','-pix_fmt','yuv420p',target],capture_output=True,timeout=120)
   if process.returncode:raise RuntimeError('Workflow video transcode failed')
   with open(target,'rb') as output:data=output.read()
 return data,mime
