"""Record the latest LCD frame to an MP4 without blocking the game loop."""

from pathlib import Path
import subprocess
from threading import Event, Thread
import time


class Mp4Recorder:
    def __init__(self, path, fps, size):
        self.path = Path(path).resolve()
        self.fps = fps
        self.size = size
        self._latest = None
        self._ready = Event()
        self._stop = Event()
        self._error = None

    def __enter__(self):
        if self.path.exists():
            raise FileExistsError(f"Recording already exists: {self.path}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        width, height = self.size
        self._process = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-n",
             "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
             "-framerate", str(self.fps), "-i", "pipe:0", "-an", "-c:v", "libx264",
             "-preset", "ultrafast", "-crf", "19", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(self.path)],
            stdin=subprocess.PIPE,
            start_new_session=True,
        )
        self._thread = Thread(target=self._encode, name="lcd-recording")
        self._thread.start()
        return self

    def capture(self, frame):
        self._latest = frame.tobytes()
        self._ready.set()

    def _encode(self):
        sink = self._process.stdin
        try:
            self._ready.wait()
            frame = self._latest
            next_frame = time.monotonic()
            while frame is not None:
                sink.write(frame)
                next_frame += 1 / self.fps
                if self._stop.wait(max(0, next_frame - time.monotonic())):
                    break
                frame = self._latest
        except OSError as error:
            self._error = error
        finally:
            try:
                sink.close()
            except OSError as error:
                self._error = error

    def __exit__(self, exc_type, exc, traceback):
        self._stop.set()
        self._ready.set()
        self._thread.join(timeout=5)
        if self._thread.is_alive():
            self._process.kill()
            self._thread.join()
        try:
            status = self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            status = self._process.wait()
        if status != 0 or self._error is not None:
            print(f"[RECORDING] MP4 export failed: {self.path}", flush=True)
        elif self._latest is not None:
            print(f"[RECORDING] Saved: {self.path}", flush=True)
