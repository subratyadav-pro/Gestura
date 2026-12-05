# """High-level coordinator for plugin discovery, dependencies, and lifecycle."""

# from pathlib import Path
# from typing import Any, Callable

# from core.base_module import BaseModule
# from plugins.dependency_resolver import DependencyError, DependencyResolver
# from plugins.plugin_discovery import PluginDiscovery
# from plugins.plugin_loader import PluginLoader
# from plugins.plugin_metadata import PluginMetadata
# from plugins.plugin_registry import PluginRegistry


# class PluginManager:
#     """Facade managing Gestura's plugin registry, discovery, loading, and cleanup."""

#     def __init__(
#         self,
#         manifests_dir: Path | str = "plugins/manifests",
#         config_path: Path | str = "config/plugins.yaml",
#     ) -> None:
#         self.registry = PluginRegistry()
#         self.discovery = PluginDiscovery(manifests_dir=manifests_dir, config_path=config_path)
#         self.resolver = DependencyResolver()
#         self.loader = PluginLoader()
#         self._global_config: dict[str, Any] = {}

#     def discover(self, strict: bool = False) -> list[PluginMetadata]:
#         """Discover manifests on disk and load global plugin configuration."""
#         self._global_config = self.discovery.load_global_config()
#         return self.discovery.discover_and_register(
#             self.registry,
#             strict=strict,
#             overwrite=True,
#         )

#     def register_plugin(
#         self,
#         metadata: PluginMetadata,
#         factory: Callable[[], object] | None = None,
#         overwrite: bool = False,
#     ) -> None:
#         """Manually register a plugin metadata entry and optional factory."""
#         self.registry.register(metadata, factory=factory, overwrite=overwrite)

#     def enable(self, name: str) -> None:
#         """Enable a registered plugin."""
#         self.registry.get(name).enabled = True

#     def disable(self, name: str, force: bool = False) -> None:
#         """Disable a registered plugin, checking active dependents unless forced."""
#         metadata = self.registry.get(name)
#         if not force:
#             active_dependents = [
#                 dep
#                 for dep in self.resolver.get_dependents(name, self.registry)
#                 if self.registry.get(dep).enabled
#             ]
#             if active_dependents:
#                 raise DependencyError(
#                     f"Cannot disable '{name}'; enabled plugins depend on it: {active_dependents}"
#                 )
#         if self.loader.is_loaded(name):
#             self.loader.unload(name)
#         metadata.enabled = False

#     def load_plugins(self, plugin_names: list[str]) -> dict[str, BaseModule]:
#         """Resolve dependencies and load the requested plugins in order."""
#         strict_deps = bool(self._global_config.get("strict_dependencies", True))
#         ordered_names = self.resolver.resolve(
#             plugin_names,
#             registry=self.registry,
#             require_enabled=strict_deps,
#         )
#         metadata_list = [self.registry.get(name) for name in ordered_names]
#         factories = {
#             name: factory
#             for name in ordered_names
#             if (factory := self.registry.get_factory(name)) is not None
#         }
#         return self.loader.load_many(metadata_list, factories=factories)

#     def load_plugin(self, name: str) -> BaseModule:
#         """Load a single plugin (along with its dependencies) and return its instance."""
#         loaded = self.load_plugins([name])
#         return loaded[name]

#     def load_for_mode(self, mode: Any) -> dict[str, BaseModule]:
#         """Load all plugins configured or tagged for the given GesturaMode."""
#         mode_name = mode.name if hasattr(mode, "name") else str(mode)
#         mode_map = self._global_config.get("mode_plugins") or {}
#         if mode_name in mode_map:
#             targets = list(mode_map[mode_name] or [])
#         else:
#             targets = [meta.name for meta in self.registry.get_by_mode(mode_name, enabled_only=True)]

#         if not targets:
#             return {}
#         return self.load_plugins(targets)

#     def unload_plugin(self, name: str) -> bool:
#         """Unload a single plugin if no loaded plugin depends on it."""
#         loaded = self.loader.get_loaded()
#         loaded_dependents = [
#             dep
#             for dep in self.resolver.get_dependents(name, self.registry)
#             if dep in loaded
#         ]
#         if loaded_dependents:
#             raise DependencyError(
#                 f"Cannot unload '{name}' while dependent plugins are loaded: {loaded_dependents}"
#             )
#         return self.loader.unload(name)

#     def unload_all(self) -> bool:
#         """Unload and clean up all loaded plugins."""
#         return self.loader.unload_all()

#     def get_plugin(self, name: str) -> BaseModule | None:
#         """Return a loaded plugin instance by name, or None if not loaded."""
#         return self.loader.get_loaded().get(name)

#     def get_loaded_plugins(self) -> dict[str, BaseModule]:
#         """Return all currently loaded plugin instances."""
#         return self.loader.get_loaded()

#     def list_plugins(self, enabled_only: bool = False) -> list[PluginMetadata]:
#         """List registered plugin metadata."""
#         return self.registry.list_enabled() if enabled_only else self.registry.list_all()
