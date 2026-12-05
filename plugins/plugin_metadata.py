"""Plugin metadata definition and validation."""
from dataclasses import dataclass
import re, keyword

@dataclass(frozen=True)
class PluginMetadata:
    """Structured metadata describing a Gestura plugin."""
    plugin_id : str
    name : str
    version: str
    api_version: int 
    entry_point : str
    description: str = ""
    dependencies : tuple[str, ...] = ()
    capabilities : tuple[str, ...] = ()
    

    def __post_init__(self):
        if not isinstance(self.plugin_id, str):
            raise TypeError("Plugin id should be in string ")
        if not self.plugin_id.strip():
            raise ValueError("Plugin id cannot be empty ")
        result = re.fullmatch(r"[a-z][a-z0-9_.-]*", self.plugin_id)
        if result is None:
            raise ValueError("Given plugin id does not match the format ")
        if not isinstance(self.name, str):
            raise TypeError("Name should be in string ")
        if not self.name.strip():
            raise ValueError("Name cannot be empty ")
        if type(self.api_version) is not int:
            raise TypeError("API Version should be an integer ")
        if self.api_version<=0:
            raise ValueError("API Version cannot be equal or less than zero ")
        if not isinstance(self.version, str):
            raise TypeError("Version should be string ")
        result_version = re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", self.version)
        if result_version is None:
            raise ValueError("Given version doesn't match the format")
        if not isinstance(self.entry_point, str):
            raise TypeError("Entry Point should be in string ")
        colon = self.entry_point.count(":")
        if colon != 1:
            raise ValueError("The given entry is invalid ")
        
        module_path, attribute = self.entry_point.split(":")
        parts = module_path.split(".")
        for component in parts:
            if not component.isidentifier():
                raise ValueError(f"Invalid module path component: {component}")
            if keyword.iskeyword(component):
                raise ValueError("This is the reserved keyword.")
        if not attribute.isidentifier():
            raise ValueError("Attribute is not the standard string ")
        if keyword.iskeyword(attribute):
            raise ValueError("This is the reserved keyword .")
        
        if not isinstance(self.description, str):
            raise TypeError("Description should be in string ")

        if not isinstance(self.dependencies, tuple) :
            raise TypeError("Dependencies must be in tuple ")
        for dependency in self.dependencies:
            if not isinstance(dependency, str):
                raise TypeError(f"{dependency} should be in string ")
            dependency_result = re.fullmatch(r"[a-z][a-z0-9_.-]*", dependency)
            if dependency_result is None:
                raise ValueError(f"{dependency} does not match the required format ")
            if dependency == self.plugin_id:
                raise ValueError(f"{dependency} cannot be same as {self.plugin_id}")
        if len(self.dependencies) != len(set(self.dependencies)):
            raise ValueError("Duplicate plugin dependencies are not allowed")
        
        
        if not isinstance(self.capabilities, tuple):
            raise TypeError(f"{self.capabilities} should be tuple")
        for capability in self.capabilities:
            if not isinstance(capability, str):
                raise TypeError(f"{capability} should be in string" )
            if not capability.strip():
                raise ValueError(f"{capability} cannot be empty ")
        if len(self.capabilities) != len(set(self.capabilities)):
            raise ValueError("Duplicate plugin capabilities are not allowed")































































































































































































































# from dataclasses import dataclass, field
# from pathlib import Path
# from typing import Any

# import yaml


# @dataclass
# class PluginMetadata:
#     """Structured metadata describing a Gestura plugin."""

#     name: str
#     entry_point: str
#     version: str = "1.0.0"
#     description: str = ""
#     category: str = "general"
#     enabled: bool = True
#     dependencies: list[str] = field(default_factory=list)
#     modes: list[str] = field(default_factory=list)
#     config: dict[str, Any] = field(default_factory=dict)
#     manifest_path: Path | None = None

#     def __post_init__(self) -> None:
#         if not isinstance(self.name, str) or not self.name.strip():
#             raise ValueError("Plugin name must be a non-empty string.")
#         self.name = self.name.strip()

#         if not isinstance(self.entry_point, str) or ":" not in self.entry_point:
#             raise ValueError(
#                 f"Invalid entry_point '{self.entry_point}' for plugin '{self.name}'. "
#                 "Expected 'module.path:ClassName'."
#             )
#         module_part, class_part = self.entry_point.split(":", 1)
#         if not module_part.strip() or not class_part.strip():
#             raise ValueError(
#                 f"Invalid entry_point '{self.entry_point}' for plugin '{self.name}'."
#             )

#         self.version = str(self.version).strip() if self.version else "1.0.0"
#         self.description = str(self.description) if self.description is not None else ""
#         self.category = str(self.category).strip() if self.category else "general"
#         self.enabled = bool(self.enabled)
#         self.dependencies = [str(dep).strip() for dep in (self.dependencies or []) if str(dep).strip()]
#         self.modes = [str(mode).strip() for mode in (self.modes or []) if str(mode).strip()]
#         self.config = dict(self.config or {})

#     @property
#     def module_path(self) -> str:
#         """Return the Python module import path from entry_point."""
#         return self.entry_point.split(":", 1)[0].strip()

#     @property
#     def class_name(self) -> str:
#         """Return the target class or factory name from entry_point."""
#         return self.entry_point.split(":", 1)[1].strip()

#     @classmethod
#     def from_dict(
#         cls,
#         data: dict[str, Any],
#         manifest_path: Path | str | None = None,
#     ) -> "PluginMetadata":
#         """Build PluginMetadata from a mapping loaded from a manifest."""
#         if not isinstance(data, dict):
#             raise ValueError("Plugin manifest data must be a dictionary.")

#         entry_point = data.get("entry_point")
#         if not entry_point and data.get("module") and data.get("class"):
#             entry_point = f"{data['module']}:{data['class']}"

#         path_obj = Path(manifest_path) if manifest_path is not None else None
#         return cls(
#             name=data.get("name", ""),
#             entry_point=entry_point or "",
#             version=data.get("version", "1.0.0"),
#             description=data.get("description", ""),
#             category=data.get("category", "general"),
#             enabled=data.get("enabled", True),
#             dependencies=data.get("dependencies", []),
#             modes=data.get("modes", []),
#             config=data.get("config", {}),
#             manifest_path=path_obj,
#         )

#     @classmethod
#     def from_yaml(cls, path: Path | str) -> "PluginMetadata":
#         """Load and validate a plugin manifest YAML file."""
#         manifest = Path(path)
#         if not manifest.is_file():
#             raise FileNotFoundError(f"Plugin manifest not found: {manifest}")

#         with manifest.open("r", encoding="utf-8") as handle:
#             raw = yaml.safe_load(handle) or {}

#         return cls.from_dict(raw, manifest_path=manifest)

#     def to_dict(self) -> dict[str, Any]:
#         """Serialize metadata into a plain dictionary."""
#         return {
#             "name": self.name,
#             "version": self.version,
#             "description": self.description,
#             "entry_point": self.entry_point,
#             "category": self.category,
#             "enabled": self.enabled,
#             "dependencies": list(self.dependencies),
#             "modes": list(self.modes),
#             "config": dict(self.config),
#             "manifest_path": str(self.manifest_path) if self.manifest_path else None,
#         }
