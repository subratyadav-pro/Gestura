"""Resolves compatible plugin factories without instantiating them."""
import importlib
from plugins.plugin_metadata import PluginMetadata
from types import ModuleType
from collections.abc import Callable
from core.base_module import BaseModule


class PluginLoader:
    
    def __init__(self, supported_api_version: int = 1) -> None:
        if type(supported_api_version) is not int :
            raise TypeError(f"{supported_api_version} should be an Integer ")
        if supported_api_version <= 0:
            raise ValueError(f"{supported_api_version} should be positive integer ")
        self._supported_api_version = supported_api_version
        
    def validate_compatibility(self, metadata: PluginMetadata ) -> None:
        if not isinstance(metadata, PluginMetadata):
            raise TypeError(f"{metadata} should be type of {PluginMetadata} ")
        if metadata.api_version != self._supported_api_version:
            raise ValueError(f"Plugin '{metadata.plugin_id}' requires API version {metadata.api_version}, but the loader supports API version {self._supported_api_version}.")
        
    def parse_entry_point(self, metadata: PluginMetadata) -> tuple[str, str]:
        if not isinstance(metadata, PluginMetadata):
            raise TypeError(f"{metadata} should be type of {PluginMetadata} ")
        module_path, attribute_name = metadata.entry_point.split(":")
        return module_path, attribute_name
    
    def import_module(self, module_path: str) -> ModuleType:
        if not isinstance(module_path, str):
            raise TypeError(f"{module_path} should be string ")
        if not module_path.strip():
            raise ValueError(f"{module_path} should not be empty ")
        try:
            imported_module = importlib.import_module(module_path)
            return imported_module
        except ImportError as e:
            raise ImportError(f"Failed to import module '{module_path}'") from e
        
        
    def resolve_factory(self, module: ModuleType, attribute_name: str) -> Callable[[], BaseModule]:
        if not isinstance(module, ModuleType):
            raise TypeError(f"{module} should be {ModuleType}  ")
        if not isinstance(attribute_name, str):
            raise TypeError(f"{attribute_name} should be string")
        if not attribute_name.strip():
            raise ValueError(f"{attribute_name} should not be empty ")
        try:
            attribute = getattr(module, attribute_name)
        except AttributeError as e:
            raise AttributeError(f"Module '{module.__name__}' has no attribute '{attribute_name}'") from e
        if not callable(attribute):
            raise TypeError(f"{attribute} should be callable ")
        return attribute 
    
    def load_factory(self, metadata: PluginMetadata) -> Callable[[], BaseModule]:
        self.validate_compatibility(metadata)
        module_path, attribute_name = self.parse_entry_point(metadata)
        imported_module = self.import_module(module_path)
        factory = self.resolve_factory(imported_module, attribute_name)
        return factory


            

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
