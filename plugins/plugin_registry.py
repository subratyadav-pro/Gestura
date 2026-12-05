# """Central registry storing discovered and manually registered plugins."""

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
