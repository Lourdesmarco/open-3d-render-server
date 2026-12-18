import re
import threading

from pathlib import Path
from typing import Callable, Optional


_FRAME_RANGE_RE = re.compile(r"O3DR_FRAME_RANGE\s+(-?\d+)\s+(-?\d+)")
_FRAME_RE = re.compile(r"\bFra:(\d+)")
_VIDEO_APPEND_RE = re.compile(r"Video append frame\s+(\d+)")
# Modo secuencia: Blender imprime "Saved: '.../frame_0001.png'"
_SAVED_FRAME_RE = re.compile(r"Saved:.*?(\d+)\.(?:png|exr|jpe?g|tif?f)\b", re.IGNORECASE)
_SAMPLE_RE = re.compile(r"\bSample\s+(\d+)\s*/\s*(\d+)")
_AE_PROGRESS_RE = re.compile(r"PROGRESS:.*?\((\d+)\s*/\s*(\d+)\)")


class RenderProgressParser:
    """Extrae el porcentaje de renderizado de las líneas de log del motor."""

    def __init__(self, expect_frames: bool = False):
        self.expect_frames = expect_frames
        self.frame_start: Optional[int] = None
        self.frame_end: Optional[int] = None
        self._last_percent: Optional[int] = None

    def feed_line(self, line: str) -> Optional[int]:
        match = _FRAME_RANGE_RE.search(line)
        if match:
            self.frame_start = int(match.group(1))
            self.frame_end = int(match.group(2))
            return None

        if (
            self.expect_frames
            and self.frame_start is not None
            and self.frame_end is not None
        ):
            total_frames = self.frame_end - self.frame_start + 1
            if total_frames > 1:
                match = _FRAME_RE.search(line)
                if match:
                    frame = int(match.group(1))
                    current = frame - self.frame_start + 1
                    return self._emit(self._percent(current, total_frames))

                # Blender 4.x/5.x escribe "Video append frame N" (base 0)
                # al ir montando los fotogramas renderizados en el vídeo.
                match = _VIDEO_APPEND_RE.search(line)
                if match:
                    current = int(match.group(1)) + 1
                    return self._emit(self._percent(current, total_frames))

                # Modo secuencia+mux: "Saved: '.../frame_0001.png'". El número del
                # fichero es el frame real de la escena (respeta frame_start).
                match = _SAVED_FRAME_RE.search(line)
                if match:
                    frame = int(match.group(1))
                    current = frame - self.frame_start + 1
                    return self._emit(self._percent(current, total_frames))

        if not self.expect_frames:
            match = _SAMPLE_RE.search(line)
            if match:
                current = int(match.group(1))
                total = int(match.group(2))
                if total > 0:
                    return self._emit(self._percent(current, total))

        match = _AE_PROGRESS_RE.search(line)
        if match:
            current = int(match.group(1))
            total = int(match.group(2))
            if total > 0:
                return self._emit(self._percent(current, total))

        return None

    @staticmethod
    def _percent(current: int, total: int) -> int:
        # Se reserva el 100% para el momento en que el trabajo finaliza.
        return max(0, min(99, round(current * 100 / total)))

    def _emit(self, percent: int) -> Optional[int]:
        if percent == self._last_percent:
            return None
        self._last_percent = percent
        return percent


class ProgressLogTail:
    """Sigue el log de render en un hilo y notifica los cambios de progreso."""

    def __init__(
        self,
        log_path: Path,
        parser: RenderProgressParser,
        on_progress: Callable[[int], None],
        poll_interval: float = 0.5,
    ):
        self.log_path = Path(log_path)
        self.parser = parser
        self.on_progress = on_progress
        self.poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        position = 0
        buffer = ""

        while not self._stop_event.is_set():
            buffer, position = self._read_new_lines(position, buffer)
            self._stop_event.wait(self.poll_interval)

        # Última lectura por si el proceso terminó dejando datos sin procesar.
        self._read_new_lines(position, buffer)
        if buffer:
            self._process_line(buffer)

    def _read_new_lines(self, position: int, buffer: str):
        try:
            size = self.log_path.stat().st_size
        except FileNotFoundError:
            return buffer, position

        if size < position:
            position = 0
            buffer = ""

        if size <= position:
            return buffer, position

        try:
            with self.log_path.open("r", encoding="utf-8", errors="replace") as log:
                log.seek(position)
                chunk = log.read()
                position = log.tell()
        except OSError:
            return buffer, position

        lines = (buffer + chunk).split("\n")
        buffer = lines.pop()

        for line in lines:
            self._process_line(line)

        return buffer, position

    def _process_line(self, line: str) -> None:
        percent = self.parser.feed_line(line)
        if percent is not None:
            try:
                self.on_progress(percent)
            except Exception:
                pass
