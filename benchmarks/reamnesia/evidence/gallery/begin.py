import time
from datetime import UTC, datetime
from pathlib import Path

path = Path("start")
if not path.exists():
    with path.open("x") as stream:
        stream.write(str(time.time()))
end = float(path.read_text()) + 240
print(
    "Deadline",
    datetime.fromtimestamp(end, UTC).isoformat(),
    "seconds left",
    int(end - time.time()),
)
print(Path("TASK.md").read_text())
