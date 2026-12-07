"""High-level coordinator for plugin discovery, dependency resolution, and factory preparation."""

from collections.abc import Callable
from core.base_module import BaseModule
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader

class PluginManager:
    def __init__(self, registry: PluginRegistry, discovery: PluginDiscovery, resolver: DependencyResolver, loader:PluginLoader) -> None:
        if not isinstance(registry, PluginRegistry):
            raise TypeError(f"{registry} should be {PluginRegistry}")
        if not isinstance(discovery, PluginDiscovery):
            raise TypeError(f"{discovery} should be {PluginDiscovery}")
        if not isinstance(resolver, DependencyResolver):
            raise TypeError(f"{resolver} should be {DependencyResolver}")
        if not isinstance(loader, PluginLoader):
            raise TypeError(f"{loader} should be {PluginLoader}")
        if resolver._registry is not registry:
            raise ValueError("DependencyResolver must use the same PluginRegistry instance")
        self._registry = registry
        self._discovery = discovery
        self._loader = loader
        self._resolver = resolver
        
    def discover_plugins(self) -> tuple[PluginMetadata, ...]:
        returned_metadata = self._discovery.discover_and_register(self._registry)
        return returned_metadata
    
    def get_plugin(self, plugin_id: str) -> PluginMetadata:
        metadata = self._registry.get(plugin_id)
        return metadata

    def get_all_plugins(self) -> tuple[PluginMetadata, ...]:
        return tuple(self._registry.get_all())
    
    def has_plugin(self, plugin_id: str) -> bool:
        return self._registry.contains(plugin_id)
    
    def find_by_capability(self, capability: str) -> tuple[PluginMetadata, ...]:
        return tuple(self._registry.find_by_capability(capability))

    def resolve_plugins(self, plugin_ids: tuple[str, ...]) -> tuple[str, ...]:
        return self._resolver.resolve(plugin_ids)
    
    def validate_plugins(self, plugin_ids: tuple[str, ...]) -> None:
        loading_order = self.resolve_plugins(plugin_ids)
        for plugin_id in loading_order:
            metadata = self.get_plugin(plugin_id)
            self._loader.validate_compatibility(metadata)
        
    def load_plugin_factory(self, plugin_id: str) -> Callable[[], BaseModule]:
        metadata = self.get_plugin(plugin_id)
        factory = self._loader.load_factory(metadata)
        return factory
    def prepare_plugins(self, plugin_ids: tuple[str, ...]) -> dict[str, Callable[[], BaseModule]]:
        loading_order = self.resolve_plugins(plugin_ids)
        prepared_factories  : dict[str, Callable[[], BaseModule]] = {}
        for plugin_id in loading_order:
            metadata = self.get_plugin(plugin_id)
            self._loader.validate_compatibility(metadata)
        for plugin_id in loading_order:
            factory = self.load_plugin_factory(plugin_id)
            prepared_factories[plugin_id] = factory
        return prepared_factories
    
    def get_cleanup_order(self, plugin_ids: tuple[str, ...]) -> tuple[str, ...]:
        return self._resolver.get_cleanup_order(plugin_ids)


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
