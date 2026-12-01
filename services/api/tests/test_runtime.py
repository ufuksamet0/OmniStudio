import base64
import io
import json
import struct
from PIL import Image
import pytest
from app.local_media import mesh_to_gltf
from app.workflow_runtime import compile_workflow, postprocess
from app import store

def test_validated_gltf_contains_actual_geometry_and_rejects_invalid_faces():
    mesh={'vertices':[[0,0,0],[1,0,0],[0,1,0]],'faces':[[0,1,2]]}
    document=json.loads(mesh_to_gltf(mesh,'real-model'))
    data=base64.b64decode(document['buffers'][0]['uri'].split(',')[1])
    assert struct.unpack('<9f',data[:36])==(0,0,0,1,0,0,0,1,0)
    with pytest.raises(ValueError):mesh_to_gltf({**mesh,'faces':[[0,1,9]]},'model')

def test_pinned_workflow_controls_prompt_and_real_upscale(tmp_path):
    conn=store.connect(str(tmp_path))
    graph={'nodes':[{'id':'p','type':'prompt','params':{'text':'Pinned prompt'}},{'id':'g','type':'generate_image'},{'id':'u','type':'upscale','params':{'factor':2}}],'edges':[{'from':'p','to':'g','port':'prompt'},{'from':'g','to':'u','port':'image'}]}
    conn.execute('INSERT INTO workflows(id,name,modality,graph,created_at) VALUES(?,?,?,?,?)',('w','workflow','image',json.dumps(graph),0));conn.commit()
    prompt,seed,params,workflow=compile_workflow(conn,'w','image','override',7,{})
    assert prompt=='Pinned prompt' and workflow['version']==1
    output=io.BytesIO();Image.new('RGB',(8,8),'red').save(output,format='PNG')
    data,mime=postprocess(output.getvalue(),'image/png',params['_postprocess'],str(tmp_path),'ffmpeg')
    assert Image.open(io.BytesIO(data)).size==(16,16) and mime=='image/png'
    with pytest.raises(ValueError):compile_workflow(conn,'missing','image','prompt',0,{})
