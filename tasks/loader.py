"""Load and validate TaskSpec JSON files from the tasks directory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from checker.models import TaskSpec

DEFAULT_TASKS_DIR = Path(__file__).resolve().parent


def load_task(path: Path) -> TaskSpec:
    data = json.loads(path.read_text(encoding="utf-8"))
    return TaskSpec.model_validate(data)


def load_all_tasks(tasks_dir: Path = DEFAULT_TASKS_DIR) -> dict[str, TaskSpec]:
    tasks: dict[str, TaskSpec] = {}
    for json_path in sorted(tasks_dir.glob("*.json")):
        task = load_task(json_path)
        tasks[task.task_id] = task
    return tasks


def task_file_sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a task JSON file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_task_hashes(tasks_dir: Path = DEFAULT_TASKS_DIR) -> dict[str, str]:
    """Map each task_id to the SHA-256 hash of its source JSON file."""
    hashes: dict[str, str] = {}
    for json_path in sorted(tasks_dir.glob("*.json")):
        task = load_task(json_path)
        hashes[task.task_id] = task_file_sha256(json_path)
    return hashes
