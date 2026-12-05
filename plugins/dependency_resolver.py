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
