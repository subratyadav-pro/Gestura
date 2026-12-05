# """Filesystem discovery for YAML plugin manifests and global plugin config."""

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
