# """Dynamic instantiation, initialization, and cleanup of Gestura plugins."""

# import importlib
# from typing import Callable

# from core.base_module import BaseModule
# from plugins.plugin_metadata import PluginMetadata


# class PluginLoadError(Exception):
#     """Raised when importing, instantiating, or initializing a plugin fails."""


# class PluginLoader:
#     """Loads BaseModule-compatible plugin instances and manages their lifecycle."""

#     def __init__(self) -> None:
#         self._loaded: dict[str, BaseModule] = {}

#     def import_factory(self, metadata: PluginMetadata) -> Callable[[], object]:
#         """Dynamically import the plugin class/factory defined in metadata.entry_point."""
#         try:
#             module = importlib.import_module(metadata.module_path)
#             factory = getattr(module, metadata.class_name)
#         except Exception as exc:
#             raise PluginLoadError(
#                 f"Failed to import '{metadata.entry_point}' for plugin '{metadata.name}': {exc}"
#             ) from exc

#         if not callable(factory):
#             raise PluginLoadError(
#                 f"Entry point '{metadata.entry_point}' for plugin '{metadata.name}' is not callable."
#             )
#         return factory

#     def instantiate(
#         self,
#         metadata: PluginMetadata,
#         factory: Callable[[], object] | None = None,
#     ) -> BaseModule:
#         """Create a plugin instance and verify it implements BaseModule."""
#         target_factory = factory or self.import_factory(metadata)
#         try:
#             instance = target_factory()
#         except Exception as exc:
#             raise PluginLoadError(
#                 f"Failed to instantiate plugin '{metadata.name}': {exc}"
#             ) from exc

#         if not isinstance(instance, BaseModule):
#             raise PluginLoadError(
#                 f"Plugin '{metadata.name}' must inherit from BaseModule."
#             )
#         return instance

#     def load_many(
#         self,
#         metadata_list: list[PluginMetadata],
#         factories: dict[str, Callable[[], object]] | None = None,
#     ) -> dict[str, BaseModule]:
#         """Instantiate and initialize a sequence of plugins with rollback on failure."""
#         factories = factories or {}
#         newly_loaded: list[str] = []

#         try:
#             for metadata in metadata_list:
#                 if metadata.name in self._loaded:
#                     continue
#                 instance = self.instantiate(metadata, factory=factories.get(metadata.name))
#                 self._loaded[metadata.name] = instance
#                 newly_loaded.append(metadata.name)

#             for name in newly_loaded:
#                 instance = self._loaded[name]
#                 if instance.initialize() is not True:
#                     raise PluginLoadError(f"Plugin '{name}' initialize() returned False.")

#             return self.get_loaded()
#         except Exception:
#             for name in reversed(newly_loaded):
#                 self._safe_cleanup(name)
#             raise

#     def unload(self, name: str) -> bool:
#         """Clean up and unload a single plugin by name."""
#         if name not in self._loaded:
#             return True
#         return self._safe_cleanup(name)

#     def unload_all(self) -> bool:
#         """Clean up all loaded plugins in reverse initialization order."""
#         success = True
#         for name in reversed(list(self._loaded.keys())):
#             if not self._safe_cleanup(name):
#                 success = False
#         return success

#     def is_loaded(self, name: str) -> bool:
#         """Return True if the plugin is currently loaded."""
#         return name in self._loaded

#     def get_loaded(self) -> dict[str, BaseModule]:
#         """Return a shallow copy of currently loaded plugin instances."""
#         return self._loaded.copy()

#     def _safe_cleanup(self, name: str) -> bool:
#         instance = self._loaded.get(name)
#         if instance is None:
#             return True
#         try:
#             result = instance.cleanup()
#             if result is True or result is None:
#                 del self._loaded[name]
#                 return True
#             return False
#         except Exception:
#             return False
