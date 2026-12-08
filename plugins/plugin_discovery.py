"""Filesystem discovery and parsing of YAML plugin manifests."""

from collections.abc import Hashable
from pathlib import Path
from typing import Any 
import yaml
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from yaml.nodes import MappingNode
from yaml.constructor import ConstructorError


class UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        if not isinstance(node, MappingNode):
            return super().construct_mapping(node, deep)
        seen_keys : set =  set()
        for key_node, _ in node.value:
            
            if key_node.tag == "tag:yaml.org,2002:merge":
                raise ConstructorError("While constructing a mapping",node.start_mark,"YAML merge keys are not supported",key_node.start_mark) 

            key = self.construct_object(key_node, deep=deep)
            try:
                hash(key)
            except TypeError as e:
                raise ConstructorError("While constructing a mapping",node.start_mark,"Found an unhashable key",key_node.start_mark) from e
            if key in seen_keys:
                raise ConstructorError("While constructing a mapping",node.start_mark,f"Duplicate key: {key!r}",key_node.start_mark)
            seen_keys.add(key)
        return super().construct_mapping(node, deep)


    

class PluginDiscovery:
    def __init__(self , mainfest_dir: Path | str) -> None:
        if not isinstance(mainfest_dir, (str, Path )):
            raise TypeError(f"{mainfest_dir} should be string or path ")
        if isinstance(mainfest_dir, str):
            if not mainfest_dir.strip():
                raise ValueError(f"{mainfest_dir} cannot be empty String ")
        mainfest_path = Path(mainfest_dir)
        resolve_mainfest = mainfest_path.resolve()
        if not resolve_mainfest.exists():
            raise FileNotFoundError(f"File {resolve_mainfest} not found")
        if not resolve_mainfest.is_dir():
            raise NotADirectoryError(f"{resolve_mainfest} is not a Directory ")
        self._manifest_directory = resolve_mainfest
        
    def find_manifests(self) -> tuple[Path, ...]:
        if not self._manifest_directory.exists():
            raise FileNotFoundError(f"{self._manifest_directory} is not found ")
        if not self._manifest_directory.is_dir():
            raise NotADirectoryError(f"{self._manifest_directory} is not a Directory ")
        manifest_files = []
        for path in self._manifest_directory.iterdir():
            if path.is_file():
                if path.suffix.lower() in ( ".yaml", ".yml"):
                    manifest_files.append(path)
        return tuple(sorted(manifest_files))

    def read_manifest(self, manifest_path: Path) -> dict:
        if not isinstance(manifest_path, Path):
            raise TypeError("Manifest path must be a Path object")
        if not manifest_path.exists():
            raise FileNotFoundError(f"{manifest_path} is not found ")
        if manifest_path.is_dir():
            raise IsADirectoryError(f"{manifest_path} should not be directory ")
        if not manifest_path.is_file():
            raise ValueError(f"{manifest_path} should be file ")
        if manifest_path.suffix.lower() not in (".yaml", ".yml"): 
            raise ValueError(f"{manifest_path} should be a yaml or yml file ")
        try:
            with manifest_path.open("r", encoding="utf-8") as file:
                data = yaml.load(file, Loader=UniqueKeySafeLoader)
        except yaml.YAMLError as e:
                raise ValueError(f"Invalid YAML content in '{manifest_path}'") from e
        if data is None:
            raise ValueError(f"Invalid Data ")
        if type(data) is not dict:
            raise ValueError("Manifest content must be a dictionary")
        return data
    
    
    def validate_manifest(self, data: dict) -> None:
        if type(data) is not dict:
            raise TypeError(f"{data} should be dictionary ")
        for key in data:
            if  not isinstance(key, str):
                raise TypeError(f"{key} should be a string ")
        required_fields = { "plugin_id", "name", "version", "api_version", "entry_point"}
        optional_fields = {"description", "dependencies", "capabilities"}
        allowed_fields = required_fields | optional_fields
        provided_fields = set(data.keys())
        missing_fields = required_fields - provided_fields
        if missing_fields:
            raise ValueError(f"{missing_fields} should be empty ")
        unknown_fields = provided_fields - allowed_fields

        if unknown_fields:
            raise ValueError(f"{unknown_fields} should be empty ")
        if "dependencies" in data:
            if not isinstance(data["dependencies"] , list):
                raise TypeError(f"dependencies should be list ")
        if "capabilities" in data:
            if not isinstance(data["capabilities"] , list):
                raise TypeError("capabilities should be list ")
         
    def parse_manifest(self, data: dict) -> PluginMetadata:
        self.validate_manifest(data)
        copied = data.copy()   
        if "dependencies" in copied:
            copied["dependencies"]  = tuple(copied["dependencies"])
        if "capabilities" in  copied:
            copied["capabilities"] = tuple(copied["capabilities"])
        return PluginMetadata(**copied)

    def discover(self) -> tuple[PluginMetadata, ...]:
        result_find_manifests = self.find_manifests()
        discovered_plugins : list[PluginMetadata] = []
        seen_ids : set[str] = set()
        for i in result_find_manifests:
            try:
                data = self.read_manifest(i)
                metadata = self.parse_manifest(data)
            except TypeError  as e:
                raise TypeError(f"Invalid manifest '{i}': {e}") from e

            except ValueError  as e:
                raise ValueError(f"Invalid manifest '{i}': {e}") from e
            if metadata.plugin_id in seen_ids:
                raise ValueError(f"Duplicate plugin ID '{metadata.plugin_id}' in '{i}'")
            seen_ids.add(metadata.plugin_id)
            discovered_plugins.append(metadata)
        return tuple(discovered_plugins)

    def register_discovered(self, registry: PluginRegistry, discovered_plugins: tuple[PluginMetadata, ...]) -> None:
        if not isinstance(registry, PluginRegistry):
            raise TypeError(f"{registry} should be type of {PluginRegistry}")
        if not isinstance(discovered_plugins, tuple):
            raise TypeError(f"{discovered_plugins} should be tuple")
        
        
        seen_ids : set[str] = set()
        for metadata in discovered_plugins:
            if not isinstance(metadata, PluginMetadata):
                raise TypeError(f"{metadata} should be type of {PluginMetadata}")
            if metadata.plugin_id in seen_ids:
                raise ValueError(f"Duplicate found in {metadata.plugin_id} and {seen_ids}")
            if registry.contains(metadata.plugin_id):
                raise ValueError(f"Plugin '{metadata.plugin_id}' is already registered")
            seen_ids.add(metadata.plugin_id)
        for metadata in discovered_plugins:
            registry.register(metadata)
        
    def discover_and_register(self, registry: PluginRegistry) -> tuple[PluginMetadata, ...]:
        if not isinstance(registry, PluginRegistry):
            raise TypeError(f"{registry} should be type of {PluginRegistry}")
        discovered_plugins = self.discover()
        self.register_discovered(registry, discovered_plugins)
        return discovered_plugins


