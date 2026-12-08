"""Main application controller."""

from pathlib import Path
from collections.abc import Callable
from threading import Event
from typing import TYPE_CHECKING

from app import lifecycle, module_loader
from app.application_state import get_state, ApplicationState
from app.mode import GesturaMode
from core.base_module import BaseModule

from plugins.plugin_config import PluginConfig
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager

if TYPE_CHECKING:
    from core.frame_buffer import LatestFrameBuffer


class StartupCancelled(Exception):
    """Application startup cancellation."""
    pass


class GesturaApplication:

    def __init__(self, mode: GesturaMode, frame_buffer: "LatestFrameBuffer | None" = None, stop_event: Event | None = None, on_activated: Callable[[], None] | None = None) -> None:

        if not isinstance(mode, GesturaMode):
            raise TypeError("Mode should be GesturaMode")

        if frame_buffer is not None:
            from core.frame_buffer import LatestFrameBuffer

            if not isinstance(frame_buffer, LatestFrameBuffer):
                raise TypeError("Invalid frame buffer")

        if stop_event is not None and not isinstance(stop_event, Event):
            raise TypeError("Invalid stop event")

        if on_activated is not None and not callable(on_activated):
            raise TypeError("Activation callback should be callable")

        self.mode = mode
        self.lifecycle_manager = lifecycle.ApplicationLifecycle()
        self.module_manager = module_loader.ModuleLoader()

        self.plugin_config = None
        self.plugin_manager = None
        self.modules: dict[str, BaseModule] = {}

        self.frame_processor = None
        self.vision_engine = None

        self._frame_buffer = frame_buffer
        self._owns_stop_event = stop_event is None
        self._stop_event = stop_event if stop_event is not None else Event()
        self._on_activated = on_activated


    def is_stop_requested(self) -> bool:
        return self._stop_event.is_set()


    def request_stop(self) -> bool:
        self._stop_event.set()
        return True


    def _check_cancellation(self) -> None:
        if self.is_stop_requested():
            raise StartupCancelled("Application startup cancelled")


    def _notify_activation(self) -> None:
        if self._on_activated is not None:
            self._on_activated()


    def _initialize_plugin_system(self) -> None:

        project_root = Path(__file__).resolve().parents[1]

        config = PluginConfig(project_root / "config" / "plugins.yaml")
        config.load()

        registry = PluginRegistry()
        discovery = PluginDiscovery(project_root / "plugins" / "manifests")
        resolver = DependencyResolver(registry)
        loader = PluginLoader(1)
        manager = PluginManager(registry, discovery, resolver, loader)

        manager.discover_plugins()

        self.plugin_config = config
        self.plugin_manager = manager


    def _prepare_loading_plan(self) -> tuple[dict[str, Callable[[], BaseModule]], dict[str, tuple[str, ...]]]:

        if self.plugin_config is None or self.plugin_manager is None:
            raise RuntimeError("Plugin system is not initialized")

        if not self.plugin_config.is_mode_enabled(self.mode):
            raise ValueError(f"Mode {self.mode.name} is disabled")

        required_plugins = self.plugin_config.get_required_plugins(self.mode)
        resolved_plugins = self.plugin_manager.resolve_plugins(required_plugins)

        for plugin_id in resolved_plugins:
            if not self.plugin_config.is_plugin_enabled(plugin_id):
                raise ValueError(f"Plugin {plugin_id} is disabled or unconfigured")

        dependencies: dict[str, tuple[str, ...]] = {}

        for plugin_id in resolved_plugins:
            metadata = self.plugin_manager.get_plugin(plugin_id)
            dependencies[plugin_id] = metadata.dependencies

        factories = self.plugin_manager.prepare_plugins(required_plugins)

        if self._frame_buffer is not None:

            if "overlay" not in factories:
                raise RuntimeError("Overlay plugin is missing")

            overlay_factory = factories["overlay"]
            frame_buffer = self._frame_buffer

            factories["overlay"] = lambda: overlay_factory(frame_buffer=frame_buffer)

        return factories, dependencies


    def _initialize_runtime(self) -> None:

        if self.mode not in (GesturaMode.HAND_GESTURE, GesturaMode.VIRTUAL_MOUSE):
            raise ValueError(f"Runtime for {self.mode.name} is not implemented")

        from core.frame_processor import FrameProcessor
        from core.vision_engine import VisionEngine
        from hand.landmark_tracker import LandmarkTracker

        camera = self.module_manager.get_loaded_module("camera")
        hand_detector = self.module_manager.get_loaded_module("hand")
        overlay = self.module_manager.get_loaded_module("overlay")

        landmark_tracker = LandmarkTracker()
        cursor_controller = None

        if self.mode is GesturaMode.VIRTUAL_MOUSE:
            from mouse.cursor_controller import CursorMovement
            cursor_controller = CursorMovement()

        frame_processor = FrameProcessor(self.mode, hand_detector, landmark_tracker, cursor_controller, overlay)

        vision_engine = VisionEngine(camera, frame_processor, overlay, self._stop_event)

        self.frame_processor = frame_processor
        self.vision_engine = vision_engine


    def initialize(self) -> bool:

        if get_state() is not ApplicationState.LOADING:
            print("Application is not in loading state")
            return False

        if self.module_manager.has_loaded_modules():
            print("Previous module instances are still retained")
            return False

        if self.mode not in (GesturaMode.HAND_GESTURE, GesturaMode.VIRTUAL_MOUSE):
            print(f"Runtime for {self.mode.name} is not implemented")
            return False

        try:
            self._check_cancellation()

            self._initialize_plugin_system()

            self._check_cancellation()

            factories, dependencies = self._prepare_loading_plan()

            self._check_cancellation()

            loaded_modules = self.module_manager.load_modules(factories, dependencies)

            if loaded_modules is None:
                raise RuntimeError("Module loading failed")

            self.modules = loaded_modules

            self._check_cancellation()

            self._initialize_runtime()

            self._check_cancellation()

            print("Application initialized successfully")
            return True

        except StartupCancelled:
            print("Application initialization cancelled")
            self.cleanup()
            return False

        except Exception as e:
            print(f"Application initialization failed: {e}")
            self.cleanup()
            return False


    def start(self) -> bool:

        if self.module_manager.has_loaded_modules():
            print("Previous module resources are still retained")
            return False

        if self._owns_stop_event and get_state() is ApplicationState.CLOSED:
            self._stop_event.clear()

        if self.is_stop_requested():
            print("Application start cancelled")
            return False

        print("Gestura is starting its loading phase...")

        if not self.lifecycle_manager.start():
            print("Failed to start application lifecycle")
            return False

        run_result = False

        try:
            self._check_cancellation()

            if not self.initialize():
                self._check_cancellation()
                raise RuntimeError("Application initialization failed")

            self._check_cancellation()

            if not self.lifecycle_manager.activate():
                raise RuntimeError("Application activation failed")

            self._check_cancellation()

            self._notify_activation()

            print(f"Application state: {get_state()}")

            run_result = self.run()

        except StartupCancelled:
            print("Application startup cancelled")

        except Exception as e:
            print(f"Application startup failed: {e}")

        finally:
            stop_result = self.stop()

        return run_result is True and stop_result is True


    def run(self) -> bool:

        if get_state() is not ApplicationState.ACTIVE:
            print("Application is not active")
            return False

        if self.vision_engine is None:
            print("VisionEngine is not initialized")
            return False

        if self.is_stop_requested():
            return False

        try:
            return self.vision_engine.start() is True

        except Exception as e:
            print(f"VisionEngine execution failed: {e}")
            return False


    def cleanup(self) -> bool:

        try:
            if self.vision_engine is not None:

                if self.vision_engine.is_running():
                    self.request_stop()
                    self.vision_engine.stop()

                    print("Cleanup deferred until VisionEngine exits")
                    return False

            self.vision_engine = None
            self.frame_processor = None

            cleanup_result = self.module_manager.unload_modules()

            self.modules = self.module_manager.get_loaded_modules()

            if cleanup_result is not True:
                print("Some module resources could not be released")
                return False

            if self._frame_buffer is not None:
                self._frame_buffer.clear()

            self.plugin_manager = None
            self.plugin_config = None

            print("Application resources released successfully")
            return True

        except Exception as e:
            self.modules = self.module_manager.get_loaded_modules()

            print(f"Application cleanup failed: {e}")
            return False


    def stop(self) -> bool:

        self.request_stop()

        try:
            if self.vision_engine is not None:

                if self.vision_engine.is_running():
                    self.vision_engine.stop()

                    print("VisionEngine stop requested")
                    return False

            if not self.cleanup():
                print("Application cleanup failed")
                return False

            if get_state() is ApplicationState.CLOSED:
                return True

            if not self.lifecycle_manager.stop():
                print("Failed to stop application lifecycle")
                return False

            print("Gestura stopped successfully")
            return True

        except Exception as e:
            print(f"Failed to stop Gestura: {e}")
            return False


    @property
    def running(self) -> bool:
        return self.vision_engine is not None and self.vision_engine.is_running()