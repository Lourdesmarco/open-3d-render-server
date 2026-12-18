import os
import re
import shutil
import subprocess
from pathlib import Path

from app.core.config import settings
from .base import BaseRenderEngine


class BlenderRenderEngine(BaseRenderEngine):

    @property
    def supported_extensions(self) -> set[str]:
        return {".blend"}

    def find_ffmpeg(self) -> str | None:
        configured = getattr(settings, "FFMPEG_EXECUTABLE", None)

        if configured:
            executable = shutil.which(configured) or configured
            if Path(executable).is_file():
                return str(Path(executable).resolve())
            return None

        return shutil.which("ffmpeg")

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

    def _resolve_video_mode(self, render_type: str) -> tuple[str, str | None]:
        """Devuelve (modo_efectivo, ffmpeg_path).

        modo_efectivo: 'direct' o 'sequence_mux' (solo relevante si es vídeo).
        """
        if render_type != "video":
            return "direct", None

        mode = getattr(settings, "BLENDER_VIDEO_OUTPUT_MODE", "auto")
        ffmpeg = self.find_ffmpeg()

        if mode == "direct":
            return "direct", ffmpeg
        if mode == "sequence_mux":
            if ffmpeg:
                return "sequence_mux", ffmpeg
            # Configurado explícitamente pero sin ffmpeg: fallback seguro.
            return "direct", None
        # auto (o valor desconocido): usar secuencia+mux si hay ffmpeg.
        if ffmpeg:
            return "sequence_mux", ffmpeg
        return "direct", None

    def _mux_frames_to_mp4(
        self,
        frame_dir: Path,
        output_path: Path,
        log_path: Path,
        ffmpeg: str,
        timeout: int | None,
    ) -> Path:
        frames = sorted(frame_dir.glob("*.png"))
        if not frames:
            raise RuntimeError(
                "Blender no generó fotogramas para ensamblar el vídeo."
            )

        # Detectar prefijo, padding y frame inicial a partir del primer frame.
        name = frames[0].stem
        match = re.search(r"(\d+)$", name)
        if not match:
            raise RuntimeError(
                f"No se pudo determinar el patrón de fotogramas: {frames[0].name}"
            )

        start_number = int(match.group(1))
        padding = len(match.group(1))
        prefix = name[: match.start()]
        input_pattern = str(frame_dir / f"{prefix}%0{padding}d.png")

        fps = self._read_fps_from_log(log_path)
        if fps is None:
            fps = 24.0

        command = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-framerate",
            str(fps),
            "-start_number",
            str(start_number),
            "-i",
            input_pattern,
            "-frames:v",
            str(len(frames)),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

        with log_path.open("a", encoding="utf-8") as log:
            log.write(
                f"\nO3DR_MUX_START fps={fps} frames={len(frames)} "
                f"start={start_number}\n"
            )
            result = subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                cwd=str(frame_dir),
                check=False,
            )
            log.write(f"O3DR_MUX_END returncode={result.returncode}\n")

        if result.returncode != 0:
            raise RuntimeError(
                f"ffmpeg terminó con código {result.returncode} al ensamblar el vídeo. "
                f"Consulta el log: {log_path}"
            )

        if not output_path.is_file():
            raise RuntimeError(
                f"ffmpeg terminó sin generar el vídeo en {output_path}"
            )

        return output_path

    @staticmethod
    def _read_fps_from_log(log_path: Path) -> float | None:
        try:
            content = log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

        match = re.search(r"O3DR_FPS\s+([0-9]+(?:\.[0-9]+)?)", content)
        if not match:
            return None

        try:
            fps = float(match.group(1))
        except ValueError:
            return None

        if fps <= 0:
            return None
        return fps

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
        video_mode, ffmpeg = self._resolve_video_mode(render_type)
        use_sequence_mux = is_video and video_mode == "sequence_mux" and ffmpeg is not None

        persistent_data_mode = getattr(
            settings, "BLENDER_PERSISTENT_DATA", "auto"
        )

        frame_dir = output_path.parent / f"_frames_{output_path.stem}"
        frame_dir_str = str(frame_dir) if use_sequence_mux else ""

        script = f"""import bpy
import sys

args = sys.argv[sys.argv.index("--") + 1:]
output_path = args[0]
is_video = {str(is_video)}
use_sequence_mux = {str(use_sequence_mux)}
frame_dir = {frame_dir_str!r}
persistent_data_mode = {str(persistent_data_mode).lower()!r}

scene = bpy.context.scene

if scene.camera is None:
    raise RuntimeError("La escena no tiene una cámara activa")

# Informar del rango de fotogramas y FPS al worker.
print(
    "O3DR_FRAME_RANGE",
    scene.frame_start,
    scene.frame_end,
    flush=True
)
fps = scene.render.fps / scene.render.fps_base
print("O3DR_FPS", fps, flush=True)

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

        # Datos persistentes: evita recargar BVH/escena entre frames (vídeo/Cycles).
        use_persistent = False
        if persistent_data_mode == "on":
            use_persistent = True
        elif persistent_data_mode == "auto":
            use_persistent = is_video

        if use_persistent and hasattr(scene.render, "use_persistent_data"):
            try:
                scene.render.use_persistent_data = True
                print("O3DR_PERSISTENT_DATA ON", flush=True)
            except Exception as exc:
                print("O3DR_PERSISTENT_DATA_FAILED", str(exc), flush=True)
        else:
            print("O3DR_PERSISTENT_DATA OFF", flush=True)

    except Exception as exc:
        # La configuración GPU nunca debe impedir renderizar.
        scene.cycles.device = "CPU"

        print(
            "O3DR_GPU_FALLBACK_CPU",
            str(exc),
            flush=True
        )

# Evitar extensiones adicionales en salida directa.
scene.render.use_file_extension = False

if is_video:

    if use_sequence_mux:
        # Renderizar a secuencia PNG; el servidor ensamblará el MP4 con ffmpeg.
        if hasattr(scene.render.image_settings, "media_type"):
            scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        scene.render.use_file_extension = True
        scene.render.filepath = frame_dir + "/frame_"
        print("O3DR_VIDEO_MODE sequence_mux", flush=True)
    else:
        if hasattr(scene.render.image_settings, "media_type"):
            scene.render.image_settings.media_type = "VIDEO"
        else:
            scene.render.image_settings.file_format = "FFMPEG"

        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.filepath = output_path
        print("O3DR_VIDEO_MODE direct", flush=True)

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

        if use_sequence_mux:
            frame_dir.mkdir(parents=True, exist_ok=True)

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

            if use_sequence_mux:
                if ffmpeg is None:
                    raise RuntimeError(
                        "Modo sequence_mux activo pero no se encontró ffmpeg."
                    )
                return self._mux_frames_to_mp4(
                    frame_dir=frame_dir,
                    output_path=output_path,
                    log_path=log_path,
                    ffmpeg=ffmpeg,
                    timeout=timeout,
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
            if use_sequence_mux and frame_dir.exists():
                shutil.rmtree(frame_dir, ignore_errors=True)
