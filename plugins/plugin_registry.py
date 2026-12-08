"""Central registry storing discovered and manually registered plugins."""
from plugins.plugin_metadata import PluginMetadata

class PluginRegistry:
    """In-memory registry of validated plugin metadata."""
    def __init__(self) -> None:
        self._plugins: dict[str, PluginMetadata] = {}
    def register(self, metadata: PluginMetadata) -> None:
        if not isinstance(metadata, PluginMetadata):
            raise TypeError("Expected a PluginMetadata instance")
        if metadata.plugin_id in self._plugins:
            raise ValueError(f"Plugin '{metadata.plugin_id}' is already registered")
        
        self._plugins[metadata.plugin_id] = metadata
    
    def unregister(self, plugin_id: str) -> None:
        if not isinstance(plugin_id, str):
            raise TypeError(f"{plugin_id} should be a string ")
        if plugin_id not in self._plugins:
            raise KeyError(f"Plugin '{plugin_id}' is not registered")
        del self._plugins[plugin_id]
    
    def get(self, plugin_id: str) -> PluginMetadata:
        if not isinstance(plugin_id, str):
            raise TypeError(f"{plugin_id} should be string ")
        if plugin_id not in self._plugins:
            raise KeyError(f"Plugin '{plugin_id}' is not registered")
        return self._plugins[plugin_id]
    
    def contains(self, plugin_id: str) -> bool:
        if not isinstance(plugin_id, str):
            raise TypeError(f"{plugin_id} should be string ")
        return plugin_id in self._plugins
    
    def get_all(self) -> tuple[PluginMetadata, ...]:
        return tuple(self._plugins.values())
    
    def find_by_capability(self, capability: str) -> tuple[PluginMetadata, ...]:
        if not isinstance(capability, str):
            raise TypeError(f"{capability} should be in string ")
        
        if not  capability.strip():
            raise ValueError(f"{capability} should not be empty")
        matching_metadata_list : list[PluginMetadata] =[]
        for metadata in self._plugins.values():
            if capability in metadata.capabilities:
                matching_metadata_list.append(metadata)
        
        return tuple(matching_metadata_list)
            

    def count (self) ->int :
        return len(self._plugins)

        




# from typing import Callable

# from plugins.plugin_metadata import PluginMetadata


# class PluginRegistry:
#     """In-memory registry of PluginMetadata and optional factory overrides."""

#     def __init__(self) -> None:
#         self._plugins: dict[str, PluginMetadata] = {}
#         self._factories: dict[str, Callable[[], object]] = {}

#     def register(
#         self,
#         metadata: PluginMetadata,
#         factory: Callable[[], object] | None = None,
#         overwrite: bool = False,
#     ) -> None:
#         """Register plugin metadata and an optional explicit factory callable."""
#         if not isinstance(metadata, PluginMetadata):
#             raise TypeError("metadata must be an instance of PluginMetadata.")

#         if metadata.name in self._plugins and not overwrite:
#             raise ValueError(f"Plugin '{metadata.name}' is already registered.")

#         if factory is not None and not callable(factory):
#             raise TypeError("factory must be callable.")

#         self._plugins[metadata.name] = metadata
#         if factory is not None:
#             self._factories[metadata.name] = factory
#         elif overwrite and metadata.name in self._factories:
#             del self._factories[metadata.name]

#     def unregister(self, name: str) -> PluginMetadata:
#         """Remove a registered plugin by name and return its metadata."""
#         if name not in self._plugins:
#             raise KeyError(f"Plugin '{name}' is not registered.")
#         self._factories.pop(name, None)
#         return self._plugins.pop(name)

#     def has(self, name: str) -> bool:
#         """Return True if a plugin with the given name is registered."""
#         return name in self._plugins

#     def get(self, name: str) -> PluginMetadata:
#         """Return registered metadata for a plugin name."""
#         if name not in self._plugins:
#             raise KeyError(f"Plugin '{name}' is not registered.")
#         return self._plugins[name]

#     def get_factory(self, name: str) -> Callable[[], object] | None:
#         """Return an explicit factory override if one was registered."""
#         return self._factories.get(name)

#     def list_all(self) -> list[PluginMetadata]:
#         """Return all registered plugin metadata entries."""
#         return list(self._plugins.values())

#     def list_enabled(self) -> list[PluginMetadata]:
#         """Return metadata entries for enabled plugins."""
#         return [meta for meta in self._plugins.values() if meta.enabled]

#     def get_by_mode(self, mode_name: str, enabled_only: bool = True) -> list[PluginMetadata]:
#         """Return plugins supporting the given mode name."""
#         return [
#             meta
#             for meta in self._plugins.values()
#             if mode_name in meta.modes and (not enabled_only or meta.enabled)
#         ]

#     def get_by_category(self, category: str, enabled_only: bool = True) -> list[PluginMetadata]:
#         """Return plugins belonging to a specific category."""
#         return [
#             meta
#             for meta in self._plugins.values()
#             if meta.category == category and (not enabled_only or meta.enabled)
#         ]

#     def clear(self) -> None:
#         """Remove all plugins and factory overrides from the registry."""
#         self._plugins.clear()
#         self._factories.clear()
