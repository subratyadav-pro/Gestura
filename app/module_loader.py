"""On-demand application module loading."""

from core.base_module import BaseModule
from collections.abc import Callable


class ModuleLoader:

    def __init__(self) -> None:

        self.loaded_modules: dict[str, BaseModule] = {}
        self._dependencies: dict[str, tuple[str, ...]] = {}
        self._initialized_modules: set[str] = set()


    def validate_loading_plan(
        self,
        factories: dict[str, Callable[[], BaseModule]],
        dependencies: dict[str, tuple[str, ...]]
    ) -> None:

        if not isinstance(factories, dict):
            raise TypeError("Factories should be a dictionary")

        if not isinstance(dependencies, dict):
            raise TypeError("Dependencies should be a dictionary")

        if not factories:
            raise ValueError("Factories should not be empty")

        # Validate factories
        for module_id, factory in factories.items():

            if not isinstance(module_id, str):
                raise TypeError(f"{module_id} should be string")

            if not module_id.strip():
                raise ValueError("Module ID should not be empty")

            if not callable(factory):
                raise TypeError(f"{factory} is not callable")

        # Validate dependency dictionary keys
        for module_id in dependencies:

            if not isinstance(module_id, str):
                raise TypeError(f"{module_id} should be string")

            if not module_id.strip():
                raise ValueError("Module ID should not be empty")

        # Compare dictionary keys
        factory_keys = set(factories.keys())
        dependency_keys = set(dependencies.keys())

        if factory_keys != dependency_keys:
            raise ValueError(
                "Factory and dependency keys should be equal"
            )

        # Validate dependency relationships
        for module_id, module_dependencies in dependencies.items():

            if not isinstance(module_dependencies, tuple):
                raise TypeError(
                    f"{module_dependencies} should be tuple"
                )

            seen: set[str] = set()

            for dependency_id in module_dependencies:

                if not isinstance(dependency_id, str):
                    raise TypeError(
                        f"{dependency_id} should be string"
                    )

                if not dependency_id.strip():
                    raise ValueError(
                        "Dependency ID should not be empty"
                    )

                if dependency_id == module_id:
                    raise ValueError(
                        f"{module_id} cannot depend on itself"
                    )

                if dependency_id in seen:
                    raise ValueError(
                        f"Duplicate dependency: {dependency_id}"
                    )

                if dependency_id not in factories:
                    raise ValueError(
                        f"{dependency_id} is not in factories"
                    )

                seen.add(dependency_id)

        # Validate loading order
        processed: set[str] = set()

        for module_id in factories:

            module_dependencies = dependencies[module_id]

            for dependency_id in module_dependencies:

                if dependency_id not in processed:
                    raise ValueError(
                        f"Invalid loading order: {dependency_id} "
                        f"must appear before {module_id}"
                    )

            processed.add(module_id)


    def _create_modules(
        self,
        factories: dict[str, Callable[[], BaseModule]]
    ) -> None:

        for module_id, factory in factories.items():

            instance = factory()

            if not isinstance(instance, BaseModule):
                raise TypeError(
                    f"{module_id} does not inherit from BaseModule"
                )

            # Prevent multiple IDs from sharing the same instance
            if any(
                instance is existing
                for existing in self.loaded_modules.values()
            ):
                raise ValueError(
                    f"Factory for {module_id} returned "
                    "an existing module instance"
                )

            self.loaded_modules[module_id] = instance


    def _initialize_modules(self) -> None:

        for module_id, instance in self.loaded_modules.items():

            result = instance.initialize()

            if result is not True:
                raise RuntimeError(
                    f"Failed to initialize module: {module_id}"
                )

            self._initialized_modules.add(module_id)

            print(f"Successfully initialized {module_id}")


    def load_modules(
        self,
        factories: dict[str, Callable[[], BaseModule]],
        dependencies: dict[str, tuple[str, ...]]
    ) -> dict[str, BaseModule] | None:

        if self.loaded_modules:
            print("Modules are already retained")
            return None

        # Validate the loading plan
        try:
            self.validate_loading_plan(factories, dependencies)

        except (TypeError, ValueError) as e:
            print(f"Invalid loading plan: {e}")
            return None

        # Store independent snapshots
        factory_plan = factories.copy()
        self._dependencies = dependencies.copy()

        try:

            # Phase 1: Create all module instances
            self._create_modules(factory_plan)

            # Phase 2: Initialize all module instances
            self._initialize_modules()

            print("All modules loaded successfully")

            return self.get_loaded_modules()

        except Exception as e:

            print(f"Module loading failed: {e}")

            result = self.unload_modules()

            if result is not True:
                print(
                    "Rollback failed: Some module resources "
                    "could not be released."
                )

            return None


    def _get_protected_dependencies(
        self,
        module_id: str
    ) -> set[str]:

        protected: set[str] = set()

        stack = list(self._dependencies[module_id])

        while stack:

            dependency_id = stack.pop()

            if dependency_id in protected:
                continue

            protected.add(dependency_id)

            stack.extend(
                self._dependencies[dependency_id]
            )

        return protected


    def unload_modules(self) -> bool:

        success = True

        protected: set[str] = set()

        module_ids = reversed(
            list(self.loaded_modules.keys())
        )

        for module_id in module_ids:

            # Do not release dependencies of failed modules
            if module_id in protected:

                print(
                    f"Skipping cleanup of protected "
                    f"module: {module_id}"
                )

                success = False
                continue

            instance = self.loaded_modules[module_id]

            self._initialized_modules.discard(module_id)

            try:

                result = instance.cleanup()

                if result is True or result is None:

                    del self.loaded_modules[module_id]

                    print(
                        f"Successfully cleaned up {module_id}"
                    )

                else:

                    print(
                        f"Failed to clean up module: {module_id}"
                    )

                    success = False

                    protected.update(
                        self._get_protected_dependencies(
                            module_id
                        )
                    )

            except Exception as e:

                print(
                    f"Cleanup failed for module "
                    f"{module_id}: {e}"
                )

                success = False

                protected.update(
                    self._get_protected_dependencies(
                        module_id
                    )
                )

        # Clear runtime metadata only after complete cleanup
        if not self.loaded_modules:

            self._dependencies.clear()
            self._initialized_modules.clear()

        return success


    def get_loaded_modules(self) -> dict[str, BaseModule]:

        return self.loaded_modules.copy()


    def get_loaded_module(self,module_id: str) -> BaseModule:

        if not isinstance(module_id, str):
            raise TypeError("Module ID should be string")

        if not module_id.strip():
            raise ValueError("Module ID should not be empty")

        if module_id not in self.loaded_modules:
            raise KeyError(f"Module {module_id} is not loaded")

        return self.loaded_modules[module_id]


    def is_module_loaded(self, module_id: str) -> bool:

        if not isinstance(module_id, str):
            raise TypeError("Module ID should be string")

        if not module_id.strip():
            raise ValueError("Module ID should not be empty")

        return module_id in self.loaded_modules


    def has_loaded_modules(self) -> bool:

        return bool(self.loaded_modules)