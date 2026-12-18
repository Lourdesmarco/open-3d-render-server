
import os
import shutil
import subprocess
from pathlib import Path

from app.core.config import settings
from .base import BaseRenderEngine


class BlenderRenderEngine(BaseRenderEngine):

    @property
    def supported_extensions(self) -> set[str]:
        return {".blend"}

    def find_blender(self) -> str:
        configured = getattr(settings, "BLENDER_EXECUTABLE", None)

        if configured:
            executable = shutil.which(configured) or configured

            if Path(executable).is_file():
                return str(Path(executable).resolve())

            raise RuntimeError(f"No se encuentra Blender: {configured}")

        executable = shutil.which("blender")

        if executable:
            return executable

        candidates = [
            Path("/Applications/Blender.app/Contents/MacOS/Blender"),
            Path("/Applications/Blender.app/Contents/MacOS/blender"),
        ]

        program_files = os.environ.get("PROGRAMFILES")

        if program_files:
            candidates.extend(
                Path(program_files).glob(
                    "Blender Foundation/Blender*/blender.exe"
                )
            )

        for candidate in candidates:
            if candidate.is_file():
                return str(candidate.resolve())

        raise RuntimeError(
            "No se ha encontrado Blender. Configura BLENDER_EXECUTABLE."
        )

    def render(
        self,
        project_path: Path,
        output_path: Path,
        log_path: Path,
        timeout: int | None,
        render_type: str = "2d"
    ) -> Path:

        blender = self.find_blender()

        script_path = (
            project_path.parent /
            f"_render_job_{output_path.stem}.py"
        )

        is_video = render_type == "video"

        script = f"""import bpy
import sys

args = sys.argv[sys.argv.index("--") + 1:]
output_path = args[0]
is_video = {str(is_video)}

scene = bpy.context.scene

if scene.camera is None:
    raise RuntimeError("La escena no tiene una cámara activa")

# Informar del rango de fotogramas al worker.
print(
    "O3DR_FRAME_RANGE",
    scene.frame_start,
    scene.frame_end,
    flush=True
)

# Configuración automática de GPU multiplataforma.
if scene.render.engine == "CYCLES":

    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences

        # Prioridad de dispositivos compatibles.
        device_types = (
            "OPTIX",
            "CUDA",
            "METAL",
            "HIP",
            "ONEAPI",
        )

        gpu_configured = False

        for device_type in device_types:

            try:
                # Consultar si Blender admite este dispositivo.
                prefs.compute_device_type = device_type

                # Detectar dispositivos disponibles.
                prefs.get_devices()

                devices = list(prefs.devices)

                gpu_devices = [
                    device for device in devices
                    if device.type == device_type
                ]

                if not gpu_devices:
                    continue

                # Activar únicamente los dispositivos GPU
                # compatibles con el backend seleccionado.
                for device in devices:
                    device.use = device in gpu_devices

                scene.cycles.device = "GPU"

                gpu_configured = True

                print(
                    "O3DR_RENDER_DEVICE",
                    device_type,
                    flush=True
                )

                break

            except Exception as exc:
                print(
                    "O3DR_GPU_UNAVAILABLE",
                    device_type,
                    str(exc),
                    flush=True
                )

        # Si no hay GPU compatible, utilizar CPU.
        if not gpu_configured:
            scene.cycles.device = "CPU"

            for device in prefs.devices:
                device.use = device.type == "CPU"

            print(
                "O3DR_RENDER_DEVICE CPU",
                flush=True
            )

    except Exception as exc:
        # La configuración GPU nunca debe impedir renderizar.
        scene.cycles.device = "CPU"

        print(
            "O3DR_GPU_FALLBACK_CPU",
            str(exc),
            flush=True
        )

# Evitar extensiones adicionales.
scene.render.use_file_extension = False

if is_video:

    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    else:
        scene.render.image_settings.file_format = "FFMPEG"

    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"

    scene.render.filepath = output_path

    bpy.ops.render.render(animation=True)

else:

    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"

    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = output_path

    bpy.ops.render.render(write_still=True)
"""

        script_path.write_text(script, encoding="utf-8")

        command = [
            blender,
            "--background",
            "--disable-autoexec",
            str(project_path),
            "--python-exit-code", "1",
            "--python", str(script_path),
            "--",
            str(output_path)
        ]

        try:

            with log_path.open("w", encoding="utf-8") as log:

                result = subprocess.run(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=timeout,
                    cwd=str(project_path.parent),
                    check=False
                )

            if result.returncode != 0:
                raise RuntimeError(
                    f"Blender terminó con código {result.returncode}. "
                    f"Consulta el log: {log_path}"
                )

            if not output_path.is_file():

                possible_mp4 = (
                    output_path.parent /
                    f"{output_path.stem}.mp4"
                )

                if possible_mp4.is_file():
                    return possible_mp4

                raise RuntimeError(
                    "Blender terminó sin generar el archivo "
                    f"de salida en {output_path}"
                )

            return output_path

        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"Renderizado superó el límite de {timeout} segundos."
            )

        finally:
            script_path.unlink(missing_ok=True)
