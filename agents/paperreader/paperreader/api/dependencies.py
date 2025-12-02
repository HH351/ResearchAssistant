"""Shared dependencies for API routes."""

from paperreader.api.task_manager import task_manager


def get_task_manager():
    """Dependency to get the global task manager instance.

    Returns:
        TaskManager: Global task manager
    """
    return task_manager