# from pathlib import Path
# from typing import Any

# import yaml

# from plugins.plugin_metadata import PluginMetadata
# from plugins.plugin_registry import PluginRegistry


# class PluginDiscovery:
#     """Scans manifest directories and applies config/plugins.yaml overrides."""

#     def __init__(
#         self,
#         manifests_dir: Path | str = "plugins/manifests",
#         config_path: Path | str = "config/plugins.yaml",
#     ) -> None:
#         self.manifests_dir = Path(manifests_dir)
#         self.config_path = Path(config_path)

#     def load_global_config(self) -> dict[str, Any]:
#         """Load global plugin settings from config/plugins.yaml if present."""
#         if not self.config_path.is_file():
#             return {}
#         with self.config_path.open("r", encoding="utf-8") as handle:
#             data = yaml.safe_load(handle) or {}
#         if not isinstance(data, dict):
#             raise ValueError(f"Invalid plugins config format in {self.config_path}")
#         return data

#     def discover(self, strict: bool = False) -> list[PluginMetadata]:
#         """Discover all YAML plugin manifests and apply global overrides."""
#         global_cfg = self.load_global_config()
#         effective_dir = Path(global_cfg.get("manifests_dir", self.manifests_dir))
#         if not effective_dir.is_dir():
#             if strict:
#                 raise FileNotFoundError(f"Plugin manifests directory not found: {effective_dir}")
#             return []

#         enabled_list = set(global_cfg.get("enabled_plugins") or [])
#         disabled_list = set(global_cfg.get("disabled_plugins") or [])
#         overrides = global_cfg.get("overrides") or {}

#         manifest_files = sorted(
#             list(effective_dir.glob("*.yaml")) + list(effective_dir.glob("*.yml"))
#         )

#         discovered: list[PluginMetadata] = []
#         for manifest_file in manifest_files:
#             try:
#                 metadata = PluginMetadata.from_yaml(manifest_file)
#             except Exception:
#                 if strict:
#                     raise
#                 continue

#             self._apply_overrides(metadata, enabled_list, disabled_list, overrides)
#             discovered.append(metadata)

#         return discovered

#     def discover_and_register(
#         self,
#         registry: PluginRegistry,
#         strict: bool = False,
#         overwrite: bool = True,
#     ) -> list[PluginMetadata]:
#         """Discover manifests and register them into the supplied PluginRegistry."""
#         discovered = self.discover(strict=strict)
#         for metadata in discovered:
#             registry.register(metadata, overwrite=overwrite)
#         return discovered

#     @staticmethod
#     def _apply_overrides(
#         metadata: PluginMetadata,
#         enabled_list: set[str],
#         disabled_list: set[str],
#         overrides: dict[str, Any],
#     ) -> None:
#         if metadata.name in disabled_list:
#             metadata.enabled = False
#         elif enabled_list and metadata.name in enabled_list:
#             metadata.enabled = True

#         plugin_override = overrides.get(metadata.name)
#         if isinstance(plugin_override, dict):
#             if "enabled" in plugin_override:
#                 metadata.enabled = bool(plugin_override["enabled"])
#             if isinstance(plugin_override.get("config"), dict):
#                 metadata.config.update(plugin_override["config"])
