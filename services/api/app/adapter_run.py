"""Worker entrypoint (isolated subprocess). Reads spec JSON, writes progress.jsonl + result.json.

Stages emit progress so the parent can record events and honour cancellation.
Usage: python -m app.adapter_run <spec.json> <workdir>
"""
from __future__ import annotations

import json
import os
import sys


def emit(wd: str, stage: str, pct: int, detail: str = "") -> None:
    with open(f"{wd}/progress.jsonl", "a") as f:
        f.write(json.dumps({"stage": stage, "pct": pct, "detail": detail}) + "\n")


def main() -> int:
    from . import adapters

    spec = json.load(open(sys.argv[1]))
    wd = sys.argv[2]
    modality = spec["modality"]
    prompt, seed = spec.get("prompt", ""), int(spec.get("seed", 0))
    params = spec.get("params", {})
    try:
        if os.getenv("MEDIA_BACKEND") == "diffusers":
            from .diffusion import generate
            emit(wd, "model", 5, "Loading the configured local model")
            data, mime, metadata = generate(modality, prompt, seed, params, wd)
            from .workflow_runtime import postprocess
            data,mime=postprocess(data,mime,spec.get("postprocess",[]),wd,spec["ffmpeg"])
            with open(f"{wd}/out.bin", "wb") as output: output.write(data)
            with open(f"{wd}/result.json", "w") as result: json.dump({"mime": mime, "modality": modality, **metadata}, result)
            emit(wd, "done", 100)
            return 0
        if os.getenv("MEDIA_BACKEND", "demo") != "demo":
            raise ValueError("Unsupported MEDIA_BACKEND; use diffusers or explicit demo mode")
        if modality == "image":
            emit(wd, "plan", 10)
            data = adapters.render_image(prompt, seed, params.get("width", 512), params.get("height", 512))
            emit(wd, "render", 80)
            open(f"{wd}/out.bin", "wb").write(data)
            emit(wd, "done", 100)
            json.dump({"mime": "image/png", "modality": "image"}, open(f"{wd}/result.json", "w"))
        elif modality == "audio":
            emit(wd, "plan", 10)
            data = adapters.render_audio(prompt, seed, params.get("seconds", 2.0))
            emit(wd, "render", 80)
            open(f"{wd}/out.bin", "wb").write(data)
            emit(wd, "done", 100)
            json.dump({"mime": "audio/wav", "modality": "audio"}, open(f"{wd}/result.json", "w"))
        elif modality == "model3d":
            emit(wd, "plan", 20)
            data = adapters.render_gltf(prompt, seed)
            emit(wd, "render", 80)
            open(f"{wd}/out.bin", "wb").write(data)
            emit(wd, "done", 100)
            json.dump({"mime": "model/gltf+json", "modality": "model3d"}, open(f"{wd}/result.json", "w"))
        elif modality == "video":

            n, fps = int(params.get("frames", 8)), int(params.get("fps", 8))
            frames = []
            for i in range(n):
                frames.append(adapters.render_image(f"{prompt} frame{i}", seed + i, 320, 240))
                emit(wd, "frame", int(90 * (i + 1) / n), f"{i + 1}/{n}")
            out = os.path.join(wd, "out.mp4")
            info = adapters.frames_to_mp4(frames, fps, spec["ffmpeg"], out)
            os.replace(out, f"{wd}/out.bin")
            emit(wd, "done", 100, json.dumps(info))
            json.dump({"mime": "video/mp4", "modality": "video"}, open(f"{wd}/result.json", "w"))
        else:
            raise ValueError(f"unsupported modality '{modality}' (comfy/diffusers queued)")
        if spec.get("postprocess"):
            from .workflow_runtime import postprocess
            with open(f"{wd}/out.bin","rb") as source: data=source.read()
            result=json.load(open(f"{wd}/result.json"))
            data,mime=postprocess(data,result["mime"],spec["postprocess"],wd,spec["ffmpeg"])
            with open(f"{wd}/out.bin","wb") as output:output.write(data)
            result["mime"]=mime
            with open(f"{wd}/result.json","w") as output:json.dump(result,output)
        return 0
    except Exception as e:
        json.dump({"error": str(e)[:500]}, open(f"{wd}/result.json", "w"))
        return 1


if __name__ == "__main__":
    sys.exit(main())
