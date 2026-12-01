"""Bounded local speech and validated model-authored glTF geometry."""
import base64
import json
import math
import os
import shutil
import struct
import subprocess


def speech(text, workdir):
    target = os.path.join(workdir, 'speech.wav')
    if shutil.which('espeak-ng'):
        command = ['espeak-ng', '-w', target, '--', text[:10000]]
    elif shutil.which('say'):
        command = ['say', '-o', target, '--file-format=WAVE', '--data-format=LEI16@22050', text[:10000]]
    else:
        raise RuntimeError('Install espeak-ng for local speech synthesis')
    result = subprocess.run(command, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError('Local speech synthesis failed')
    with open(target, 'rb') as output:
        return output.read(), 'audio/wav', {'backend': 'local-speech', 'engine': command[0]}


def mesh_to_gltf(mesh, model):
    vertices, faces = mesh.get('vertices'), mesh.get('faces')
    if not isinstance(vertices, list) or not 3 <= len(vertices) <= 2048 or not isinstance(faces, list) or not 1 <= len(faces) <= 4096:
        raise ValueError('Mesh must contain 3..2048 vertices and 1..4096 triangular faces')
    for vertex in vertices:
        if not isinstance(vertex, list) or len(vertex) != 3 or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 10000 for v in vertex):
            raise ValueError('Invalid mesh coordinates')
    for face in faces:
        if not isinstance(face, list) or len(face) != 3 or any(type(i) is not int or i < 0 or i >= len(vertices) for i in face):
            raise ValueError('Invalid mesh face')
    positions = struct.pack('<' + 'f'*len(vertices)*3, *(coordinate for vertex in vertices for coordinate in vertex))
    indices = struct.pack('<' + 'H'*len(faces)*3, *(index for face in faces for index in face))
    data = positions + indices
    result = {
        'asset': {'version': '2.0', 'generator': 'OmniStudio validated AI geometry'},
        'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
        'buffers': [{'byteLength': len(data), 'uri': 'data:application/octet-stream;base64,'+base64.b64encode(data).decode()}],
        'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(positions), 'target': 34962}, {'buffer': 0, 'byteOffset': len(positions), 'byteLength': len(indices), 'target': 34963}],
        'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(vertices), 'type': 'VEC3', 'min': [min(v[i] for v in vertices) for i in range(3)], 'max': [max(v[i] for v in vertices) for i in range(3)]}, {'bufferView': 1, 'componentType': 5123, 'count': len(faces)*3, 'type': 'SCALAR'}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1, 'material': 0}]}],
        'materials': [{'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [0.35,0.5,0.7,1], 'metallicFactor': 0, 'roughnessFactor': 0.8}}],
        'extras': {'model': model},
    }
    return json.dumps(result, allow_nan=False).encode()


def generate_mesh(prompt):
    from .ai_client import chat
    response = chat([
        {'role': 'system', 'content': 'Create a simple low-poly 3D mesh for the user request. Return only JSON {"vertices":[[x,y,z]],"faces":[[i,j,k]]}. Coordinates must be finite numbers and faces valid triangle indices into vertices. Use under 100 vertices and 200 faces. Do not include code or external resources.'},
        {'role': 'user', 'content': prompt},
    ], json_output=True, max_tokens=8192)
    try:
        data = mesh_to_gltf(json.loads(response['content']), response['model'])
    except (ValueError, KeyError, TypeError):
        raise RuntimeError('The model returned invalid mesh geometry') from None
    return data, 'model/gltf+json', {'backend': 'model-authored-geometry', 'model': response['model']}
