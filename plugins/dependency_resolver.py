"""Dependency resolution and topological ordering of Gestura plugins."""

from plugins.plugin_registry import PluginRegistry


class DependencyResolver:
    def __init__(self, registry: PluginRegistry) -> None:
        if not isinstance(registry, PluginRegistry):
            raise TypeError(f"{registry} should be type of {PluginRegistry}")
        self._registry = registry
        
    def get_dependencies(self, plugin_id: str) -> tuple[str, ...]:
        if not isinstance(plugin_id, str):
            raise TypeError(f"{plugin_id} should be string ")
        if not plugin_id.strip():
            raise ValueError(f"{plugin_id} should not be empty ")
        metadata = self._registry.get(plugin_id)
        return metadata.dependencies
    
    def _visit(self, plugin_id: str, visiting: set[str] , visited: set[str], path: list[str], resolved: list[str]) -> None:
        if plugin_id in visited:
            return 
        if plugin_id in visiting:
            start_index = path.index(plugin_id)
            cycle = path[start_index:]
            cycle.append(plugin_id)
            raise ValueError(f"Circular dependency detected: {' -> '.join(cycle)}")
        if not self._registry.contains(plugin_id):
            raise KeyError(f"Missing plugin '{plugin_id}' in dependency path: "f"{' -> '.join(path + [plugin_id])}")

        visiting.add(plugin_id)
        path.append(plugin_id)
        dependencies = self.get_dependencies(plugin_id)
        for dependency in dependencies:
            self._visit(dependency, visiting, visited, path, resolved)
        visiting.remove(plugin_id)
        path.pop()
        visited.add(plugin_id)
        resolved.append(plugin_id)
    
    def resolve(self, plugin_ids : tuple[str, ...]) -> tuple[str, ...]:
        if not isinstance(plugin_ids, tuple):
            raise TypeError(f"{plugin_ids} should be tuple")
        for plugin_id in plugin_ids:
            if not isinstance(plugin_id, str):
                raise TypeError(f"{plugin_id} should be string ")
            
            if not plugin_id.strip():
                raise ValueError(f"{plugin_id} should not be empty ")
        visiting: set[str] = set()
        visited: set[str] = set()
        path : list[str] = []
        resolved: list[str] = []
        for plugin_id in plugin_ids:
            self._visit(plugin_id, visiting, visited, path, resolved)
        return tuple(resolved)


    def resolve_all(self) -> tuple[str, ...]:
        metadata_objects =  self._registry.get_all()
        plugin_ids : list[str] = []
        for metadata in metadata_objects:
            plugin_ids.append(metadata.plugin_id)
        result = self.resolve(tuple(plugin_ids))
        return result 
    
    def validate_dependencies(self) -> None:
        self.resolve_all()


    def get_cleanup_order(self, plugin_ids: tuple[str, ...] ) -> tuple[str, ...]:
        loading_order = self.resolve(plugin_ids)
        loading_order = tuple(reversed(loading_order))
        return loading_order















 






























# """Topological dependency resolution for Gestura plugins."""

# from plugins.plugin_registry import PluginRegistry


# class DependencyError(Exception):
#     """Base exception raised when plugin dependencies cannot be resolved."""


# class MissingDependencyError(DependencyError):
#     """Raised when a required or transitive plugin dependency is unavailable."""


# class CircularDependencyError(DependencyError):
#     """Raised when a cycle is detected in plugin dependencies."""


# class DependencyResolver:
#     """Resolves plugin initialization order with missing and cycle detection."""

#     _UNVISITED = 0
#     _VISITING = 1
#     _VISITED = 2

#     def resolve(
#         self,
#         requested_names: list[str],
#         registry: PluginRegistry,
#         require_enabled: bool = True,
#     ) -> list[str]:
#         """Return an ordered list of plugin names (dependencies before dependents)."""
#         if not requested_names:
#             return []

#         state: dict[str, int] = {}
#         order: list[str] = []

#         def visit(name: str, trail: list[str]) -> None:
#             current_state = state.get(name, self._UNVISITED)
#             if current_state == self._VISITED:
#                 return
#             if current_state == self._VISITING:
#                 cycle = " -> ".join(trail + [name])
#                 raise CircularDependencyError(f"Circular plugin dependency detected: {cycle}")

#             if not registry.has(name):
#                 parent = trail[-1] if trail else None
#                 if parent:
#                     raise MissingDependencyError(
#                         f"Plugin '{parent}' requires missing plugin '{name}'."
#                     )
#                 raise MissingDependencyError(f"Requested plugin '{name}' is not registered.")

#             metadata = registry.get(name)
#             if require_enabled and not metadata.enabled:
#                 raise DependencyError(f"Plugin '{name}' is disabled.")

#             state[name] = self._VISITING
#             for dep in metadata.dependencies:
#                 visit(dep, trail + [name])
#             state[name] = self._VISITED
#             order.append(name)

#         for plugin_name in requested_names:
#             visit(plugin_name, [])

#         return order

#     def resolve_all(
#         self,
#         registry: PluginRegistry,
#         enabled_only: bool = True,
#     ) -> list[str]:
#         """Resolve initialization order for all plugins in the registry."""
#         targets = registry.list_enabled() if enabled_only else registry.list_all()
#         return self.resolve(
#             [meta.name for meta in targets],
#             registry=registry,
#             require_enabled=enabled_only,
#         )

#     def get_dependents(self, name: str, registry: PluginRegistry) -> list[str]:
#         """Return names of registered plugins that directly depend on `name`."""
#         return [
#             meta.name
#             for meta in registry.list_all()
#             if name in meta.dependencies
#         ]
