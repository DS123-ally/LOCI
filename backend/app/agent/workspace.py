from pathlib import Path


class WorkspaceSafetyError(ValueError):
    pass


def ensure_inside_workspace(workspace: Path, target: Path) -> None:
    workspace_root = workspace.resolve()
    resolved_target = target.resolve()
    if workspace_root == resolved_target:
        return
    if workspace_root not in resolved_target.parents:
        raise WorkspaceSafetyError("Path escapes the session workspace.")
