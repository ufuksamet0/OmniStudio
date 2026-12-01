"""Real, optional local inference. No synthetic fallback on model/runtime failure."""
import io
import os
import math


def generate(modality, prompt, seed, params, workdir):
    if modality == 'audio':
        from .local_media import speech
        return speech(prompt, workdir)
    if modality == 'model3d':
        from .local_media import generate_mesh
        return generate_mesh(prompt)
    # Read the installed immutable revision; downloads happen only in model_setup.
    import json
    from pathlib import Path
    home=Path(os.getenv('HF_HOME',str(Path(os.getenv('DATA_DIR','.data'))/'models')))
    installed=home/(modality+'-installed.json')
    revision=None
    if installed.exists():
        manifest=json.loads(installed.read_text());revision=manifest.get('revision')
    import torch
    from diffusers import AutoPipelineForText2Image, WanPipeline, AutoencoderKLWan
    if not prompt.strip():
        raise ValueError('A prompt is required')
    requested = os.getenv('MEDIA_DEVICE', 'auto')
    device = ('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu') if requested == 'auto' else requested
    if device not in ('cpu', 'mps', 'cuda'):
        raise ValueError('MEDIA_DEVICE must be auto, cpu, mps or cuda')
    width, height = int(params.get('width', 512)), int(params.get('height', 512))
    steps = int(params.get('steps', 20))
    if width % 16 or height % 16 or not 128 <= width <= 1024 or not 128 <= height <= 1024 or not 1 <= steps <= 50:
        raise ValueError('Width/height must be multiples of 16 in 128..1024; steps must be 1..50')
    generator = torch.Generator(device='cpu').manual_seed(seed)
    dtype = torch.float16 if device == 'cuda' else torch.float32
    local_only = os.getenv('MEDIA_ALLOW_DOWNLOADS', 'false') != 'true'
    if modality == 'image':
        source = params.get('repository') or os.getenv('IMAGE_MODEL', 'segmind/tiny-sd')
        pipe = AutoPipelineForText2Image.from_pretrained(source, torch_dtype=dtype, local_files_only=local_only, revision=revision)
        pipe.to(device); pipe.enable_attention_slicing()
        image = pipe(prompt, width=width, height=height, num_inference_steps=steps, generator=generator).images[0]
        output = io.BytesIO(); image.save(output, format='PNG')
        return output.getvalue(), 'image/png', {'backend': 'diffusers', 'model': source, 'device': device}
    if modality == 'video':
        from .hardware import memory_bytes
        if device != 'cuda' and memory_bytes() < 16*1024**3:
            raise RuntimeError('Local video inference requires at least 16 GB system memory on the CPU/MPS profile. Use a suitable GPU worker.')
        frames = int(params.get('frames', 17)); fps = int(params.get('fps', 8))
        if frames < 5 or frames > 81 or (frames - 1) % 4 or not 1 <= fps <= 30:
            raise ValueError('Video frames must be 4n+1 in 5..81; fps must be 1..30')
        source = params.get('repository') or os.getenv('VIDEO_MODEL', 'Wan-AI/Wan2.1-T2V-1.3B-Diffusers')
        pipe = WanPipeline.from_pretrained(source, torch_dtype=dtype, local_files_only=local_only, revision=revision)
        if device == 'cuda':
            pipe.enable_model_cpu_offload()
        else:
            pipe.to(device)
        pipe.vae.enable_tiling()
        images = pipe(prompt=prompt, width=width, height=height, num_frames=frames, num_inference_steps=steps, generator=generator).frames[0]
        from diffusers.utils import export_to_video
        output = os.path.join(workdir, 'generated.mp4')
        export_to_video(images, output, fps=fps)
        with open(output, 'rb') as handle: data = handle.read()
        return data, 'video/mp4', {'backend': 'diffusers', 'model': source, 'device': device, 'frames': frames, 'fps': fps}
    raise ValueError('This local model backend supports image and video; configure another adapter for other modalities')
